"""Validação INDEPENDENTE das soluções: recalcula restrições a partir do modelo e confere a linha do tempo."""
from __future__ import annotations

from ..optimization_models.ir import MipModel
from ..setup_engine.parity_setup import roundup_hours

TOL = 1e-6


def check_constraints(model: MipModel, values: list, tol: float = TOL) -> list:
    out = []
    for i, (v, x) in enumerate(zip(model.variables, values)):
        if x < v.lb - tol:
            out.append({"tipo": "producao_negativa", "variavel": v.name, "valor": x})
        if v.ub is not None and x > v.ub + tol:
            out.append({"tipo": "limite_superior", "variavel": v.name, "valor": x, "ub": v.ub})
        if (v.integer or v.binary) and abs(x - round(x)) > 1e-5:
            out.append({"tipo": "nao_inteira", "variavel": v.name, "valor": x})
    for c in model.constraints:
        lhs = sum(a * values[i] for i, a in c.coeffs.items())
        if c.ub is not None and lhs > c.ub + tol * max(1.0, abs(c.ub)):
            out.append({"tipo": f"viola_{c.tag}", "restricao": c.name, "lhs": lhs, "ub": c.ub})
        if c.lb is not None and lhs < c.lb - tol * max(1.0, abs(c.lb)):
            out.append({"tipo": f"viola_{c.tag}", "restricao": c.name, "lhs": lhs, "lb": c.lb})
    return out


def roundup_check(ds, model: MipModel, values: list) -> list:
    """Reavalia uma solução de PARIDADE com a regra ROUNDUP da aba Rotas (informativo: mostra o limite da aproximação fracionária)."""
    lots = model.meta["lots"]
    use = {}
    routes = {}
    for s in ds.stages:
        routes.setdefault((s.product, s.route), []).append(s)
    for i, v in enumerate(ds.variables):
        x = values[i]
        if x < 0.5:
            continue
        for s in routes.get((v.product, v.route), []):
            if s.equipment in ds.equipment and s.speed > 0 and s.lot > 0:
                use[s.equipment] = use.get(s.equipment, 0.0) + roundup_hours(lots[i] * x, s.speed, s.lot, s.campaign, s.setup_h, s.troca_h)
    out = []
    for e, h in sorted(use.items()):
        cap = ds.equipment[e].tempo_efetivo - ds.equipment[e].carga_acumulada
        if cap > 0 and h > cap * (1 + 1e-9):
            out.append({"equipamento": e, "horas_roundup": h, "capacidade_h": cap, "carga": h / cap})
    return out


def validate_timeline(results: list, windows: dict, setup_h: dict, campaign_days: dict, tol: float = 1e-6) -> list:
    """Invariantes da linha do tempo por equipamento."""
    problems = []
    for r in results:
        evs = sorted(r.events, key=lambda e: (e.start, e.end))
        last_prod, last_end_prod, camp_start = None, 0.0, None
        prev_end = 0.0
        for e in evs:
            if e.start < prev_end - tol:
                problems.append({"tipo": "sobreposicao", "equipamento": r.equipment, "evento": (e.kind, e.start, e.end)})
            prev_end = max(prev_end, e.end)
            if e.kind == "setup":
                if abs((e.end - e.start) - setup_h.get(r.equipment, 0.0)) > tol:
                    problems.append({"tipo": "setup_com_duracao_errada", "equipamento": r.equipment, "duracao": e.end - e.start})
                camp_start = None
                continue
            if not any(s - tol <= e.start and e.end <= en + tol for s, en in windows.get(r.equipment, [])):
                problems.append({"tipo": "producao_fora_do_calendario", "equipamento": r.equipment, "evento": (e.start, e.end)})
            if last_prod is not None and last_prod != e.product:
                # exige um setup entre a última produção do código anterior e esta
                if not any(x.kind == "setup" and x.product == e.product and last_end_prod - tol <= x.start and x.end <= e.start + tol for x in evs):
                    problems.append({"tipo": "troca_de_codigo_sem_setup", "equipamento": r.equipment, "de": last_prod, "para": e.product, "em": e.start})
            days = campaign_days.get(r.equipment)
            if days:
                if camp_start is None:
                    camp_start = e.start
                if e.end > camp_start + days * 24 + tol:
                    problems.append({"tipo": "producao_apos_vencimento_de_campanha", "equipamento": r.equipment, "fim": e.end, "vencimento": camp_start + days * 24})
            last_prod, last_end_prod = e.product, e.end
        # produção planejada total confere com o somatório dos eventos
        if r.events and abs(sum(e.quantity for e in r.events if e.kind == "production") - r.produced) > 1e-3 * max(1.0, r.produced):
            problems.append({"tipo": "quantidade_inconsistente", "equipamento": r.equipment})
    return problems
