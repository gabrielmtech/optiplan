"""Análise e validação da planilha (SEM banco de dados). Produz o que SERIA importado e o que fica retido, com o motivo.

Regras (confirmadas com o usuário):
- Duplicidade IDÊNTICA: registrada; uma ocorrência é aproveitada e as demais são listadas.
- MESMO código com informações DIVERGENTES: conflito; NENHUMA linha é escolhida automaticamente; tudo fica retido para análise.
- Nenhuma linha some: lidas = aproveitadas + duplicadas + retidas + ignoradas (conciliação verificada).
- OEE: unidade de origem interpretada de forma explícita; representação interna = fração (0 a 1).
"""
from __future__ import annotations

import re
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from typing import Optional

from optiplan_engine.model import norm_code

from .reader import SheetData, WorkbookError, file_sha256, normalize, open_workbook, read_sheet
from .report import DUPLICATE, IGNORED, IMPORTED, INFO, WARNING, WITHHELD, ImportReport


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def _num(v) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:
        return None


def _cmp(v):
    if isinstance(v, float):
        return round(v, 9)
    return normalize(v) if isinstance(v, str) else v


@dataclass
class ProductItem:
    code: str
    official_code: str
    name: str
    family: str
    project_code: str
    site: str
    row: int


@dataclass
class EquipmentItem:
    name: str
    site: str
    sector: str
    stage: str
    period: str
    shift: str
    hours_available: Optional[float]
    hours_debit: Optional[float]
    effective_time: Optional[float]
    setup_h: Optional[float]
    troca_h: Optional[float]
    campaign_lots: Optional[float]
    tag: str
    row: int
    oee_raw: object = None
    oee_fmt: str = ""
    oee_cogtive_raw: object = None
    oee_cogtive_fmt: str = ""


@dataclass
class OEEReading:
    equipment: str
    row: int
    raw: object
    fmt: str
    unit: str
    value: Optional[float]      # fração (0 a 1) ou None
    status: str                 # ok | zero | empty | invalid | above_100 | ambiguous_unit
    source: str                 # import | cogtive
    evidence: str = ""


@dataclass
class StepItem:
    product_code: str
    product_name: str
    sequence: int
    stage: str
    equipment: str
    role: str                   # official | alternative | unknown
    considered: Optional[bool]
    speed: Optional[float]
    lot: Optional[float]
    utilization: Optional[float]
    row: int


@dataclass
class AnalysisResult:
    report: ImportReport
    sheets: dict = field(default_factory=dict)
    products: list = field(default_factory=list)
    products_withheld: list = field(default_factory=list)
    equipment: list = field(default_factory=list)
    equipment_withheld: list = field(default_factory=list)
    oee: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    steps_withheld: list = field(default_factory=list)
    steps_duplicate: list = field(default_factory=list)
    steps_ignored: list = field(default_factory=list)
    fatal: list = field(default_factory=list)
    reconciliation: dict = field(default_factory=dict)

    @property
    def can_persist(self) -> bool:
        return not self.fatal


# ----------------------------------------------------------------------------------------------- produtos
PRODUCT_COMPARE = ("code", "official_code", "name", "family", "project_code", "site")


def analyze_products(sd: SheetData, report: ImportReport):
    groups: "OrderedDict[str, list]" = OrderedDict()
    ignored = 0
    for r in sd.rows:
        off, cod, name = norm_code(r.values.get("official_code")), norm_code(r.values.get("code")), _s(r.values.get("name"))
        key = off or cod
        if not key:
            report.add("error", "PRODUTO_SEM_CODIGO", sd.sheet, r.number, "Codigo Oficial / Codigo", None, "Linha com dados de produto mas sem código: ignorada (não será importada).", key=name, action=IGNORED)
            ignored += 1
            continue
        if not name:
            report.add("error", "PRODUTO_SEM_NOME", sd.sheet, r.number, "Produto", None, "Produto sem nome: ignorado (não será importado).", key=key, action=IGNORED)
            ignored += 1
            continue
        groups.setdefault(key, []).append(ProductItem(cod, off, name, _s(r.values.get("family")), _s(r.values.get("project_code")), _s(r.values.get("site")), r.number))
    accepted, withheld, dup_rows = [], [], 0
    for key, items in groups.items():
        if len(items) == 1:
            accepted.append(items[0])
            continue
        diverg = [f for f in PRODUCT_COMPARE if len({_cmp(getattr(i, f)) for i in items}) > 1]
        rows = [{"linha": i.row, **{f: getattr(i, f) for f in PRODUCT_COMPARE}} for i in items]
        if not diverg:
            accepted.append(items[0])
            dup_rows += len(items) - 1
            report.add("warning", "PRODUTO_DUPLICIDADE_IDENTICA", sd.sheet, items[1].row, "Codigo Oficial", key, f"Código {key} repetido {len(items)}× com informações idênticas. Aproveitada a linha {items[0].row}; demais registradas.", key=key, action=DUPLICATE, linhas=rows)
        else:
            withheld.extend(items)
            report.add("error", "PRODUTO_CONFLITO", sd.sheet, items[0].row, ", ".join(diverg), key,
                       f"Código {key} aparece {len(items)}× com informações DIVERGENTES em: {', '.join(diverg)}. Nenhuma linha foi escolhida: retido para análise.", key=key, action=WITHHELD, campos_divergentes=diverg, linhas=rows)
    e = "produtos"
    report.count(e, "linhas_lidas", len(sd.rows)); report.count(e, "linhas_em_branco", sd.blank_rows)
    report.count(e, "codigos_distintos", len(groups)); report.count(e, "aproveitadas", len(accepted)); report.count(e, "duplicidades_identicas_(linhas_extras)", dup_rows)
    report.count(e, "retidas_por_conflito_(linhas)", len(withheld)); report.count(e, "codigos_em_conflito", len({i.code or i.official_code for i in withheld}) if withheld else 0); report.count(e, "ignoradas", ignored)
    report.count(e, "codigos_alfanumericos_preservados", len({k for k in groups if not k.isdigit()}))
    return accepted, withheld, {"lidas": len(sd.rows), "aproveitadas": len(accepted), "duplicadas": dup_rows, "retidas": len(withheld), "ignoradas": ignored}


# ----------------------------------------------------------------------------------------------- equipamentos
EQUIP_COMPARE = ("site", "sector", "stage", "period", "shift", "hours_available", "hours_debit", "setup_h", "troca_h", "campaign_lots", "oee_raw")
EQUIP_REQUIRED = ("site", "sector", "stage", "shift")


def analyze_equipment(sd: SheetData, report: ImportReport):
    groups: "OrderedDict[str, list]" = OrderedDict()
    ignored = 0
    for r in sd.rows:
        v = r.values
        name = _s(v.get("name"))
        if not name:
            report.add("error", "EQUIPAMENTO_SEM_NOME", sd.sheet, r.number, "Equipamento", None, "Linha com dados de equipamento mas sem identificação: ignorada.", action=IGNORED)
            ignored += 1
            continue
        item = EquipmentItem(name, _s(v.get("site")), _s(v.get("sector")), _s(v.get("stage")), _s(v.get("period")), _s(v.get("shift")), _num(v.get("hours_available")),
                             _num(v.get("hours_debit")), _num(v.get("effective_time")), _num(v.get("setup_h")), _num(v.get("troca_h")), _num(v.get("campaign_lots")), _s(v.get("tag")),
                             r.number, v.get("oee"), r.formats.get("oee", ""), v.get("oee_cogtive"), r.formats.get("oee_cogtive", ""))
        groups.setdefault(normalize(name), []).append(item)
    accepted, withheld, dup_rows = [], [], 0
    for key, items in groups.items():
        if len(items) > 1:
            diverg = [f for f in EQUIP_COMPARE if len({_cmp(getattr(i, f)) for i in items}) > 1]
            rows = [{"linha": i.row, **{f: getattr(i, f) for f in EQUIP_COMPARE}} for i in items]
            if diverg:
                withheld.extend(items)
                report.add("error", "EQUIPAMENTO_CONFLITO", sd.sheet, items[0].row, ", ".join(diverg), items[0].name, f"Equipamento '{items[0].name}' aparece {len(items)}× com informações DIVERGENTES em: {', '.join(diverg)}. Retido para análise.", key=items[0].name, action=WITHHELD, campos_divergentes=diverg, linhas=rows)
                continue
            dup_rows += len(items) - 1
            report.add("warning", "EQUIPAMENTO_DUPLICIDADE_IDENTICA", sd.sheet, items[1].row, "Equipamento", items[0].name, f"Equipamento '{items[0].name}' repetido {len(items)}× com informações idênticas. Aproveitada a linha {items[0].row}.", key=items[0].name, action=DUPLICATE, linhas=rows)
        it = items[0]
        accepted.append(it)
        missing = [f for f in EQUIP_REQUIRED if not getattr(it, f)]
        if missing:
            report.add("warning", "EQUIPAMENTO_INCOMPLETO", sd.sheet, it.row, ", ".join(missing), None, f"Equipamento '{it.name}' sem: {', '.join(missing)}. Importável, com pendência.", key=it.name, action=WARNING, campos_ausentes=missing)
        if it.hours_available is None or it.hours_available == 0:
            report.add("warning", "EQUIPAMENTO_SEM_HORAS_DISPONIVEIS", sd.sheet, it.row, "Horas Disp", it.hours_available, f"Equipamento '{it.name}' com horas disponíveis {'zero' if it.hours_available == 0 else 'ausentes'} (sem capacidade no período).", key=it.name, action=WARNING)
        if it.hours_debit is None:
            report.add("info", "EQUIPAMENTO_SEM_HORAS_DE_DEBITO", sd.sheet, it.row, "Horas de Debito", None, f"Equipamento '{it.name}' sem 'Horas de Débito' preenchida (tratada como não informada, não como zero).", key=it.name, action=INFO)
    e = "equipamentos"
    report.count(e, "linhas_lidas", len(sd.rows)); report.count(e, "nomes_distintos", len(groups)); report.count(e, "aproveitados", len(accepted))
    report.count(e, "duplicidades_identicas_(linhas_extras)", dup_rows); report.count(e, "retidos_por_conflito_(linhas)", len(withheld)); report.count(e, "ignoradas", ignored)
    return accepted, withheld, {"lidas": len(sd.rows), "aproveitadas": len(accepted), "duplicadas": dup_rows, "retidas": len(withheld), "ignoradas": ignored}


# ----------------------------------------------------------------------------------------------- OEE
def detect_oee_unit(raws: list, fmts: list) -> tuple:
    """Unidade de origem da coluna: 'fraction' | 'percent' | 'ambiguous', com a evidência usada."""
    nums = [(_num(r), f) for r, f in zip(raws, fmts) if _num(r) is not None]
    if not nums:
        return "fraction", "sem valores numéricos"
    if sum(1 for _, f in nums if "%" in (f or "")) * 2 >= len(nums):
        return "fraction", "formato percentual do Excel (o valor é guardado como fração: 0,41 aparece como 41%)"
    nz = [v for v, _ in nums if v > 0]
    if not nz:
        return "fraction", "todos os valores são zero"
    le1 = sum(1 for v in nz if v <= 1) / len(nz)
    if le1 >= 0.9:
        return "fraction", f"{le1:.0%} dos valores não nulos estão entre 0 e 1 (sem formato %)"
    if (1 - le1) >= 0.9 and all(v <= 100 for v in nz):
        return "percent", f"{1 - le1:.0%} dos valores não nulos estão entre 1 e 100 (sem formato %)"
    return "ambiguous", f"valores misturados (≤1: {le1:.0%}); não é possível determinar a unidade com segurança"


def interpret_oee(items: list, report: ImportReport, sheet: str) -> list:
    readings = []
    for field_, source, rawattr, fmtattr in (("OEE", "import", "oee_raw", "oee_fmt"), ("OEE COGTIVE", "cogtive", "oee_cogtive_raw", "oee_cogtive_fmt")):
        raws = [getattr(i, rawattr) for i in items]
        if all(r in (None, "") for r in raws):
            continue
        unit, evidence = detect_oee_unit(raws, [getattr(i, fmtattr) for i in items])
        report.add("info", "OEE_UNIDADE_DETECTADA", sheet, None, field_, unit, f"Coluna {field_}: unidade de origem = {unit} ({evidence}). Representação interna: fração de 0 a 1.", action=INFO, unidade=unit, evidencia=evidence)
        for it in items:
            raw, fmt = getattr(it, rawattr), getattr(it, fmtattr)
            status, value, cell_unit = None, None, unit
            if raw is None or (isinstance(raw, str) and not raw.strip()):
                status = "empty"
            elif isinstance(raw, bool):
                status = "invalid"
            else:
                num = _num(raw)
                text_pct = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*%\s*", raw) if isinstance(raw, str) else None
                if text_pct:
                    num, cell_unit = float(text_pct.group(1).replace(",", ".")) / 100, "fraction"
                elif num is None:
                    status = "invalid"
                elif "%" in (fmt or ""):
                    cell_unit = "fraction"
                if status is None:
                    if cell_unit == "ambiguous":
                        status = "ambiguous_unit"
                    else:
                        frac = num / 100 if cell_unit == "percent" else num
                        value = frac
                        status = "invalid" if frac < 0 else "zero" if frac == 0 else "ok" if frac <= 1 else "above_100"
                        if status == "invalid":
                            value = None
            readings.append(OEEReading(it.name, it.row, raw, fmt, cell_unit, value if status in ("ok", "zero", "above_100") else None, status, source, evidence))
            r = readings[-1]
            if status == "zero":
                report.add("warning", "OEE_ZERO", sheet, it.row, field_, raw, f"OEE de '{it.name}' é ZERO informado: importável (não é valor ausente) e deve ser confirmado.", key=it.name, action=WARNING)
            elif status == "empty":
                report.add("warning", "OEE_VAZIO", sheet, it.row, field_, None, f"OEE de '{it.name}' vazio: nenhum registro de OEE será criado (vazio não é zero).", key=it.name, action=INFO)
            elif status == "invalid":
                report.add("error", "OEE_INVALIDO", sheet, it.row, field_, raw, f"OEE de '{it.name}' inválido ({raw!r}): não será importado.", key=it.name, action=IGNORED)
            elif status == "above_100":
                report.add("warning", "OEE_ACIMA_DE_100", sheet, it.row, field_, raw, f"OEE de '{it.name}' = {value:.1%} (acima de 100%). Unidade da coluna: {cell_unit}. Valor mantido FORA da base até validação; nada foi reescalado.", key=it.name, action=WITHHELD, valor_fracao=value)
            elif status == "ambiguous_unit":
                report.add("error", "OEE_UNIDADE_AMBIGUA", sheet, it.row, field_, raw, f"OEE de '{it.name}' ({raw!r}): unidade da coluna não determinável com segurança. Requer validação.", key=it.name, action=WITHHELD)
    return readings


# ----------------------------------------------------------------------------------------------- rotas
STEP_COMPARE = ("role", "stage", "speed", "lot", "considered")
_YES, _NO = {"sim", "s", "true", "1", "yes", "y"}, {"nao", "n", "false", "0", "no"}


def _role(v) -> str:
    if isinstance(v, bool):
        return "official" if v else "alternative"
    n = normalize(v)
    return "official" if n in _YES else "alternative" if n in _NO else "unknown"


def _bool(v) -> Optional[bool]:
    if isinstance(v, bool):
        return v
    n = normalize(v)
    return True if n in _YES else False if n in _NO else None


def analyze_routes(sd: SheetData, report: ImportReport, product_codes: set, withheld_products: set, equipment_names: set):
    steps_by_key: "OrderedDict[tuple, list]" = OrderedDict()
    ignored, withheld_prod_rows = [], []
    withheld_products_seen = defaultdict(list)
    for r in sd.rows:
        v = r.values
        code, equip, stage = norm_code(v.get("product_code")), _s(v.get("equipment")), _s(v.get("stage"))
        seq_raw = v.get("sequence")
        seq_num = _num(seq_raw)
        if not code:
            report.add("error", "ETAPA_SEM_PRODUTO", sd.sheet, r.number, "Codigo PA", None, "Etapa sem código de produto: ignorada.", action=IGNORED); ignored.append(r.number); continue
        if not equip:
            report.add("error", "ETAPA_SEM_EQUIPAMENTO", sd.sheet, r.number, "Equipamento", None, f"Etapa do produto {code} sem equipamento: ignorada (rota potencialmente incompleta).", key=code, action=IGNORED); ignored.append(r.number); continue
        if seq_num is None or not float(seq_num).is_integer() or seq_num < 1:
            report.add("error", "ETAPA_SEQUENCIA_INVALIDA", sd.sheet, r.number, "Sequencia Interna Etapa", seq_raw, f"Etapa do produto {code} ({equip}) com sequência ausente/inválida ({seq_raw!r}): ignorada.", key=code, action=IGNORED); ignored.append(r.number); continue
        role = _role(v.get("official"))
        if "official" in sd.columns and role == "unknown":
            report.add("warning", "ETAPA_ROTA_OFICIAL_INVALIDA", sd.sheet, r.number, "Rota Oficial", v.get("official"), f"'Rota Oficial' com valor não reconhecido ({v.get('official')!r}): etapa mantida com papel 'desconhecido'.", key=code, action=WARNING)
        speed, lot = _num(v.get("speed")), _num(v.get("lot"))
        for fld, raw, val in (("Velocidade", v.get("speed"), speed), ("Lote padrão", v.get("lot"), lot)):
            if raw not in (None, "") and val is None:
                report.add("warning", "ETAPA_VALOR_NAO_NUMERICO", sd.sheet, r.number, fld, raw, f"{fld} não numérico ({raw!r}) na etapa do produto {code}: gravado como ausente.", key=code, action=WARNING)
        step = StepItem(code, _s(v.get("product_name")), int(seq_num), stage, equip, role, _bool(v.get("considered")), speed, lot, _num(v.get("utilization")), r.number)
        steps_by_key.setdefault((code, step.sequence, normalize(equip)), []).append(step)
    accepted, withheld, duplicate = [], [], []
    for (code, seq, _), items in steps_by_key.items():
        if len(items) > 1:
            diverg = [f for f in STEP_COMPARE if len({_cmp(getattr(i, f)) for i in items}) > 1]
            rows = [{"linha": i.row, **{f: getattr(i, f) for f in STEP_COMPARE}} for i in items]
            if diverg:
                withheld.extend(items)
                kind = "papel oficial × alternativo" if "role" in diverg else ", ".join(diverg)
                report.add("error", "ETAPA_CONFLITO", sd.sheet, items[0].row, ", ".join(diverg), code, f"Produto {code}, sequência {seq}, equipamento '{items[0].equipment}': {len(items)} linhas divergentes ({kind}). Nenhuma foi escolhida: retidas para análise.", key=code, action=WITHHELD, campos_divergentes=diverg, linhas=rows)
                continue
            duplicate.extend(items[1:])
            report.add("warning", "ETAPA_DUPLICIDADE_IDENTICA", sd.sheet, items[1].row, "Etapa", code, f"Produto {code}, sequência {seq}, equipamento '{items[0].equipment}': {len(items)} linhas idênticas. Aproveitada a linha {items[0].row}.", key=code, action=DUPLICATE, linhas=rows)
        accepted.append(items[0])
    final, by_prod_withheld = [], defaultdict(list)
    for s in accepted:
        if s.product_code in withheld_products:
            withheld.append(s); by_prod_withheld[s.product_code].append(s.row)
        else:
            final.append(s)
    for code, rows in by_prod_withheld.items():
        report.add("warning", "ETAPA_DE_PRODUTO_RETIDO", sd.sheet, rows[0], "Codigo PA", code, f"{len(rows)} etapa(s) do produto {code} retidas porque o produto está em conflito na aba Produtos.", key=code, action=WITHHELD, linhas=rows)
    # relações: posições (produto, sequência) com opções oficiais e alternativas
    pos = defaultdict(list)
    for s in final:
        pos[(s.product_code, s.sequence)].append(s)
    for (code, seq), opts in pos.items():
        stages = {s.stage for s in opts}
        if len(stages) > 1:
            report.add("warning", "POSICAO_COM_ETAPAS_DIFERENTES", sd.sheet, opts[0].row, "Etapa", sorted(stages), f"Produto {code}, sequência {seq}: a mesma posição tem etapas diferentes {sorted(stages)}.", key=code, action=WARNING)
        if not any(o.role == "official" for o in opts):
            report.add("warning", "POSICAO_SEM_EQUIPAMENTO_OFICIAL", sd.sheet, opts[0].row, "Rota Oficial", None, f"Produto {code}, sequência {seq} ({opts[0].stage}): nenhuma opção marcada como oficial ({len(opts)} alternativa(s)). Rota oficial incompleta.", key=code, action=WARNING)
    seen_prod, seen_eq = set(), set()
    for s in final:
        if s.product_code not in product_codes and s.product_code not in seen_prod:
            seen_prod.add(s.product_code)
            report.add("warning", "PRODUTO_DA_ROTA_NAO_CADASTRADO", sd.sheet, s.row, "Codigo PA", s.product_code, f"Produto {s.product_code} ('{s.product_name}') tem rota mas não está na aba Produtos. Nenhum cadastro foi criado automaticamente.", key=s.product_code, action=WARNING)
        if normalize(s.equipment) not in equipment_names and normalize(s.equipment) not in seen_eq:
            seen_eq.add(normalize(s.equipment))
            report.add("warning", "EQUIPAMENTO_DA_ROTA_NAO_CADASTRADO", sd.sheet, s.row, "Equipamento", s.equipment, f"Equipamento '{s.equipment}' usado em rota mas ausente na aba Equipamentos. Nenhum cadastro foi criado automaticamente.", key=s.equipment, action=WARNING)
    e = "etapas"
    every = [i for items in steps_by_key.values() for i in items]
    report.count(e, "produtos_distintos_nas_linhas_lidas", len({i.product_code for i in every}))
    report.count(e, "equipamentos_distintos_nas_linhas_lidas", len({normalize(i.equipment) for i in every}))
    report.count(e, "linhas_com_Rota_Oficial_Sim", sum(1 for i in every if i.role == "official")); report.count(e, "linhas_com_Rota_Oficial_Nao", sum(1 for i in every if i.role == "alternative"))
    report.count(e, "linhas_lidas", len(sd.rows)); report.count(e, "aproveitadas", len(final)); report.count(e, "duplicidades_identicas_(linhas_extras)", len(duplicate))
    report.count(e, "retidas_(conflito_ou_produto_retido)", len(withheld)); report.count(e, "ignoradas", len(ignored))
    report.count(e, "papel_oficial", sum(1 for s in final if s.role == "official")); report.count(e, "papel_alternativo", sum(1 for s in final if s.role == "alternative"))
    report.count(e, "produtos_com_etapas", len({s.product_code for s in final})); report.count(e, "posicoes_(produto,sequencia)", len(pos))
    report.count(e, "posicoes_com_alternativas", sum(1 for o in pos.values() if len(o) > 1)); report.count(e, "equipamentos_distintos", len({normalize(s.equipment) for s in final}))
    return final, withheld, duplicate, ignored, {"lidas": len(sd.rows), "aproveitadas": len(final), "duplicadas": len(duplicate), "retidas": len(withheld), "ignoradas": len(ignored)}


# ----------------------------------------------------------------------------------------------- orquestração
def analyze_workbook(path: str) -> AnalysisResult:
    import os
    report = ImportReport(file_name=os.path.basename(path), file_sha256=file_sha256(path))
    result = AnalysisResult(report)
    wb = open_workbook(path)
    data = {}
    for kind in ("produtos", "equipamentos", "rotas"):
        try:
            data[kind] = read_sheet(wb, kind)
            sd = data[kind]
            result.sheets[kind] = {"aba": sd.sheet, "linha_do_cabecalho": sd.header_row, "linhas_de_dados": len(sd.rows), "linhas_em_branco": sd.blank_rows,
                                   "colunas_mapeadas": {k: v[1] for k, v in sd.columns.items()}, "colunas_nao_mapeadas": sd.unmapped, "campos_opcionais_ausentes": sd.missing_optional}
            for f in sd.missing_optional:
                if (kind, f) in {("rotas", "speed"), ("rotas", "lot"), ("rotas", "official"), ("equipamentos", "oee"), ("produtos", "family")}:
                    report.add("warning", "COLUNA_AUSENTE", sd.sheet, sd.header_row, f, None, f"Coluna do campo '{f}' não encontrada na aba {sd.sheet}: o dado correspondente NÃO será importado.", action=WARNING)
        except WorkbookError as exc:
            result.fatal.append(str(exc))
            report.add("error", "ABA_OU_CABECALHO_NAO_ENCONTRADO", kind, None, "", None, str(exc), action=WITHHELD)
    if "produtos" in data:
        result.products, result.products_withheld, rp = analyze_products(data["produtos"], report)
        result.reconciliation["produtos"] = rp
    if "equipamentos" in data:
        result.equipment, result.equipment_withheld, re_ = analyze_equipment(data["equipamentos"], report)
        result.oee = interpret_oee(result.equipment, report, data["equipamentos"].sheet)
        report.count("oee", "registros_identificados_(coluna_OEE)", sum(1 for o in result.oee if o.source == "import"))
        for cnt in ("ok", "zero", "empty", "invalid", "above_100", "ambiguous_unit"):
            report.count("oee", cnt, sum(1 for o in result.oee if o.status == cnt and o.source == "import"))
        report.count("oee", "linhas_de_equipamento_retidas_sem_leitura", len(result.equipment_withheld))
        result.reconciliation["equipamentos"] = re_
    if "rotas" in data:
        pcodes = {p.official_code or p.code for p in result.products + result.products_withheld} | {p.code for p in result.products + result.products_withheld if p.code}
        withheld_codes = {p.official_code or p.code for p in result.products_withheld}
        enames = {normalize(e.name) for e in result.equipment + result.equipment_withheld}
        result.steps, result.steps_withheld, result.steps_duplicate, result.steps_ignored, rr = analyze_routes(data["rotas"], report, pcodes, withheld_codes, enames)
        result.reconciliation["etapas"] = rr
    for name, rec in result.reconciliation.items():
        total = rec["aproveitadas"] + rec["duplicadas"] + rec["retidas"] + rec["ignoradas"]
        rec["conciliado"] = total == rec["lidas"]
    return result
