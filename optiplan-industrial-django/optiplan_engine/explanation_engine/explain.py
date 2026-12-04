"""Explicações DERIVADAS dos dados, variáveis e restrições efetivamente usados (nada é inventado a posteriori)."""
from __future__ import annotations

from collections import defaultdict


def explain_solution(ds, model, values: list, objective: str, top: int = 12) -> dict:
    meta = model.meta
    lots = meta["lots"]
    x = {i: values[i] for i in range(len(ds.variables))}
    chosen = defaultdict(list)
    for i, v in enumerate(ds.variables):
        if x[i] > 0.5:
            eqs = sorted({s.equipment for s in ds.stages if s.product == v.product and s.route == v.route})
            chosen[v.product].append({"rota": v.route, "lotes": round(x[i]), "volume_caixas": lots[i] * round(x[i]), "equipamentos": eqs})
    binding, util = [], {}
    for c in model.constraints:
        lhs = sum(a * values[i] for i, a in c.coeffs.items())
        if c.tag == "capacity" and c.ub:
            util[c.meta["equipamento"]] = lhs / c.ub if c.ub > 0 else None
            if c.ub > 0 and lhs / c.ub >= 0.999:
                binding.append({"tipo": "capacidade", "equipamento": c.meta["equipamento"], "uso": lhs, "limite_h": c.ub})
        if c.tag == "demand" and c.ub is not None and c.ub > 0 and lhs >= c.ub - 1e-6:
            binding.append({"tipo": "demanda_atendida", "produto": c.meta["produto"], "volume": lhs, "demanda": c.ub})
    saturated = {b["equipamento"] for b in binding if b["tipo"] == "capacidade"}
    discarded = []
    prod_routes = defaultdict(list)
    for i, v in enumerate(ds.variables):
        prod_routes[v.product].append(i)
    for p, idx in prod_routes.items():
        if len(idx) < 2 or not any(x[i] > 0.5 for i in idx):
            continue
        for i in idx:
            if x[i] > 0.5:
                continue
            v = ds.variables[i]
            eqs = sorted({s.equipment for s in ds.stages if s.product == p and s.route == v.route})
            if i in meta["ineligible"]:
                why = "inelegível: " + "; ".join(meta["ineligible"][i])
            elif any(ds.equipment.get(e) and ds.equipment[e].tempo_efetivo <= 0 for e in eqs):
                why = "usa equipamento sem capacidade (OEE 0 ou sem turno)"
            elif saturated & set(eqs):
                why = f"usa equipamento(s) saturado(s): {sorted(saturated & set(eqs))}"
            else:
                why = "não selecionada: o solver preferiu outra combinação de rotas para o objetivo (sem restrição ativa específica da rota)"
            discarded.append({"produto": p, "rota": v.route, "motivo": why})
    ranking = sorted(((e, u) for e, u in util.items() if u is not None), key=lambda t: -t[1])
    return {"objetivo": objective, "rotas_escolhidas": {p: r for p, r in list(chosen.items())[:200]},
            "restricoes_ativas": binding, "gargalos": [{"equipamento": e, "utilizacao": round(u, 4)} for e, u in ranking[:top]],
            "rotas_descartadas": discarded[:200], "total_rotas_descartadas": len(discarded)}
