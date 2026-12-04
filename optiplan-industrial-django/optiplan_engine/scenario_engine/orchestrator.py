"""Orquestrador: EngineRequest -> EngineResponse.

PARIDADE: MILP do V10 reconstruído (objetivo legado/unidades/valor), políticas 'as_is' e 'normalized'.
OPERACIONAL: camada 1 (MILP com setup por troca de código e OEE só no tempo produtivo) + camada 2 (sequenciador)
+ laço: se o sequenciador mostra que o plano não cabe no calendário, a capacidade do equipamento é reduzida e o
MILP é resolvido de novo (cada iteração é registrada).
"""
from __future__ import annotations

import datetime as dt
import time
from collections import defaultdict

from .. import REFERENCE_LABEL
from ..adapters.monitor import safe_fetch
from ..capacity_engine.capacity import equipment_windows, total_hours
from ..contracts import EngineRequest, EngineResponse
from ..data_normalization.normalizer import normalize
from ..explanation_engine.explain import explain_solution
from ..flow_engine.flow import estimate_buffer
from ..industrial_rules.rules import CampaignConfig, FinancialBlocked, RoleMap
from ..io.v10_loader import load_v10
from ..material_engine.materials import evaluate_materials
from ..optimization_models.builders import EngineInputError, build_operational_model, build_parity_model
from ..optimization_solvers.highs_solver import get_solver
from ..route_engine.routes import group_routes
from ..setup_engine.sequencer import Job, sequence_equipment
from ..validation_engine.validator import check_constraints, roundup_check, validate_timeline


def _issues(ds, log) -> list:
    return [{"codigo": i.code, "severidade": i.severity, "mensagem": i.message, "detalhes": i.details} for i in log]


def _dataset(req: EngineRequest):
    if req.dataset is not None:
        return req.dataset
    if not req.xlsm_path:
        raise EngineInputError("Informe xlsm_path ou dataset.")
    return load_v10(req.xlsm_path)


def _plan_rows(ds, values, lots, bpu) -> list:
    rows = []
    for i, v in enumerate(ds.variables):
        n = round(values[i])
        if n > 0:
            vol = lots[i] * n
            eqs = sorted({s.equipment for s in ds.stages if s.product == v.product and s.route == v.route})
            rows.append({"produto": v.product, "rota": v.route, "lotes": n, "tamanho_lote": lots[i], "volume_caixas": vol,
                         "unidades": vol * bpu[v.product] if v.product in bpu else None, "equipamentos": eqs})
    return rows


def _coverage(ds, rows) -> tuple:
    vol = defaultdict(float)
    for r in rows:
        vol[r["produto"]] += r["volume_caixas"]
    per = defaultdict(list)
    for d in ds.demand:
        per[d.product].append(d.demand_boxes)
    out = []
    for p, ds_ in sorted(per.items()):
        ref, cap = max(ds_), min(ds_)
        out.append({"produto": p, "demanda_referencia_caixas": ref, "teto_efetivo_caixas": cap, "volume_planejado_caixas": vol.get(p, 0.0),
                    "nao_atendida_caixas": max(0.0, ref - vol.get(p, 0.0)), "linhas_de_demanda": len(ds_),
                    "bloqueado_por_linha_duplicada": cap < ref})
    tot_d, tot_v = sum(o["demanda_referencia_caixas"] for o in out), sum(o["volume_planejado_caixas"] for o in out)
    return out, {"demanda_caixas": tot_d, "volume_planejado_caixas": tot_v, "cobertura": (tot_v / tot_d) if tot_d else None}


def _materials_block(req, today=None) -> dict:
    today = today or dt.date.today()
    st = evaluate_materials(req.bom, req.material_stock, req.purchases, today + dt.timedelta(days=30), today)
    return {"estado": st.state, "motivo": st.reason, "max_produzivel": st.max_producible, "riscos": st.risks, "fontes": st.sources}


def _monitor_block(req) -> dict:
    if req.monitor is None:
        return {"estado": "nao_configurado", "mensagem": "Sem monitorador: planejamento segue com dados cadastrados/importados."}
    now = dt.datetime.now(dt.timezone.utc)
    snap = safe_fetch(req.monitor, now)
    fresh = snap.freshness(now, dt.timedelta(hours=1))
    msg = {"indisponível": "Monitorador indisponível: planejamento continua sem dados em tempo real.",
           "desatualizado": "Dados do monitorador DESATUALIZADOS: não são tempo real.", "atual": "Dados do monitorador atuais."}[fresh]
    return {"estado": fresh, "fonte": snap.source, "simulado": snap.simulated, "ultima_atualizacao": snap.fetched_at, "eventos": len(snap.events),
            "duplicados_descartados": snap.duplicates_dropped, "fora_de_ordem": snap.out_of_order, "erros": snap.errors, "mensagem": msg}


def run(req: EngineRequest) -> EngineResponse:
    t0 = time.time()
    resp = EngineResponse(mode=req.mode, objective=req.objective, request=req.echo())
    try:
        raw = _dataset(req)
        resp.data_source = {"origem": raw.source, "contagens": raw.meta.get("contagens", {}), "tabelas": raw.meta.get("tabelas", {}), "cenario": raw.meta.get("cenario")}
        resp.monitor, resp.materials = _monitor_block(req), _materials_block(req)
        if req.mode == "parity":
            _run_parity(req, raw, resp)
        elif req.mode == "operational":
            _run_operational(req, raw, resp)
        else:
            raise EngineInputError("mode deve ser 'parity' ou 'operational'.")
    except FinancialBlocked as exc:
        resp.status, resp.message = "blocked", str(exc)
    except EngineInputError as exc:
        resp.status, resp.message = "error", str(exc)
    resp.runtime_s = time.time() - t0
    return resp


def _gap(req) -> float:
    """Padrão: 0 (exato) só na paridade com o objetivo legado; 0,1% nos demais (provar o ótimo exato é caro e os solvers convergem ao mesmo valor)."""
    if req.rel_gap is not None:
        return req.rel_gap
    return 0.0 if (req.mode == "parity" and req.objective == "legacy") else 0.001


def _solve(req, model, resp):
    solver = get_solver(req.solver)
    gap = _gap(req)
    res = solver.solve(model, req.time_limit_s, gap)
    if gap > 0 and not any("gap relativo" in a for a in resp.alerts):
        resp.alerts.append(f"Resolvido com gap relativo de {gap:.2%}: solução ótima dentro dessa tolerância (prova de otimalidade exata não exigida).")
    if res.status == "feasible":
        resp.alerts.append("Solver parou por limite de tempo: solução viável, SEM prova de otimalidade.")
    resp.solver = {"nome": res.backend, "versao": res.version, "opcoes": res.options, "status": res.status, "tempo_s": res.runtime_s}
    return res


def _run_parity(req, raw, resp):
    policy = req.data_policy
    ds, log = normalize(raw, policy)
    resp.data_policy, resp.input_fingerprint = policy, ds.fingerprint()
    resp.reference_label = REFERENCE_LABEL
    resp.oee_reference = "V10: OEE e Tempo Efetivo salvos na tabela Equipamentos__2 (OEE sobre o TEMPO disponível, uma única vez)."
    resp.issues = _issues(ds, ds.issues)
    model = build_parity_model(ds, req.objective, req.price_unit)
    res = _solve(req, model, resp)
    if res.status not in ("optimal", "feasible"):
        resp.status, resp.message = res.status, f"Solver retornou '{res.status}'."
        return
    lots, vals = model.meta["lots"], res.values
    bpu = {d.product: d.boxes_per_unit for d in ds.demand if d.boxes_per_unit}
    resp.plan = _plan_rows(ds, vals, lots, bpu)
    resp.demand_coverage, cov = _coverage(ds, resp.plan)
    loads = []
    for c in model.constraints:
        if c.tag == "capacity":
            use = sum(a * vals[i] for i, a in c.coeffs.items())
            loads.append({"equipamento": c.meta["equipamento"], "carga_h": use, "capacidade_h": c.ub, "utilizacao": (use / c.ub) if c.ub else None})
    resp.equipment_load = sorted(loads, key=lambda r: -(r["utilizacao"] or 0))
    units = sum(r["unidades"] or 0 for r in resp.plan)
    resp.objective_value = res.objective
    resp.totals = {**cov, "unidades": units, "lotes": sum(r["lotes"] for r in resp.plan), "variaveis_ativas": len(resp.plan), "modelo": {"variaveis": len(model.variables), "restricoes": len(model.constraints)}}
    resp.explanation = explain_solution(ds, model, vals, req.objective)
    viol = check_constraints(model, vals)
    ru = roundup_check(ds, model, vals)
    resp.validation = {"violacoes_do_modelo": viol, "ok": not viol, "verificacao_roundup_aba_rotas": {
        "descricao": "Reavaliação da mesma solução com a regra ROUNDUP da aba Rotas. Informativo: mostra o limite da aproximação fracionária do V10.",
        "equipamentos_acima_de_100pct": ru}}
    if ru:
        resp.alerts.append(f"{len(ru)} equipamento(s) passam de 100% quando o setup é arredondado (regra da aba Rotas): a aproximação fracionária subestima a carga.")
    resp.status = "ok" if not viol else "error"


def _calendar_windows(ds):
    if ds.calendar is None:
        raise EngineInputError("O modo operacional exige calendário (turnos/feriados) no conjunto de dados.")
    win = {}
    for name, spec in ds.equipment.items():
        win[name] = equipment_windows(ds.calendar, spec.turno, spec.horas_debito) if spec.turno else []
    return win


def _jobs_for(ds, model, vals, scale_info=None) -> dict:
    routes = group_routes(ds)
    lots = model.meta["lots"]
    jobs = defaultdict(list)
    for i, v in enumerate(ds.variables):
        n = round(vals[i])
        if n <= 0:
            continue
        for s in routes[(v.product, v.route)]:
            spec = ds.equipment[s.equipment]
            jobs[s.equipment].append(Job(v.product, lots[i] * n, s.lot, s.speed * spec.oee, v.route))
    return jobs


def _run_operational(req, raw, resp):
    ds, log = normalize(raw, "normalized")
    resp.data_policy, resp.input_fingerprint = "normalized", ds.fingerprint()
    resp.oee_reference = "Operacional: OEE do cadastro V10 aplicado SOMENTE ao tempo produtivo (velocidade x OEE); setup em tempo de relógio, sem OEE."
    resp.issues = _issues(ds, ds.issues)
    windows = _calendar_windows(ds)
    avail = {e: total_hours(w) for e, w in windows.items()}
    camp = CampaignConfig(req.campaign_days, req.campaign_validated)
    roles = RoleMap.from_dict(req.roles)
    camp_eq = roles.campaign_equipment(camp)
    if not camp.configured:
        resp.alerts.append("Campanha de validação NÃO ativada: duração não configurada/validada. Nenhum prazo foi assumido.")
    elif not camp_eq:
        resp.alerts.append("Campanha configurada, mas NENHUM equipamento está mapeado como envasadora que controla a validação: campanha não ativada.")
    if not roles.final_reference_equipment():
        resp.alerts.append("Encartuchadeira de referência NÃO mapeada: quantidade final por encartuchadeira e perda (envase - encartuchado) não calculadas.")
    resp.quantities = {"referencia_final_mapeada": bool(roles.final_reference_equipment()),
                       "aviso": "A quantidade final será a registrada pela encartuchadeira; a diferença para o envase será classificada como perda, preservando as quantidades intermediárias."}
    b = estimate_buffer(None, None, None, 0.0)
    resp.flow = {"buffer": b.value, "estimado": b.estimated, "motivo": b.reason}
    resp.alerts.append("Demanda herdada do V10 (líquida de WIP); demanda integral de produto acabado exige o dado bruto (pendente).")
    resp.alerts.append("'Troca de lote' (mesmo código) do V10 não é aplicada no modo operacional: regra operacional ainda não definida.")
    if req.assume_initial_setup:
        resp.alerts.append("Código inicial dos equipamentos desconhecido: um setup inicial é contabilizado por equipamento (conservador).")
    scale, iterations, final = {}, [], None
    res = model = seqs = None
    for it in range(1, req.max_iterations + 1):
        model = build_operational_model(ds, req.objective, req.price_unit, avail, scale)
        res = _solve(req, model, resp)
        if res.status not in ("optimal", "feasible"):
            resp.status, resp.message = res.status, f"Solver retornou '{res.status}'."
            return
        jobs = _jobs_for(ds, model, res.values)
        seqs = {}
        for e, js in jobs.items():
            seqs[e] = sequence_equipment(e, js, windows[e], model.meta["setup_h"].get(e, 0.0), req.campaign_days if e in camp_eq else None,
                                         req.initial_codes.get(e), req.assume_initial_setup)
        problems = {e: s for e, s in seqs.items() if not s.completed}
        iterations.append({"iteracao": it, "objetivo": res.objective, "equipamentos_sem_caber": {e: sum(u["quantidade"] for u in s.unscheduled) for e, s in problems.items()},
                           "escala_de_capacidade": dict(scale), "setups": {e: dict(s.setup_count) for e, s in seqs.items() if s.setup_count}})
        if not problems:
            break
        for e, s in problems.items():
            total = sum(j.quantity for j in jobs[e])
            ratio = (s.produced / total) if total > 0 else 0.5
            scale[e] = max(0.05, scale.get(e, 1.0) * min(0.999, ratio))
    lots, vals = model.meta["lots"], res.values
    bpu = {d.product: d.boxes_per_unit for d in ds.demand if d.boxes_per_unit}
    resp.plan = _plan_rows(ds, vals, lots, bpu)
    resp.demand_coverage, cov = _coverage(ds, resp.plan)
    resp.objective_value = res.objective
    resp.iterations = iterations
    loads = []
    for c in model.constraints:
        if c.tag == "capacity":
            use = sum(a * vals[i] for i, a in c.coeffs.items())
            loads.append({"equipamento": c.meta["equipamento"], "carga_h": use, "capacidade_h": c.meta["capacidade_h"], "utilizacao": use / c.meta["capacidade_h"] if c.meta["capacidade_h"] else None})
    resp.equipment_load = sorted(loads, key=lambda r: -(r["utilizacao"] or 0))
    resp.totals = {**cov, "unidades": sum(r["unidades"] or 0 for r in resp.plan), "lotes": sum(r["lotes"] for r in resp.plan), "variaveis_ativas": len(resp.plan)}
    setup_h = model.meta["setup_h"]
    resp.timeline = {e: {"fim_h": s.end_time, "producao_h": s.production_hours, "setups": s.setup_count, "horas_de_setup": s.setup_hours, "completo": s.completed,
                         "nao_programado": s.unscheduled, "campanha_ativa": s.campaign_active, "eventos": [e2.__dict__ for e2 in s.events], "notas": s.notes}
                     for e, s in sorted(seqs.items())}
    resp.explanation = explain_solution(ds, model, vals, req.objective)
    tl_problems = validate_timeline(list(seqs.values()), windows, setup_h, {e: req.campaign_days for e in camp_eq})
    viol = check_constraints(model, vals)
    resp.validation = {"violacoes_do_modelo": viol, "violacoes_da_linha_do_tempo": tl_problems, "ok": not viol and not tl_problems}
    incomplete = [e for e, s in seqs.items() if not s.completed]
    if incomplete:
        resp.alerts.append(f"Após {len(iterations)} iteração(ões) ainda há equipamento(s) cujo plano não cabe no calendário: {incomplete}.")
    resp.status = "ok" if resp.validation["ok"] and not incomplete else "partial"


def run_parity_pair(req: EngineRequest, cross_check_solver: str | None = "highs_direct") -> dict:
    """Executa o V10 'como está' e o normalizado, lado a lado, e explica as diferenças (sem forçar igualdade)."""
    import copy
    raw = _dataset(req)
    out = {}
    for policy in ("as_is", "normalized"):
        r = copy.copy(req)
        r.dataset, r.data_policy, r.mode = raw, policy, "parity"
        out[policy] = run(r)
    a, b = out["as_is"], out["normalized"]
    cmp = {"referencia": REFERENCE_LABEL}
    if a.status == "ok" and b.status == "ok":
        va = {r["produto"]: r["volume_caixas"] for r in _agg(a.plan)}
        vb = {r["produto"]: r["volume_caixas"] for r in _agg(b.plan)}
        changed = [{"produto": p, "as_is": va.get(p, 0.0), "normalizado": vb.get(p, 0.0), "diferenca": vb.get(p, 0.0) - va.get(p, 0.0)}
                   for p in sorted(set(va) | set(vb)) if abs(va.get(p, 0.0) - vb.get(p, 0.0)) > 1e-6]
        codes = {i["codigo"] for i in a.issues}
        causes = []
        if "DUP_DEMAND_ROW" in codes or "DEMAND_BLOCKED_BY_ZERO_ROW" in codes:
            causes.append({"classe": "Diferença de dados", "causa": "linhas de demanda duplicadas (restrição por linha do V10 usa o mínimo, inclusive 0)"})
        if "DUP_VARIABLE" in codes:
            causes.append({"classe": "Diferença de dados", "causa": "variáveis x[p,r] duplicadas em Volume_Consolidado"})
        if "LOT_BLANK_SUBSTITUTED" in codes:
            causes.append({"classe": "Diferença de dados", "causa": "lotes em branco substituídos pelo lote da rota em AMBAS as políticas (não explica a diferença entre elas)"})
        cmp.update({"objetivo_as_is": a.objective_value, "objetivo_normalizado": b.objective_value,
                    "diferenca_objetivo": (b.objective_value or 0) - (a.objective_value or 0),
                    "volume_as_is_caixas": a.totals["volume_planejado_caixas"], "volume_normalizado_caixas": b.totals["volume_planejado_caixas"],
                    "unidades_as_is": a.totals["unidades"], "unidades_normalizado": b.totals["unidades"],
                    "produtos_com_volume_diferente": changed, "causas": causes,
                    "divergencia": bool(changed) or abs((b.objective_value or 0) - (a.objective_value or 0)) > 1e-6})
        if cmp["divergencia"]:
            cmp["notificacao"] = "DIVERGÊNCIA entre o V10 'como está' e o normalizado. Não é erro do motor: veja 'causas'. Nenhuma igualdade foi forçada."
    if cross_check_solver and a.status == "ok":
        for policy, r in (("as_is", a), ("normalized", b)):
            r2 = copy.copy(req)
            r2.dataset, r2.data_policy, r2.solver, r2.mode = raw, policy, cross_check_solver, "parity"
            x = run(r2)
            cmp.setdefault("validacao_cruzada_de_solver", {})[policy] = {
                "solver_principal": out[policy].solver.get("nome"), "solver_cruzado": x.solver.get("nome"), "objetivo_principal": out[policy].objective_value,
                "objetivo_cruzado": x.objective_value, "tolerancia_relativa": _gap(req) + 1e-6,
                "concordam": abs((out[policy].objective_value or 0) - (x.objective_value or 0)) <= (_gap(req) + 1e-6) * max(1.0, abs(out[policy].objective_value or 0))}
    out["comparison"] = cmp
    return out


def _agg(plan):
    acc = defaultdict(float)
    for r in plan:
        acc[r["produto"]] += r["volume_caixas"]
    return [{"produto": p, "volume_caixas": v} for p, v in acc.items()]
