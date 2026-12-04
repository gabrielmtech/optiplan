"""Construtores do MILP agregado (camada 1).

PARIDADE V10 (reconstruído): variáveis inteiras de lotes x[p,r]; restrições de demanda (por linha), de capacidade
(fração de setup/troca do V10, OEE só sobre o tempo disponível) e AG>=AC; objetivo legado, unidades ou valor.

OPERACIONAL: mesmas variáveis; capacidade em TEMPO DE RELÓGIO: produção/(velocidade x OEE) + setup por troca de código
(binária u[p,e]) <= horas disponíveis do calendário. OEE só no tempo produtivo; o setup NÃO é dividido por OEE.
Vencimento de campanha NÃO entra aqui: é tratado pelo sequenciador (camada 2) e realimentado pelo laço.
"""
from __future__ import annotations

import math
from collections import defaultdict

from ..industrial_rules.rules import FINANCIAL_BLOCK_MESSAGE, PRICE_UNITS_CONFIRMED, FinancialBlocked
from ..model import DataSet
from ..route_engine.routes import group_routes, route_ineligibility
from ..setup_engine.parity_setup import fractional_hours_per_x
from .ir import ConstraintDef, MipModel, VarDef


class EngineInputError(Exception):
    pass


def _boxes_per_unit(ds: DataSet) -> dict:
    out = {}
    for d in ds.demand:
        if d.boxes_per_unit and d.boxes_per_unit > 0:
            out.setdefault(d.product, d.boxes_per_unit)
    return out


def _objective_coeffs(ds: DataSet, objective: str, price_unit: str, lots: list) -> list:
    bpu = _boxes_per_unit(ds)
    coeffs = []
    if objective == "legacy":
        return [v.aj * v.price * v.pendencia for v in ds.variables]
    if objective == "units":
        missing = sorted({v.product for v in ds.variables if v.product not in bpu})
        if missing:
            raise EngineInputError(f"Estratégia de unidades sem 'Caixas' (unidades por caixa) para: {missing[:10]}")
        return [lots[i] * bpu[v.product] for i, v in enumerate(ds.variables)]
    if objective == "value":
        if price_unit not in PRICE_UNITS_CONFIRMED:
            raise FinancialBlocked(FINANCIAL_BLOCK_MESSAGE)
        if price_unit == "per_box":
            return [lots[i] * v.price for i, v in enumerate(ds.variables)]
        missing = sorted({v.product for v in ds.variables if v.product not in bpu})
        if missing:
            raise EngineInputError(f"Valor por unidade exige 'Caixas' para: {missing[:10]}")
        return [lots[i] * bpu[v.product] * v.price for i, v in enumerate(ds.variables)]
    raise ValueError("objective deve ser legacy, units ou value")


def _variables(ds: DataSet, objective: str, price_unit: str, normalized: bool, demand_cap: dict | None):
    routes = group_routes(ds)
    lots = [v.lot or 0.0 for v in ds.variables]
    obj = _objective_coeffs(ds, objective, price_unit, lots)
    ineligible, vdefs = {}, []
    for i, v in enumerate(ds.variables):
        why = route_ineligibility(ds, (v.product, v.route), normalized)
        if lots[i] <= 0:
            why = why + ["lote da variável <= 0"]
        ub = None
        if why:
            ineligible[i] = why
            ub = 0.0
        elif demand_cap is not None and demand_cap.get(v.product) is not None:
            ub = float(math.floor(demand_cap[v.product] / lots[i] + 1e-9))
        vdefs.append(VarDef(f"x[{v.product}|{v.route}|{i}]", 0.0, ub, True, False, obj[i]))
    return routes, lots, vdefs, ineligible


def build_parity_model(ds: DataSet, objective: str = "legacy", price_unit: str = "unconfirmed", capacity_scale: dict | None = None):
    normalized = ds.meta.get("politica") == "normalized"
    routes, lots, vdefs, ineligible = _variables(ds, objective, price_unit, normalized, None)
    model = MipModel(name=f"paridade_v10[{ds.meta.get('politica', 'sem_politica')}|{objective}]", variables=vdefs)
    load = defaultdict(lambda: defaultdict(float))        # equipamento -> {i: horas por lote}
    for i, v in enumerate(ds.variables):
        if i in ineligible:
            continue
        for s in routes.get((v.product, v.route), []):
            if s.equipment not in ds.equipment:
                continue                                    # as_is: ignorado (registrado pelo normalizador)
            load[s.equipment][i] += fractional_hours_per_x(lots[i], s.speed, s.lot, s.campaign, s.setup_h, s.troca_h)
    scale = capacity_scale or {}
    for e, coefs in load.items():
        spec = ds.equipment[e]
        cap = spec.tempo_efetivo * scale.get(e, 1.0) - spec.carga_acumulada
        model.constraints.append(ConstraintDef(f"cap[{e}]", "capacity", dict(coefs), ub=cap, meta={"equipamento": e, "capacidade_h": cap}))
    by_prod = defaultdict(list)
    for i, v in enumerate(ds.variables):
        by_prod[v.product].append(i)
    for d in ds.demand:                                     # UMA restrição por linha de demanda (como o V10)
        idx = by_prod.get(d.product)
        if idx:
            model.constraints.append(ConstraintDef(f"demand[{d.product}#{d.row}]", "demand", {i: lots[i] for i in idx}, ub=d.demand_boxes,
                                                   meta={"produto": d.product, "linha": d.row, "demanda_caixas": d.demand_boxes}))
    for i, v in enumerate(ds.variables):
        if v.indice > 0:
            model.constraints.append(ConstraintDef(f"lower[{i}]", "lower", {i: lots[i]}, lb=v.indice, meta={"produto": v.product}))
    model.meta = {"lots": lots, "load": {e: dict(c) for e, c in load.items()}, "ineligible": ineligible, "mode": "parity"}
    return model


def _setup_hours(ds: DataSet) -> dict:
    out = {}
    for name, spec in ds.equipment.items():
        vals = [s.setup_h for s in ds.stages if s.equipment == name and s.setup_h]
        out[name] = spec.setup_h if spec.setup_h is not None else (max(set(vals), key=vals.count) if vals else 0.0)
    return out


def build_operational_model(ds: DataSet, objective: str, price_unit: str, available_hours: dict, capacity_scale: dict | None = None):
    if ds.meta.get("politica") != "normalized":
        raise EngineInputError("O modo operacional exige dados normalizados.")
    demand = {}
    for d in ds.demand:
        demand[d.product] = max(demand.get(d.product, 0.0), d.demand_boxes)
    routes, lots, vdefs, ineligible = _variables(ds, objective, price_unit, True, demand)
    setup = _setup_hours(ds)
    scale = capacity_scale or {}
    unavailable = {e for e, spec in ds.equipment.items() if spec.oee <= 0 or available_hours.get(e, 0.0) <= 0}
    for i, v in enumerate(ds.variables):                   # rota por equipamento indisponível não produz
        if i in ineligible:
            continue
        if any(s.equipment in unavailable for s in routes.get((v.product, v.route), [])):
            ineligible[i] = [f"equipamento indisponível: {sorted({s.equipment for s in routes[(v.product, v.route)] if s.equipment in unavailable})}"]
            vdefs[i].ub = 0.0
    model = MipModel(name=f"operacional[{objective}]", variables=vdefs)
    run_h = defaultdict(lambda: defaultdict(float))
    pairs = defaultdict(set)                               # (produto, equipamento) -> {i}
    for i, v in enumerate(ds.variables):
        if i in ineligible:
            continue
        for s in routes.get((v.product, v.route), []):
            run_h[s.equipment][i] += lots[i] / (s.speed * ds.equipment[s.equipment].oee)
            pairs[(v.product, s.equipment)].add(i)
    u_index = {}
    for (p, e), idxs in sorted(pairs.items()):
        u_index[(p, e)] = len(model.variables)
        model.variables.append(VarDef(f"u[{p}|{e}]", 0.0, 1.0, True, True, 0.0))
        big = demand.get(p, 0.0)
        model.constraints.append(ConstraintDef(f"link[{p}|{e}]", "link", {**{i: lots[i] for i in idxs}, u_index[(p, e)]: -big}, ub=0.0, meta={"produto": p, "equipamento": e}))
    for e, coefs in run_h.items():
        cap = available_hours.get(e, 0.0) * scale.get(e, 1.0)
        c = dict(coefs)
        for (p, ee), ui in u_index.items():
            if ee == e and setup[e] > 0:
                c[ui] = setup[e]
        model.constraints.append(ConstraintDef(f"cap[{e}]", "capacity", c, ub=cap, meta={"equipamento": e, "capacidade_h": cap, "setup_h": setup[e]}))
    for p, d in demand.items():
        idx = [i for i, v in enumerate(ds.variables) if v.product == p]
        if idx:
            model.constraints.append(ConstraintDef(f"demand[{p}]", "demand", {i: lots[i] for i in idx}, ub=d, meta={"produto": p, "demanda_caixas": d}))
    model.meta = {"lots": lots, "run_h": {e: dict(c) for e, c in run_h.items()}, "setup_h": setup, "ineligible": ineligible, "mode": "operational",
                  "n_x": len(ds.variables), "u_index": {f"{p}|{e}": i for (p, e), i in u_index.items()}}
    return model
