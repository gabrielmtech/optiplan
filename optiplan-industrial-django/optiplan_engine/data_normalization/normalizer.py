"""Normalização dos dados do V10. Duas políticas, executadas lado a lado pela paridade:

- "as_is": preserva o comportamento do V10 (duplicatas, restrições por linha). Só substitui o que o torna
  matematicamente indefinido (lote em branco -> lote da rota), e REGISTRA a substituição.
- "normalized": remove duplicatas e usa uma linha de demanda por produto.
Nenhuma política altera lote divergente, preço ou OEE: apenas registra.
"""
from __future__ import annotations

import copy
from collections import Counter, defaultdict

from ..model import DataSet, DemandRow, Issue


def normalize(ds: DataSet, policy: str) -> tuple[DataSet, list]:
    if policy not in ("as_is", "normalized"):
        raise ValueError("policy deve ser 'as_is' ou 'normalized'")
    out = copy.deepcopy(ds)
    log: list[Issue] = []
    route_lot = defaultdict(list)
    for s in out.stages:
        route_lot[(s.product, s.route)].append(s.lot)

    # --- Lote em branco: substituição declarada (sem ela o V10 salvo seria ilimitado) ----------------------
    blank = []
    for v in out.variables:
        if v.lot is None or v.lot <= 0:
            lots = route_lot.get((v.product, v.route))
            if lots and lots[0] > 0:
                blank.append({"produto": v.product, "rota": v.route, "substituido_por": lots[0]})
                v.lot = lots[0]
    if blank:
        log.append(Issue("LOT_BLANK_SUBSTITUTED", "warning",
                         f"{len(blank)} variável(is) com lote em branco; usado o lote da rota (Rotas_Abertas).", {"itens": blank}))
    still = [(v.product, v.route) for v in out.variables if v.lot is None or v.lot <= 0]
    if still:
        log.append(Issue("LOT_UNRESOLVED", "error", "Variáveis sem lote e sem lote de rota: serão limitadas a 0.", {"itens": still}))

    # --- Lote divergente entre a variável e a rota: apenas registro ---------------------------------------------
    diverg = []
    for v in out.variables:
        lots = route_lot.get((v.product, v.route))
        if lots and v.lot and abs(v.lot - lots[0]) > 1e-9:
            diverg.append({"produto": v.product, "rota": v.route, "lote_variavel": v.lot, "lote_rota": lots[0]})
    if diverg:
        log.append(Issue("LOT_DIVERGENT", "warning", f"{len(diverg)} variável(is) com lote diferente do lote da rota (mantido o lote da variável, como no V10).", {"itens": diverg[:50], "total": len(diverg)}))

    # --- Variáveis duplicadas (produto × rota) ---------------------------------------------------------------------
    counts = Counter((v.product, v.route) for v in out.variables)
    dup_vars = {k: n for k, n in counts.items() if n > 1}
    if dup_vars:
        log.append(Issue("DUP_VARIABLE", "warning", f"{len(dup_vars)} par(es) produto×rota duplicados em Volume_Consolidado.",
                         {"itens": [{"produto": k[0], "rota": k[1], "linhas": n} for k, n in dup_vars.items()]}))
    if policy == "normalized" and dup_vars:
        seen, kept = set(), []
        for v in out.variables:
            if (v.product, v.route) in seen:
                continue
            seen.add((v.product, v.route)); kept.append(v)
        for i, v in enumerate(kept):
            v.idx = i
        out.variables = kept
        log.append(Issue("DUP_VARIABLE_REMOVED", "info", "Duplicatas de variável removidas (mantida a primeira).", {"removidas": sum(n - 1 for n in dup_vars.values())}))

    # --- Demanda duplicada por produto (efeito do JOIN com Produtos duplicado) --------------------------------------
    by_prod = defaultdict(list)
    for d in out.demand:
        by_prod[d.product].append(d)
    dups = {p: rows for p, rows in by_prod.items() if len(rows) > 1}
    if dups:
        blocked = {p: rows for p, rows in dups.items() if min(r.demand_boxes for r in rows) <= 0 < max(r.demand_boxes for r in rows)}
        log.append(Issue("DUP_DEMAND_ROW", "warning",
                         f"{len(dups)} produto(s) com mais de uma linha de demanda ({sum(len(r) for r in dups.values())} linhas). "
                         f"No V10 a restrição é POR LINHA: o teto efetivo é o MÍNIMO das linhas.",
                         {"itens": [{"produto": p, "linhas": [r.demand_boxes for r in rows]} for p, rows in dups.items()]}))
        if blocked:
            lost = sum(max(r.demand_boxes for r in rows) for rows in blocked.values())
            log.append(Issue("DEMAND_BLOCKED_BY_ZERO_ROW", "warning",
                             f"{len(blocked)} produto(s) têm produção bloqueada por uma linha duplicada de demanda 0 (demanda 'perdida': {lost:,.0f} caixas).",
                             {"produtos": sorted(blocked), "demanda_caixas": lost}))
    if policy == "normalized" and dups:
        merged = []
        for p, rows in by_prod.items():
            top = max(rows, key=lambda r: r.demand_boxes)
            merged.append(DemandRow(product=p, demand_boxes=top.demand_boxes, boxes_per_unit=top.boxes_per_unit or next((r.boxes_per_unit for r in rows if r.boxes_per_unit), None), row=len(merged)))
        out.demand = merged
        log.append(Issue("DUP_DEMAND_MERGED", "info", "Demanda consolidada em 1 linha por produto (a linha que carrega a demanda; premissa a validar).", {"produtos": sorted(dups)}))

    # --- Informativos ------------------------------------------------------------------------------------------------
    zero = [e.name for e in out.equipment.values() if e.tempo_efetivo <= 0]
    if zero:
        used = {s.equipment for s in out.stages}
        log.append(Issue("EQUIPMENT_NO_CAPACITY", "warning", f"{len(zero)} equipamento(s) sem capacidade (OEE 0 ou sem turno): rotas por eles ficam sem produção.",
                         {"equipamentos": zero, "usados_em_rotas": sorted(set(zero) & used)}))
    unknown = sorted({s.equipment for s in out.stages} - set(out.equipment))
    if unknown:
        log.append(Issue("EQUIPMENT_UNKNOWN", "error" if policy == "normalized" else "warning", "Equipamentos de rota sem cadastro de capacidade.", {"equipamentos": unknown}))
    no_route = sorted({d.product for d in out.demand} - {v.product for v in out.variables})
    if no_route:
        log.append(Issue("PRODUCT_NO_ROUTE", "warning", f"{len(no_route)} produto(s) com demanda e sem rota: não podem ser produzidos.", {"produtos": no_route}))
    stages_by_route = defaultdict(list)
    for st in out.stages:
        stages_by_route[(st.product, st.route)].append(st.stage)
    single = sorted({p for (p, _), stg in stages_by_route.items() if len(stg) == 1})
    if single:
        log.append(Issue("ROUTE_SINGLE_STAGE", "info",
                         f"{sum(1 for stg in stages_by_route.values() if len(stg) == 1)} rota(s) com UMA única etapa ({len(single)} produto(s)). Pode ser escopo parcial legítimo ou rota incompleta: validar com a equipe (nada foi alterado).",
                         {"produtos": single}))
    out.issues = list(out.issues) + log
    out.meta = {**out.meta, "politica": policy}
    return out, log
