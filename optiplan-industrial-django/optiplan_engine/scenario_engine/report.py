"""Relatórios em Markdown a partir das respostas do motor (sem recalcular nada)."""
from __future__ import annotations


def _n(v, d=0):
    return "—" if v is None else f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _plan_table(r, limit=20) -> list:
    rows = sorted(r["plan"], key=lambda x: -x["volume_caixas"])[:limit]
    out = ["| Produto | Rota | Lotes | Volume (cx) | Unidades | Equipamentos |", "|---|---|---|---|---|---|"]
    for x in rows:
        out.append(f"| {x['produto']} | {x['rota']} | {x['lotes']} | {_n(x['volume_caixas'])} | {_n(x['unidades'])} | {'; '.join(x['equipamentos'])} |")
    return out


def render_run(r: dict) -> str:
    L = [f"# Execução {r['run_id']} — modo {r['mode']} / objetivo {r['objective']} / dados '{r['data_policy']}'", ""]
    if r.get("reference_label"):
        L += [f"> **{r['reference_label']}**", ""]
    L += [f"- Status: **{r['status']}** {r['message']}", f"- Motor {r['engine_version']} · solver {r['solver'].get('nome')} ({r['solver'].get('versao')}) · tempo do solver {_n(r['solver'].get('tempo_s'), 2)} s",
          f"- Impressão digital dos dados: `{r['input_fingerprint'][:16]}…`", f"- OEE: {r['oee_reference']}", f"- Fonte: {r['data_source'].get('origem')}", ""]
    if r["status"] not in ("ok", "partial"):
        return "\n".join(L)
    t = r["totals"]
    L += ["## Resultado", f"- Valor do objetivo: **{_n(r['objective_value'], 1)}**", f"- Demanda de referência: {_n(t['demanda_caixas'])} cx · planejado: {_n(t['volume_planejado_caixas'])} cx · cobertura **{(t['cobertura'] or 0):.1%}**",
          f"- Unidades: {_n(t['unidades'])} · lotes: {t['lotes']} · variáveis ativas: {t['variaveis_ativas']}", ""]
    L += ["## Maiores volumes por produto e rota", *_plan_table(r), ""]
    L += ["## Equipamentos mais carregados", "| Equipamento | Carga (h) | Capacidade (h) | Utilização |", "|---|---|---|---|"]
    L += [f"| {e['equipamento']} | {_n(e['carga_h'], 1)} | {_n(e['capacidade_h'], 1)} | {(e['utilizacao'] or 0):.1%} |" for e in r["equipment_load"][:10]]
    L += ["", "## Gargalos e restrições ativas"] + [f"- {g['equipamento']}: {g['utilizacao']:.1%}" for g in r["explanation"].get("gargalos", [])[:6]]
    blocked = [x for x in r["demand_coverage"] if x["bloqueado_por_linha_duplicada"]]
    if blocked:
        L += ["", "## Produtos bloqueados por linha duplicada de demanda"] + [f"- {x['produto']}: demanda {_n(x['demanda_referencia_caixas'])} cx, teto efetivo {_n(x['teto_efetivo_caixas'])} cx" for x in blocked]
    if r.get("timeline"):
        L += ["", "## Linha do tempo (camada 2)", "| Equipamento | Produção (h) | Setups | Horas de setup | Fim (h) | Cabe no calendário |", "|---|---|---|---|---|---|"]
        for e, tl in sorted(r["timeline"].items(), key=lambda kv: -kv[1]["producao_h"])[:12]:
            L.append(f"| {e} | {_n(tl['producao_h'], 1)} | {tl['setups']} | {_n(sum(tl['horas_de_setup'].values()), 1)} | {_n(tl['fim_h'], 1)} | {'sim' if tl['completo'] else 'NÃO'} |")
        L += ["", "### Laço entre camadas"] + [f"- Iteração {i['iteracao']}: objetivo {_n(i['objetivo'])}; equipamentos que não cabiam: {i['equipamentos_sem_caber'] or 'nenhum'}" for i in r["iterations"]]
    v = r["validation"]
    L += ["", "## Validação independente", f"- Restrições do modelo violadas: {len(v.get('violacoes_do_modelo', []))}"]
    if "violacoes_da_linha_do_tempo" in v:
        L.append(f"- Invariantes da linha do tempo violados: {len(v['violacoes_da_linha_do_tempo'])}")
    ru = v.get("verificacao_roundup_aba_rotas", {}).get("equipamentos_acima_de_100pct")
    if ru:
        L += [f"- Com a regra ROUNDUP da aba Rotas, {len(ru)} equipamento(s) passam de 100%: " + "; ".join(f"{x['equipamento']} {x['carga']:.0%}" for x in ru)]
    L += ["", "## Alertas"] + ([f"- {a}" for a in r["alerts"]] or ["- nenhum"])
    L += ["", "## Dados: ocorrências registradas"] + [f"- [{i['severidade']}] {i['codigo']}: {i['mensagem']}" for i in r["issues"]]
    L += ["", f"## Materiais: {r['materials'].get('estado')}", r["materials"].get("motivo", ""), f"## Monitorador: {r['monitor'].get('estado')}", r["monitor"].get("mensagem", "")]
    return "\n".join(L)


def render_pair(pair: dict) -> str:
    c, a, b = pair["comparison"], pair["as_is"].to_dict(), pair["normalized"].to_dict()
    L = ["# Paridade V10 — modelo reconstruído, duas políticas de dados lado a lado", "", f"> **{c['referencia']}**", "",
         "| | V10 'como está' | Normalizado |", "|---|---|---|",
         f"| Objetivo (legado do V10) | {_n(c.get('objetivo_as_is'), 1)} | {_n(c.get('objetivo_normalizado'), 1)} |",
         f"| Volume planejado (cx) | {_n(c.get('volume_as_is_caixas'))} | {_n(c.get('volume_normalizado_caixas'))} |",
         f"| Unidades | {_n(c.get('unidades_as_is'))} | {_n(c.get('unidades_normalizado'))} |",
         f"| Variáveis / restrições | {a['totals']['modelo']['variaveis']} / {a['totals']['modelo']['restricoes']} | {b['totals']['modelo']['variaveis']} / {b['totals']['modelo']['restricoes']} |", ""]
    if c.get("divergencia"):
        L += [f"**{c['notificacao']}**", "", "### Produtos com volume diferente", "| Produto | V10 como está (cx) | Normalizado (cx) | Diferença |", "|---|---|---|---|"]
        L += [f"| {x['produto']} | {_n(x['as_is'])} | {_n(x['normalizado'])} | {_n(x['diferenca'])} |" for x in c["produtos_com_volume_diferente"]]
        L += ["", "### Causas (classificação)"] + [f"- **{x['classe']}**: {x['causa']}" for x in c["causas"]]
    L += ["", "### Validação cruzada de solver"] + [f"- {k}: {v['solver_principal']} = {_n(v['objetivo_principal'], 1)} · {v['solver_cruzado']} = {_n(v['objetivo_cruzado'], 1)} → {'concordam' if v['concordam'] else 'DIVERGEM'}" for k, v in c.get("validacao_cruzada_de_solver", {}).items()]
    L += ["", "### Dados do V10 que o normalizador registrou"] + [f"- [{i['severidade']}] {i['codigo']}: {i['mensagem']}" for i in a["issues"]]
    return "\n".join(L)
