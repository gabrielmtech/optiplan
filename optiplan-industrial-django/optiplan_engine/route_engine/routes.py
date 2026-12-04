"""Rotas: agrupamento e elegibilidade. TODAS as rotas de cada produto entram no modelo (nunca só a primeira)."""
from __future__ import annotations

from collections import defaultdict

from ..model import DataSet


def group_routes(ds: DataSet) -> dict:
    """{(produto, índice da rota): [StageRow, ...]}"""
    out = defaultdict(list)
    for s in ds.stages:
        out[(s.product, s.route)].append(s)
    return dict(out)


def routes_per_product(ds: DataSet) -> dict:
    out = defaultdict(list)
    for (p, r) in group_routes(ds):
        out[p].append(r)
    return {p: sorted(rs) for p, rs in out.items()}


def route_ineligibility(ds: DataSet, key: tuple, normalized: bool) -> list:
    """Motivos objetivos (derivados dos dados) pelos quais a rota NÃO pode produzir. Vazio = elegível."""
    reasons = []
    stages = group_routes(ds).get(key)
    if not stages:
        return ["rota sem etapas cadastradas"]
    for s in stages:
        if s.speed <= 0:
            reasons.append(f"etapa '{s.stage}' ({s.equipment}) com velocidade <= 0")
        if s.lot <= 0:
            reasons.append(f"etapa '{s.stage}' ({s.equipment}) com lote <= 0")
        if normalized and s.equipment not in ds.equipment:
            reasons.append(f"equipamento '{s.equipment}' sem cadastro de capacidade")
    return reasons
