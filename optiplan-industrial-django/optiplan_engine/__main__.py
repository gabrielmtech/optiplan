"""CLI: python -m optiplan_engine {import-check|parity|operational} --xlsm ARQUIVO [opções]"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .contracts import EngineRequest
from .io.v10_loader import LoaderError, load_v10
from .optimization_history.store import save_run
from .scenario_engine.orchestrator import run, run_parity_pair
from .scenario_engine.report import render_pair, render_run


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="optiplan_engine", description="Motor de planejamento OptiPlan (sem Django, sem banco).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("import-check", "parity", "operational"):
        s = sub.add_parser(name)
        s.add_argument("--xlsm", required=True)
        s.add_argument("--out", default="engine_runs")
        if name != "import-check":
            s.add_argument("--objective", default="legacy" if name == "parity" else "units", choices=["legacy", "units", "value"])
            s.add_argument("--solver", default="cbc", choices=["cbc", "scip", "highs", "highs_direct"])
            s.add_argument("--price-unit", default="unconfirmed", choices=["unconfirmed", "per_box", "per_unit"])
            s.add_argument("--time-limit", type=float, default=60.0)
        if name == "operational":
            s.add_argument("--campaign-days", type=float, default=None)
            s.add_argument("--campaign-validated", action="store_true", help="só ative depois de a equipe validar a duração")
            s.add_argument("--roles", help="JSON equipamento -> papel (filler_controls_validation / final_reference / downstream)")
    a = p.parse_args(argv)
    try:
        if a.cmd == "import-check":
            ds = load_v10(a.xlsm)
            print(json.dumps({"contagens": ds.meta["contagens"], "tabelas": ds.meta["tabelas"], "cenario": ds.meta.get("cenario"),
                              "ocorrencias": [{"codigo": i.code, "severidade": i.severity, "mensagem": i.message} for i in ds.issues]}, ensure_ascii=False, indent=2))
            return 0
        os.makedirs(a.out, exist_ok=True)
        base = EngineRequest(xlsm_path=a.xlsm, objective=a.objective, solver=a.solver, price_unit=a.price_unit, time_limit_s=a.time_limit)
        if a.cmd == "parity":
            pair = run_pair = run_parity_pair(base)
            for k in ("as_is", "normalized"):
                save_run(pair[k].to_dict(), a.out)
            path = os.path.join(a.out, f"paridade_{pair['as_is'].run_id[:8]}.md")
            open(path, "x", encoding="utf-8").write(render_pair(pair))
            print(path)
            return 0
        base.mode = "operational"
        base.campaign_days, base.campaign_validated = a.campaign_days, a.campaign_validated
        if a.roles:
            base.roles = json.load(open(a.roles, encoding="utf-8"))
        r = run(base)
        save_run(r.to_dict(), a.out)
        path = os.path.join(a.out, f"operacional_{r.run_id[:8]}.md")
        open(path, "x", encoding="utf-8").write(render_run(r.to_dict()))
        print(path)
        return 0 if r.status in ("ok", "partial") else 2
    except (LoaderError, FileNotFoundError, FileExistsError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
