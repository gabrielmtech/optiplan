"""Carregador específico do Excel V10 (`Orçam Fevereiro ... UPPII - V10.xlsm`).

- Só LÊ o arquivo (openpyxl, valores em cache). Nenhuma macro é executada.
- Localiza as tabelas estruturadas pelas COLUNAS (não por nome de aba nem posição fixa), de modo que
  cabeçalhos deslocados de linha não quebram a importação.
- Códigos de produto são preservados como texto.
- Dados problemáticos NÃO são corrigidos aqui: viram `Issue`. Quem decide é o normalizador.
"""
from __future__ import annotations

import datetime as dt
import re
import warnings
from collections import Counter

from ..model import (CalendarSpec, DataSet, DemandRow, EquipmentSpec, Issue, ShiftDef, StageRow, VariableSpec,
                     norm_code)

REQUIRED = {
    "rotas_abertas": {"Codigo PA", "IndiceRota", "Etapa", "Equipamento", "Velocidade Und PA/Hs", "Lote Padrao PA CX",
                      "Campanha", "Setup", "Troca de Lote"},
    "volume_consolidado": {"Codigo PA", "IndiceRota", "Preço", "Pendencia", "Lote", "Volume", "Volume Simulado"},
    "volume_exclusivo": {"Codigo PA", "Volume Previsto Caixa S/ Rend", "Caixas", "Volume Previsto Und"},
    "equipamentos_sim": {"Equipamento", "OEE", "Tempo Efetivo", "Carga Máquina", "Carga Acumulada"},
    "equipamentos_cad": {"Equipamento", "Turno", "Horas Disp", "Horas de Debito", "Padrão Setup h"},
    "cal_turnos": {"Turno", "Horas Trabalhadas", "Desconsidera Feriados", "Desconsidera Domingo", "Desconsidera Sabado"},
    "cal_excecoes": {"Turno", "Semana", "Horas Trabalhadas"},
    "cal_feriados": {"Datas Desconsiderar"},
    "cal_cenarios": {"Codigo Cenario", "Data Inicio", "Data Fim"},
}


class LoaderError(Exception):
    """Falha de importação com mensagem clara (tabela ausente, ambígua, coluna obrigatória faltando)."""


def _clean_header(value) -> str:
    return re.sub(r"\s+", " ", str(value)).strip() if value is not None else ""


def _read_tables(workbook) -> dict:
    """{(aba, tabela): (cabeçalhos, linhas)} para todas as tabelas estruturadas do arquivo."""
    out = {}
    for ws in workbook.worksheets:
        for table in ws.tables.values():
            first, last = table.ref.split(":")
            rows = [[cell.value for cell in row] for row in ws[first:last]]
            if not rows:
                continue
            out[(ws.title, table.name)] = ([_clean_header(h) for h in rows[0]], rows[1:])
    return out


def _find(tables: dict, key: str):
    need = REQUIRED[key]
    hits = [(k, v) for k, v in tables.items() if need <= set(v[0])]
    if not hits:
        found = sorted({h for _, (hdrs, _) in tables.items() for h in hdrs} & need)
        missing = sorted(need - {h for _, (hdrs, _) in tables.items() for h in hdrs})
        raise LoaderError(f"Tabela '{key}' não encontrada. Colunas obrigatórias ausentes em todas as tabelas: {missing or 'combinação inexistente'} (presentes em alguma: {found}).")
    if len(hits) > 1:
        raise LoaderError(f"Tabela '{key}' ambígua: {[k for k, _ in hits]}.")
    return hits[0]


def _num(v, default=None):
    if v is None or isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dt.timedelta):
        return v.total_seconds() / 3600
    if isinstance(v, dt.time):
        return v.hour + v.minute / 60
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return default


def _rows(headers, rows):
    return [{h: r[i] if i < len(r) else None for i, h in enumerate(headers)} for r in rows]


def load_v10(path: str, scenario: str | None = None) -> DataSet:
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, data_only=True, keep_vba=False)
    tables = _read_tables(wb)
    issues: list[Issue] = []
    meta = {"arquivo": str(path), "tabelas": {}}

    def get(key):
        (sheet, name), (hdrs, rows) = _find(tables, key)
        meta["tabelas"][key] = {"aba": sheet, "tabela": name, "linhas": len(rows)}
        return hdrs, rows

    # --- Rotas abertas (linhas de etapa) ------------------------------------------------------------
    hdr, rows = get("rotas_abertas")
    stages = []
    for r in _rows(hdr, rows):
        code = norm_code(r["Codigo PA"])
        if not code:
            continue
        stages.append(StageRow(
            product=code, route=int(_num(r["IndiceRota"], 0)), stage=str(r["Etapa"] or ""), equipment=str(r["Equipamento"] or "").strip(),
            speed=_num(r["Velocidade Und PA/Hs"], 0.0), lot=_num(r["Lote Padrao PA CX"], 0.0), campaign=_num(r["Campanha"], 1.0),
            setup_h=_num(r["Setup"], 0.0), troca_h=_num(r["Troca de Lote"], 0.0),
            official=str(r.get("Rota Oficial", "Sim")).strip().lower() in ("sim", "s", "true", "1")))

    # --- Variáveis (Volume_Consolidado). A coluna imediatamente após 'Volume' (AJ no V10) é o coeficiente 'AJ' ---
    hdr, rows = get("volume_consolidado")
    aj_col = hdr[hdr.index("Volume") + 1] if hdr.index("Volume") + 1 < len(hdr) else None
    variables = []
    for i, r in enumerate(_rows(hdr, rows)):
        code = norm_code(r["Codigo PA"])
        if not code:
            continue
        variables.append(VariableSpec(
            idx=len(variables), product=code, route=int(_num(r["IndiceRota"], 0)), lot=_num(r["Lote"], None),
            price=_num(r["Preço"], 0.0) or 0.0, pendencia=_num(r["Pendencia"], 0.0) or 0.0,
            aj=_num(r.get(aj_col), 0.0) or 0.0, indice=_num(r.get("Indice"), 0.0) or 0.0, personalizar=str(r.get("Personalizar") or "")))
    meta["coluna_aj"] = aj_col

    # --- Demanda (Volume_Exclusivo): UMA linha por linha da tabela (duplicatas preservadas) --------------
    hdr, rows = get("volume_exclusivo")
    demand = []
    for i, r in enumerate(_rows(hdr, rows)):
        code = norm_code(r["Codigo PA"])
        if not code:
            continue
        demand.append(DemandRow(product=code, demand_boxes=_num(r["Volume Previsto Caixa S/ Rend"], 0.0) or 0.0,
                                boxes_per_unit=_num(r["Caixas"], None), row=i))

    # --- Equipamentos ------------------------------------------------------------------------------------
    hdr, rows = get("equipamentos_sim")
    equipment: dict[str, EquipmentSpec] = {}
    for r in _rows(hdr, rows):
        name = str(r["Equipamento"] or "").strip()
        if not name:
            continue
        equipment[name] = EquipmentSpec(name=name, stage=str(r.get("Etapa") or ""), oee=_num(r["OEE"], 0.0) or 0.0,
                                        tempo_efetivo=_num(r["Tempo Efetivo"], 0.0) or 0.0, carga_acumulada=_num(r["Carga Acumulada"], 0.0) or 0.0)
    hdr, rows = get("equipamentos_cad")
    seen = Counter()
    for r in _rows(hdr, rows):
        name = str(r["Equipamento"] or "").strip()
        if not name:
            continue
        seen[name] += 1
        if name not in equipment:
            continue
        e = equipment[name]
        e.turno = str(r.get("Turno") or "")
        e.horas_disp = _num(r["Horas Disp"], 0.0) or 0.0
        e.horas_debito = _num(r["Horas de Debito"], 0.0) or 0.0
        e.setup_h = _num(r.get("Padrão Setup h"), None)
        e.troca_h = _num(r.get("Padrão Troca de Lote h"), None)
        e.campanha_lotes = _num(r.get("Campanha Máxima Validada Numero lotes"), None)
    for name, n in seen.items():
        if n > 1 and name in equipment:
            issues.append(Issue("EQUIPMENT_DUPLICATE_CAD", "warning", f"Equipamento '{name}' aparece {n}× no cadastro; usada a última linha.", {"equipamento": name, "linhas": n}))

    # --- Calendário -----------------------------------------------------------------------------------------
    calendar = None
    try:
        hdr, rows = get("cal_turnos")
        shifts = {}
        for r in _rows(hdr, rows):
            if r["Turno"]:
                yes = lambda v: str(v).strip().lower() == "sim"
                shifts[str(r["Turno"])] = ShiftDef(str(r["Turno"]), _num(r["Horas Trabalhadas"], 0.0) or 0.0,
                                                    yes(r["Desconsidera Feriados"]), yes(r["Desconsidera Domingo"]), yes(r["Desconsidera Sabado"]))
        hdr, rows = get("cal_excecoes")
        exceptions = [(str(r["Turno"]), int(_num(r["Semana"], 0)), _num(r["Horas Trabalhadas"], 0.0) or 0.0) for r in _rows(hdr, rows) if r["Turno"]]
        hdr, rows = get("cal_feriados")
        holidays = sorted({r["Datas Desconsiderar"].date() for r in _rows(hdr, rows) if isinstance(r["Datas Desconsiderar"], dt.datetime)})
        hdr, rows = get("cal_cenarios")
        scen = [r for r in _rows(hdr, rows) if isinstance(r["Data Inicio"], dt.datetime) and isinstance(r["Data Fim"], dt.datetime)]
        if scenario:
            scen = [r for r in scen if str(r.get("Cenário")) == scenario] or scen
        if scen:
            calendar = CalendarSpec(start=scen[0]["Data Inicio"].date(), end=scen[0]["Data Fim"].date(), shifts=shifts, exceptions=exceptions, holidays=holidays)
            meta["cenario"] = str(scen[0].get("Cenário"))
    except LoaderError as exc:
        issues.append(Issue("CALENDAR_MISSING", "warning", f"Calendário não carregado: {exc}"))

    # --- Validação básica dos dados importados ---------------------------------------------------------------
    if not stages or not variables or not demand or not equipment:
        raise LoaderError(f"Dados insuficientes: etapas={len(stages)}, variáveis={len(variables)}, demanda={len(demand)}, equipamentos={len(equipment)}.")
    nonnum = sorted({s.product for s in stages if not s.product.isdigit()})
    if nonnum:
        issues.append(Issue("PRODUCT_CODE_TEXT", "info", "Códigos de produto não numéricos preservados como texto.", {"codigos": nonnum}))
    meta["contagens"] = {"produtos": len({v.product for v in variables}), "rotas": len({(v.product, v.route) for v in variables}),
                         "variaveis": len(variables), "linhas_de_etapa": len(stages), "equipamentos": len(equipment),
                         "linhas_de_demanda": len(demand)}
    return DataSet(source=str(path), equipment=equipment, stages=stages, variables=variables, demand=demand, calendar=calendar, issues=issues, meta=meta)
