"""Materiais como restrição de produção.

Ordem de uso: 1) estoque disponível; 2) compras CONFIRMADAS com recebimento previsto até a data de necessidade;
3) compras PREVISTAS, só como última alternativa e marcadas como RISCO. Compra futura nunca é tratada como
disponível hoje. SEM lista técnica (BOM) não se inventa consumo: a restrição fica PENDENTE DE DADOS e desligada.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Purchase:
    material: str
    quantity: float
    expected: dt.date
    confirmed: bool


@dataclass
class MaterialStatus:
    state: str                 # PENDENTE_DADOS | ATIVA
    reason: str
    max_producible: dict = field(default_factory=dict)   # produto -> quantidade
    risks: list = field(default_factory=list)
    sources: dict = field(default_factory=dict)


def evaluate_materials(bom: Optional[dict], stock: Optional[dict], purchases: Optional[list], need_date: dt.date, today: dt.date) -> MaterialStatus:
    """bom: {produto: {material: consumo por unidade de produto}}; stock: {material: qtd disponível}."""
    if not bom:
        return MaterialStatus("PENDENTE_DADOS", "Sem lista técnica (consumo de materiais por produto): restrição de materiais desabilitada. Nenhum consumo foi inventado.")
    stock, purchases = stock or {}, purchases or []
    avail, risks, sources = {}, [], {}
    for mat in {m for per in bom.values() for m in per}:
        s = max(0.0, stock.get(mat, 0.0))
        conf = sum(p.quantity for p in purchases if p.material == mat and p.confirmed and today <= p.expected <= need_date)
        prev = sum(p.quantity for p in purchases if p.material == mat and not p.confirmed and p.expected <= need_date)
        avail[mat] = (s, conf, prev)
        sources[mat] = {"estoque": s, "compra_confirmada": conf, "compra_prevista(risco)": prev}
    maxp = {}
    for prod, per in bom.items():
        firm = min((avail[m][0] + avail[m][1]) / q for m, q in per.items() if q > 0)
        total = min((sum(avail[m]) / q) for m, q in per.items() if q > 0)
        maxp[prod] = total
        if total > firm + 1e-9:
            risks.append({"produto": prod, "risco": "parte da produção depende de compra PREVISTA (não confirmada)", "quantidade_em_risco": total - firm})
    return MaterialStatus("ATIVA", "Materiais aplicados como limite de produção.", maxp, risks, sources)
