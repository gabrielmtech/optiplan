"""Adaptador HiGHS direto (highspy). Usado também como validação cruzada contra o CBC."""
from __future__ import annotations

import time

import numpy as np

from ..optimization_models.ir import MipModel
from .port import SolveResult


class HighsSolver:
    name = "highspy"

    def solve(self, model: MipModel, time_limit_s: float = 60.0, rel_gap: float = 0.0) -> SolveResult:
        import highspy
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", float(time_limit_s))
        h.setOptionValue("mip_rel_gap", float(rel_gap))
        inf = highspy.kHighsInf
        n = len(model.variables)
        for v in model.variables:
            ub = 1.0 if v.binary else (inf if v.ub is None else v.ub)
            h.addVar(v.lb, ub)
        integ = [i for i, v in enumerate(model.variables) if v.integer or v.binary]
        if integ:
            h.changeColsIntegrality(len(integ), np.array(integ, dtype=np.int32), np.array([highspy.HighsVarType.kInteger] * len(integ)))
        sign = -1.0 if model.sense == "max" else 1.0
        h.changeColsCost(n, np.arange(n, dtype=np.int32), np.array([sign * v.obj for v in model.variables], dtype=float))
        for c in model.constraints:
            if not c.coeffs:
                continue
            idx = np.array(list(c.coeffs.keys()), dtype=np.int32)
            h.addRow(-inf if c.lb is None else c.lb, inf if c.ub is None else c.ub, len(idx), idx, np.array(list(c.coeffs.values()), dtype=float))
        t = time.time()
        h.run()
        dt = time.time() - t
        ms = h.getModelStatus()
        label = h.modelStatusToString(ms)
        st = {"Optimal": "optimal", "Infeasible": "infeasible", "Unbounded": "unbounded", "Unbounded or infeasible": "unbounded"}.get(label, "feasible" if "limit" in label.lower() else "error")
        vals = list(h.getSolution().col_value) if st in ("optimal", "feasible") else []
        obj = sign * h.getInfo().objective_function_value if vals else None
        return SolveResult(st, obj, vals, dt, self.name, version=f"highs {h.version()}" if hasattr(h, "version") else "highs", options={"time_limit_s": time_limit_s, "rel_gap": rel_gap}, message=label)


def get_solver(name: str):
    from .ortools_solver import OrtoolsSolver
    key = name.lower()
    if key in ("cbc", "scip", "highs"):
        return OrtoolsSolver(key)
    if key in ("highs_direct", "highspy"):
        return HighsSolver()
    raise ValueError(f"solver desconhecido: {name}. Use cbc, scip, highs ou highs_direct.")
