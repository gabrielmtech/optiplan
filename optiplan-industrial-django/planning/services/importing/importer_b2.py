"""Importador transacional B2 para planilhas estruturadas V10.

Lê as tabelas estruturadas:
- Tabela6 (Produtos)
- Tabela212 (Equipamentos e OEE)
- Equipamentos__2 (Seleção de equipamentos do cenário)
- Tabela5 (Rotas mestre com múltiplos equipamentos por etapa e 5 flags)
- Rotas_Abertas (Variantes de simulação com IndiceRota, separadas das rotas mestre)
"""
from __future__ import annotations

import os
import re
import warnings
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from typing import Optional

from django.db import transaction
from django.utils import timezone

from optiplan_engine.model import norm_code
from planning.models import (
    Equipment,
    EquipmentAlias,
    ImportBatch,
    ImportIssue,
    OEERecord,
    PlanningScenario,
    Product,
    ProductRoute,
    RouteStep,
    RouteStepEquipment,
    ScenarioEquipment,
)
from planning.services.importing.reader import file_sha256, normalize


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def _dec(v, places: Optional[int] = None) -> Optional[Decimal]:
    if v is None or isinstance(v, bool):
        return None
    try:
        d = Decimal(str(v).strip().replace(",", "."))
        if d.is_nan() or d.is_infinite():
            return None
        if places is not None:
            q = Decimal("10") ** -places
            d = d.quantize(q)
        return d
    except (InvalidOperation, ValueError):
        return None


def _clean_header(v) -> str:
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def _read_structured_tables(path: str) -> dict[str, dict]:
    import openpyxl

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, data_only=True, keep_vba=False)

    tables = {}
    for ws in wb.worksheets:
        for tbl in ws.tables.values():
            first, last = tbl.ref.split(":")
            cells = list(ws[first:last])
            if not cells:
                continue
            headers = [_clean_header(c.value) for c in cells[0]]
            start_row = cells[0][0].row
            rows = []
            for idx, row_cells in enumerate(cells[1:], start=start_row + 1):
                vals = [c.value for c in row_cells]
                if not any(v is not None and str(v).strip() != "" for v in vals):
                    continue
                row_dict = {headers[i]: vals[i] if i < len(vals) else None for i in range(len(headers))}
                row_dict["_row"] = idx
                row_dict["_sheet"] = ws.title
                rows.append(row_dict)
            tables[tbl.name] = {
                "sheet": ws.title,
                "name": tbl.name,
                "headers": headers,
                "rows": rows,
            }
    return tables


def _parse_oee_cell(raw_val) -> tuple[Optional[Decimal], str]:
    """Retorna (valor_fracao_0_a_1_ou_None, validation_status)."""
    if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
        return None, "empty"
    if isinstance(raw_val, str) and "%" in raw_val:
        d = _dec(raw_val.replace("%", ""))
        if d is None:
            return None, "invalid"
        d = d / Decimal("100")
    else:
        d = _dec(raw_val)
        if d is None:
            return None, "invalid"
        # Heurística explícita apenas para valores > 1 e <= 100? Não: B1/B2 não reescala >100% silenciosamente.
        # Na Tabela212 da V10, OEE está em fração (0..1); > 1 indica acima de 100%.
    if d < 0:
        return None, "invalid"
    if d == 0:
        return Decimal("0"), "zero"
    if d > Decimal("1"):
        return None, "above_100"
    return d.quantize(Decimal("0.00001")), "ok"


def _classify_role(rota_oficial_raw: str) -> tuple[str, bool]:
    norm = normalize(rota_oficial_raw)
    if norm in ("sim", "s", "yes", "true", "1"):
        return RouteStepEquipment.Role.OFFICIAL, True
    if norm in ("nao", "n", "no", "false", "0"):
        return RouteStepEquipment.Role.ALTERNATIVE, False
    return RouteStepEquipment.Role.UNKNOWN, False


_INVALID_TAGS = {"", "NA", "N/A", "N.A", "-", "--", "NONE", "NULL", "SEM TAG", "0"}


def _clean_tag(v) -> str:
    t = _s(v).upper()
    return "" if t in _INVALID_TAGS else t


def _resolve_equipment(raw_name: str, raw_tag: str, eq_by_tag: dict, eq_by_name: dict, aliases: dict) -> Optional[Equipment]:
    tag_norm = _clean_tag(raw_tag)
    if tag_norm and tag_norm in eq_by_tag:
        return eq_by_tag[tag_norm]
    name_norm = normalize(raw_name)
    if name_norm and name_norm in aliases:
        return aliases[name_norm]
    if name_norm and name_norm in eq_by_name:
        return eq_by_name[name_norm]
    return None


def _analyze_v10_tables(tables: dict[str, dict]) -> dict:
    """Extrai e valida dados estruturados sem gravar no banco."""
    issues = []

    # 1. Tabela6 (Produtos)
    t_prod = tables.get("Tabela6", {"rows": [], "sheet": "Produtos"})
    prod_groups = defaultdict(list)
    prod_ignored = 0
    for r in t_prod["rows"]:
        code = norm_code(r.get("Codigo Oficial") or r.get("Codigo"))
        name = _s(r.get("Produto"))
        if not code or not name:
            prod_ignored += 1
            issues.append({
                "severity": "error",
                "code": "PRODUTO_SEM_CODIGO" if not code else "PRODUTO_SEM_NOME",
                "sheet_name": r["_sheet"],
                "source_row": r["_row"],
                "entity_type": "product",
                "raw_identifier": code or name,
                "message": "Linha de produto ignorada por ausência de código oficial ou nome.",
                "payload": {"code": code, "name": name},
            })
            continue
        prod_groups[code].append({
            "official_code": code,
            "code": norm_code(r.get("Codigo")) or code,
            "project_code": _s(r.get("Cod Projeto")),
            "name": name,
            "family": _s(r.get("Familia")),
            "site": _s(r.get("Site")),
            "has_route": normalize(r.get("Tem Rota")) in ("sim", "s", "1", "true", ""),
            "row": r["_row"],
            "sheet": r["_sheet"],
        })

    products_ok = {}
    products_conflicted = set()
    for code, rows in prod_groups.items():
        sigs = {(x["name"], normalize(x["family"]), normalize(x["site"])) for x in rows}
        if len(sigs) > 1:
            products_conflicted.add(code)
            issues.append({
                "severity": "error",
                "code": "PRODUTO_CONFLITO",
                "sheet_name": rows[0]["sheet"],
                "source_row": rows[0]["row"],
                "entity_type": "product",
                "raw_identifier": code,
                "message": f"Produto '{code}' possui {len(rows)} linhas com descrições/atributos divergentes; retido.",
                "payload": {"rows": rows},
            })
        else:
            products_ok[code] = rows[0]

    # 2. Tabela212 (Equipamentos + OEE)
    t_eq = tables.get("Tabela212", {"rows": [], "sheet": "Equipamentos"})
    eq_items = {}
    for r in t_eq["rows"]:
        name = _s(r.get("Equipamento"))
        if not name:
            issues.append({
                "severity": "error",
                "code": "EQUIPAMENTO_SEM_NOME",
                "sheet_name": r["_sheet"],
                "source_row": r["_row"],
                "entity_type": "equipment",
                "raw_identifier": "",
                "message": "Linha de equipamento sem nome ignorada.",
                "payload": {},
            })
            continue
        key = normalize(name)
        oee_val, oee_status = _parse_oee_cell(r.get("OEE"))
        if oee_status in ("zero", "empty", "invalid", "above_100"):
            issues.append({
                "severity": "warning",
                "code": f"OEE_{oee_status.upper()}",
                "sheet_name": r["_sheet"],
                "source_row": r["_row"],
                "entity_type": "oee",
                "raw_identifier": name,
                "message": f"OEE com status '{oee_status}' para '{name}' (valor bruto: {r.get('OEE')}).",
                "payload": {"raw_oee": _s(r.get("OEE")), "status": oee_status},
            })
        eq_items[key] = {
            "name": name,
            "tag": _clean_tag(r.get("TAG")),
            "site": _s(r.get("Site")),
            "sector": _s(r.get("Setor")),
            "stage": _s(r.get("Etapa")),
            "period": _s(r.get("Periodo")),
            "shift": _s(r.get("Turno")),
            "hours_available": _dec(r.get("Horas Disp"), 3),
            "hours_debit": _dec(r.get("Horas de Debito"), 3),
            "effective_time": _dec(r.get("Tempo Efetivo"), 3),
            "setup_h": _dec(r.get("Padrão Setup h"), 3),
            "troca_h": _dec(r.get("Padrão Troca de Lote h"), 3),
            "campaign_lots": _dec(r.get("Campanha Máxima Validada Numero lotes"), 3),
            "oee_val": oee_val,
            "oee_status": oee_status,
            "row": r["_row"],
            "sheet": r["_sheet"],
        }

    # Detecta TAGs duplicados na Tabela212 (não validados como chave única)
    tag_counts = defaultdict(list)
    for key, item in eq_items.items():
        if item["tag"]:
            tag_counts[item["tag"]].append(key)
    for tag, keys in tag_counts.items():
        if len(keys) > 1:
            issues.append({
                "severity": "warning",
                "code": "TAG_DUPLICADO_TABELA212",
                "sheet_name": t_eq["sheet"],
                "source_row": eq_items[keys[0]]["row"],
                "entity_type": "equipment",
                "raw_identifier": tag,
                "message": f"TAG '{tag}' duplicado em {len(keys)} equipamentos da Tabela212; não usado como chave única.",
                "payload": {"equipments": [eq_items[k]["name"] for k in keys]},
            })
            for k in keys:
                eq_items[k]["tag"] = ""

    # 3. Equipamentos__2 (Selecionados no cenário)
    t_scen_eq = tables.get("Equipamentos__2", {"rows": [], "sheet": "Simulação"})
    scenario_eq_names = [
        {"name": _s(r.get("Equipamento")), "row": r["_row"], "sheet": r["_sheet"]}
        for r in t_scen_eq["rows"]
        if _s(r.get("Equipamento"))
    ]

    # 4. Tabela5 (Rotas mestre)
    t_master = tables.get("Tabela5", {"rows": [], "sheet": "Rotas"})
    master_rows = []
    for r in t_master["rows"]:
        pcode = norm_code(r.get("Codigo PA"))
        eq_name = _s(r.get("Equipamento"))
        seq_dec = _dec(r.get("Sequencia Interna Etapa"))
        if not pcode or not eq_name or seq_dec is None or seq_dec <= 0:
            issues.append({
                "severity": "error",
                "code": "ETAPA_INVALIDA",
                "sheet_name": r["_sheet"],
                "source_row": r["_row"],
                "entity_type": "route_step",
                "raw_identifier": f"{pcode}|{eq_name}",
                "message": "Linha da Tabela5 sem Codigo PA, Equipamento ou Sequência válida.",
                "payload": {},
            })
            continue
        role, is_official = _classify_role(_s(r.get("Rota Oficial")))
        rc = _s(r.get("Rota Considerada"))
        sr = _s(r.get("Status Rota"))
        ro = _s(r.get("Rota Oficial"))
        rcr = _s(r.get("Ref considerar rota"))
        cmp_pcp = _s(r.get("Considera na Meta PCP"))
        # Detecta contradição de flags sem descartar a linha
        if normalize(ro) == "nao" and normalize(cmp_pcp) == "sim":
            issues.append({
                "severity": "warning",
                "code": "FLAGS_ROTA_CONTRADITORIAS",
                "sheet_name": r["_sheet"],
                "source_row": r["_row"],
                "entity_type": "route_step",
                "raw_identifier": f"{pcode}:{int(seq_dec)}:{eq_name}",
                "message": "Indicadores contraditórios (Rota Oficial=Não e Considera na Meta PCP=Sim); preservados.",
                "payload": {"rota_oficial": ro, "considera_na_meta_pcp": cmp_pcp},
            })
        master_rows.append({
            "product_code": pcode,
            "sequence": int(seq_dec),
            "stage": _s(r.get("Etapa")) or "Etapa",
            "equipment_name": eq_name,
            "equipment_tag": _clean_tag(r.get("TAG")),
            "role": role,
            "is_official": is_official,
            "speed": _dec(r.get("Velocidade Und PA/Hs"), 4),
            "lot": _dec(r.get("Lote Padrao PA CX"), 3),
            "route_index": _s(r.get("Junção")) or "",
            "rota_considerada": rc,
            "status_rota": sr,
            "rota_oficial": ro,
            "ref_considerar_rota": rcr,
            "considera_na_meta_pcp": cmp_pcp,
            "row": r["_row"],
            "sheet": r["_sheet"],
        })

    # 5. Rotas_Abertas (Variantes de simulação)
    t_var = tables.get("Rotas_Abertas", {"rows": [], "sheet": "Simulação"})
    variant_rows = []
    seq_counter = defaultdict(int)
    for r in t_var["rows"]:
        pcode = norm_code(r.get("Codigo PA"))
        eq_name = _s(r.get("Equipamento"))
        idx_rota = _s(r.get("IndiceRota"))
        if not pcode or not eq_name or not idx_rota:
            continue
        seq_counter[(pcode, idx_rota)] += 10
        role, is_official = _classify_role(_s(r.get("Rota Oficial")))
        variant_rows.append({
            "product_code": pcode,
            "route_index": idx_rota,
            "sequence": seq_counter[(pcode, idx_rota)],
            "stage": _s(r.get("Etapa")) or "Etapa",
            "equipment_name": eq_name,
            "role": role,
            "is_official": is_official,
            "speed": _dec(r.get("Velocidade Und PA/Hs"), 4),
            "lot": _dec(r.get("Lote Padrao PA CX"), 3),
            "rota_oficial": _s(r.get("Rota Oficial")),
            "row": r["_row"],
            "sheet": r["_sheet"],
        })

    return {
        "products_ok": products_ok,
        "products_conflicted": products_conflicted,
        "prod_ignored": prod_ignored,
        "eq_items": eq_items,
        "scenario_eq_names": scenario_eq_names,
        "master_rows": master_rows,
        "variant_rows": variant_rows,
        "issues": issues,
        "tables_found": sorted(tables.keys()),
    }


def preview_v10_workbook(path: str) -> dict:
    """Pré-análise (dry-run) sem gravar no banco de dados."""
    tables = _read_structured_tables(path)
    parsed = _analyze_v10_tables(tables)

    eq_by_tag = {e.tag.upper(): e for e in Equipment.objects.exclude(tag="")}
    eq_by_name = {normalize(e.name): e for e in Equipment.objects.all()}
    aliases = {a.normalized_name: a.equipment for a in EquipmentAlias.objects.select_related("equipment")}

    # Simula resolução de equipamentos (Tabela212 + já cadastrados)
    known_names = set(eq_by_name.keys()) | set(aliases.keys()) | set(parsed["eq_items"].keys())
    known_tags = set(eq_by_tag.keys()) | {v["tag"] for v in parsed["eq_items"].values() if v["tag"]}

    unresolved_eq = set()
    for r in parsed["master_rows"] + parsed["variant_rows"]:
        tag = r.get("equipment_tag", "")
        nname = normalize(r["equipment_name"])
        if (tag and tag in known_tags) or (nname in known_names):
            continue
        unresolved_eq.add(r["equipment_name"])

    summary = {
        "filename": os.path.basename(path),
        "sha256": file_sha256(path),
        "tables_found": parsed["tables_found"],
        "products_valid": len(parsed["products_ok"]),
        "products_conflicted": len(parsed["products_conflicted"]),
        "products_ignored": parsed["prod_ignored"],
        "equipments_valid": len(parsed["eq_items"]),
        "scenario_equipments": len(parsed["scenario_eq_names"]),
        "master_step_rows": len(parsed["master_rows"]),
        "variant_step_rows": len(parsed["variant_rows"]),
        "unresolved_equipments": sorted(unresolved_eq),
        "issues_count": len(parsed["issues"]) + len(unresolved_eq),
    }
    return {
        "dry_run": True,
        "summary": summary,
        "issues": parsed["issues"][:200],
        "unresolved_equipments": sorted(unresolved_eq),
    }


@transaction.atomic
def import_v10_workbook(
    path: str,
    *,
    user=None,
    scenario: Optional[PlanningScenario] = None,
    filename: Optional[str] = None,
) -> ImportBatch:
    """Importação transacional e idempotente da planilha V10 para o PostgreSQL."""
    tables = _read_structured_tables(path)
    parsed = _analyze_v10_tables(tables)
    sha = file_sha256(path)

    batch = ImportBatch.objects.create(
        filename=filename or os.path.basename(path),
        sha256=sha,
        status="running",
        dry_run=False,
        created_by=user if (user and getattr(user, "is_authenticated", False)) else None,
    )

    issues_to_create = [
        ImportIssue(
            batch=batch,
            severity=i["severity"],
            code=i["code"],
            sheet_name=i["sheet_name"],
            source_row=i["source_row"],
            entity_type=i["entity_type"],
            raw_identifier=i["raw_identifier"],
            message=i["message"],
            payload=i["payload"],
        )
        for i in parsed["issues"]
    ]

    # 1. Produtos (Tabela6)
    products_created = 0
    products_updated = 0
    products_map = {p.official_code: p for p in Product.objects.all()}
    for code, item in parsed["products_ok"].items():
        existing = products_map.get(code)
        if existing is None:
            p = Product.objects.create(
                official_code=code,
                code=item["code"],
                project_code=item["project_code"],
                name=item["name"],
                family=item["family"],
                site=item["site"],
                has_route=item["has_route"],
                source="v10_import",
                imported_batch=batch,
            )
            products_map[code] = p
            products_created += 1
        elif existing.source == "manual":
            issues_to_create.append(ImportIssue(
                batch=batch,
                severity=ImportIssue.Severity.INFO,
                code="PRODUTO_MANUAL_PRESERVADO",
                sheet_name=item["sheet"],
                source_row=item["row"],
                entity_type="product",
                raw_identifier=code,
                message=f"Produto '{code}' mantido com dados manuais existentes.",
                resolution_status=ImportIssue.ResolutionStatus.RESOLVED,
            ))
        else:
            changed = (
                existing.name != item["name"]
                or existing.family != item["family"]
                or existing.site != item["site"]
            )
            if changed:
                existing.name = item["name"]
                existing.family = item["family"]
                existing.site = item["site"]
                existing.project_code = item["project_code"]
                existing.has_route = item["has_route"]
                existing.imported_batch = batch
                existing.save(update_fields=["name", "family", "site", "project_code", "has_route", "imported_batch", "updated_at"])
                products_updated += 1

    # 2. Equipamentos (Tabela212) + OEE imutável
    eq_by_tag = {e.tag.upper(): e for e in Equipment.objects.exclude(tag="")}
    eq_by_name = {normalize(e.name): e for e in Equipment.objects.all()}
    aliases = {a.normalized_name: a.equipment for a in EquipmentAlias.objects.select_related("equipment")}

    equipment_created = 0
    oee_created = 0
    for key, item in parsed["eq_items"].items():
        eq = _resolve_equipment(item["name"], item["tag"], eq_by_tag, eq_by_name, aliases)
        if eq is None:
            eq = Equipment.objects.create(
                name=item["name"],
                tag=item["tag"],
                site=item["site"],
                sector=item["sector"],
                stage=item["stage"],
                shift_regime=item["shift"],
                hours_available=item["hours_available"],
                hours_debit=item["hours_debit"],
                effective_time=item["effective_time"],
                setup_h=item["setup_h"],
                troca_h=item["troca_h"],
                campaign_lots=item["campaign_lots"],
                oee=item["oee_val"],
                source="v10_import",
                imported_batch=batch,
            )
            equipment_created += 1
            if eq.tag:
                eq_by_tag[eq.tag.upper()] = eq
            eq_by_name[normalize(eq.name)] = eq
        elif eq.source != "manual":
            eq.site = item["site"]
            eq.sector = item["sector"]
            eq.stage = item["stage"]
            eq.shift_regime = item["shift"]
            eq.hours_available = item["hours_available"]
            eq.hours_debit = item["hours_debit"]
            eq.effective_time = item["effective_time"]
            eq.setup_h = item["setup_h"]
            eq.troca_h = item["troca_h"]
            eq.campaign_lots = item["campaign_lots"]
            if not eq.tag and item["tag"]:
                if item["tag"] not in eq_by_tag:
                    eq.tag = item["tag"]
                    eq_by_tag[item["tag"]] = eq
            eq.imported_batch = batch
            eq.save()

        # OEE imutável (0 <= val <= 1)
        if item["oee_val"] is not None:
            latest_import_oee = (
                OEERecord.objects.filter(
                    equipment=eq,
                    source=OEERecord.Source.IMPORT,
                    period=item["period"],
                    shift=item["shift"],
                )
                .order_by("-created_at")
                .first()
            )
            current_oee = latest_import_oee if (latest_import_oee and latest_import_oee.is_current) else None
            manual_oee = OEERecord.objects.filter(
                equipment=eq,
                source=OEERecord.Source.MANUAL,
                superseded_by__isnull=True,
            ).first()
            if manual_oee is not None:
                issues_to_create.append(ImportIssue(
                    batch=batch,
                    severity=ImportIssue.Severity.INFO,
                    code="OEE_MANUAL_PRESERVADO",
                    sheet_name=item["sheet"],
                    source_row=item["row"],
                    entity_type="oee",
                    raw_identifier=eq.name,
                    message=f"OEE manual vigente ({manual_oee.value}) preservado para '{eq.name}'.",
                    resolution_status=ImportIssue.ResolutionStatus.RESOLVED,
                ))
            elif current_oee is None or current_oee.value != item["oee_val"] or current_oee.validation_status != item["oee_status"]:
                OEERecord.objects.create(
                    equipment=eq,
                    value=item["oee_val"],
                    source=OEERecord.Source.IMPORT,
                    period=item["period"],
                    shift=item["shift"],
                    validation_status=item["oee_status"],
                    imported_batch=batch,
                    supersedes=current_oee,
                    created_by=batch.created_by,
                    justification=f"Importação lote #{batch.id}" if current_oee else "Carga inicial importação V10",
                )
                oee_created += 1

    # 3. Cenário padrão / Equipamentos__2
    if scenario is None:
        scenario, _ = PlanningScenario.objects.get_or_create(
            name="Cenário V10 Importado",
            defaults={"oee_reference": PlanningScenario.OEEReference.COGTIVE},
        )
    for se_item in parsed["scenario_eq_names"]:
        eq = _resolve_equipment(se_item["name"], "", eq_by_tag, eq_by_name, aliases)
        if eq is None:
            issues_to_create.append(ImportIssue(
                batch=batch,
                severity=ImportIssue.Severity.ERROR,
                code="EQUIPAMENTO_CENARIO_NAO_CADASTRADO",
                sheet_name=se_item["sheet"],
                source_row=se_item["row"],
                entity_type="scenario_equipment",
                raw_identifier=se_item["name"],
                message=f"Equipamento '{se_item['name']}' da aba Equipamentos__2 não encontrado (sem auto-associação).",
            ))
            continue
        ScenarioEquipment.objects.update_or_create(
            scenario=scenario,
            equipment=eq,
            defaults={"selected": True, "source": "Equipamentos__2"},
        )

    # 4. Rotas Mestre (Tabela5) e Variantes (Rotas_Abertas)
    routes_created = 0
    steps_created = 0

    def _persist_route_rows(rows: list[dict], route_kind: str, default_eligible: bool):
        nonlocal routes_created, steps_created
        by_route = defaultdict(list)
        for r in rows:
            pcode = r["product_code"]
            if pcode in parsed["products_conflicted"]:
                issues_to_create.append(ImportIssue(
                    batch=batch,
                    severity=ImportIssue.Severity.ERROR,
                    code="ETAPA_DE_PRODUTO_RETIDO",
                    sheet_name=r["sheet"],
                    source_row=r["row"],
                    entity_type="route_step",
                    raw_identifier=pcode,
                    message=f"Etapa do produto '{pcode}' retida porque o produto está em conflito.",
                ))
                continue
            product = products_map.get(pcode)
            if product is None:
                issues_to_create.append(ImportIssue(
                    batch=batch,
                    severity=ImportIssue.Severity.WARNING,
                    code="PRODUTO_DA_ROTA_NAO_CADASTRADO",
                    sheet_name=r["sheet"],
                    source_row=r["row"],
                    entity_type="route_step",
                    raw_identifier=pcode,
                    message=f"Produto '{pcode}' citado na rota não consta na Tabela6.",
                ))
                continue
            rname = "Rota Mestre (Tabela5)" if route_kind == ProductRoute.RouteKind.MASTER else f"Variante {r['route_index']}"
            by_route[(product.id, route_kind, rname)].append((product, r))

        for (pid, rkind, rname), items in by_route.items():
            product, first_r = items[0]
            route, r_created = ProductRoute.objects.get_or_create(
                product=product,
                route_kind=rkind,
                name=rname,
                defaults={
                    "route_index": first_r.get("route_index", ""),
                    "is_operational_eligible": default_eligible,
                    "source": "v10_import",
                    "source_sheet": first_r["sheet"],
                    "source_row": first_r["row"],
                    "imported_batch": batch,
                    "rota_considerada": first_r.get("rota_considerada", ""),
                    "status_rota": first_r.get("status_rota", ""),
                    "rota_oficial": first_r.get("rota_oficial", ""),
                    "ref_considerar_rota": first_r.get("ref_considerar_rota", ""),
                    "considera_na_meta_pcp": first_r.get("considera_na_meta_pcp", ""),
                },
            )
            if r_created:
                routes_created += 1

            for _prod, r in items:
                eq = _resolve_equipment(r["equipment_name"], r.get("equipment_tag", ""), eq_by_tag, eq_by_name, aliases)
                if eq is None:
                    issues_to_create.append(ImportIssue(
                        batch=batch,
                        severity=ImportIssue.Severity.ERROR,
                        code="EQUIPAMENTO_NAO_CADASTRADO",
                        sheet_name=r["sheet"],
                        source_row=r["row"],
                        entity_type="route_step_equipment",
                        raw_identifier=r["equipment_name"],
                        message=f"Equipamento '{r['equipment_name']}' não encontrado por TAG/Alias/Nome (mantido pendente).",
                        payload={"product_code": r["product_code"], "sequence": r["sequence"], "tag": r.get("equipment_tag", "")},
                    ))
                    continue

                step, s_created = RouteStep.objects.get_or_create(
                    route=route,
                    sequence=r["sequence"],
                    defaults={
                        "stage": r["stage"],
                        "equipment": None,  # B2: não seleciona equipamento arbitrário no campo legado
                        "source_row": r["row"],
                    },
                )
                if s_created:
                    steps_created += 1

                RouteStepEquipment.objects.update_or_create(
                    step=step,
                    equipment=eq,
                    defaults={
                        "role": r["role"],
                        "is_official": r["is_official"],
                        "speed_units_hour": r["speed"],
                        "standard_batch": r["lot"],
                        "route_index": r.get("route_index", ""),
                        "rota_considerada": r.get("rota_considerada", ""),
                        "status_rota": r.get("status_rota", ""),
                        "rota_oficial": r.get("rota_oficial", ""),
                        "ref_considerar_rota": r.get("ref_considerar_rota", ""),
                        "considera_na_meta_pcp": r.get("considera_na_meta_pcp", ""),
                        "source_row": r["row"],
                        "active": True,
                    },
                )

    _persist_route_rows(parsed["master_rows"], ProductRoute.RouteKind.MASTER, True)
    _persist_route_rows(parsed["variant_rows"], ProductRoute.RouteKind.SIMULATION_VARIANT, False)

    ImportIssue.objects.bulk_create(issues_to_create)

    batch.products_created = products_created
    batch.products_updated = products_updated
    batch.equipment_created = equipment_created
    batch.routes_created = routes_created
    batch.route_steps_created = steps_created
    batch.oee_created = oee_created
    batch.status = "completed"
    batch.confirmed_at = timezone.now()
    batch.summary = {
        "products_valid": len(parsed["products_ok"]),
        "products_conflicted": len(parsed["products_conflicted"]),
        "equipments_valid": len(parsed["eq_items"]),
        "master_rows": len(parsed["master_rows"]),
        "variant_rows": len(parsed["variant_rows"]),
        "issues_total": len(issues_to_create),
    }
    batch.reconciliation = {
        "tabela6_rows": len(parsed["products_ok"]) + len(parsed["products_conflicted"]) + parsed["prod_ignored"],
        "tabela212_rows": len(parsed["eq_items"]),
        "tabela5_rows": len(parsed["master_rows"]),
        "rotas_abertas_rows": len(parsed["variant_rows"]),
    }
    batch.save()
    return batch
