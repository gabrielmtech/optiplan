"""Adaptador OR-Tools (pywraplp): CBC, SCIP ou HiGHS. CBC é o solver do OpenSolver (referência de paridade)."""
from __future__ import annotations

import time

from ..optimization_models.ir import MipModel
from .port import SolveResult


class OrtoolsSolver:
    def __init__(self, backend: str = "CBC"):
        self.backend = backend.upper()
        self.name = f"ortools-{self.backend.lower()}"

    def solve(self, model: MipModel, time_limit_s: float = 60.0, rel_gap: float = 0.0) -> SolveResult:
        from ortools.linear_solver import pywraplp
        solver = pywraplp.Solver.CreateSolver(self.backend)
        if solver is None:
            return SolveResult("error", None, [], 0.0, self.name, message=f"backend '{self.backend}' indisponível")
        inf = solver.infinity()
        xs = []
        for i, v in enumerate(model.variables):
            ub = inf if v.ub is None else v.ub
            if v.binary:
                xs.append(solver.BoolVar(v.name))
            elif v.integer:
                xs.append(solver.IntVar(v.lb, ub, v.name))
            else:
                xs.append(solver.NumVar(v.lb, ub, v.name))
        for c in model.constraints:
            if not c.coeffs:
                continue
            ct = solver.Constraint(-inf if c.lb is None else c.lb, inf if c.ub is None else c.ub, c.name)
            for i, a in c.coeffs.items():
                ct.SetCoefficient(xs[i], float(a))
        obj = solver.Objective()
        for i, v in enumerate(model.variables):
            if v.obj:
                obj.SetCoefficient(xs[i], float(v.obj))
        obj.SetMaximization() if model.sense == "max" else obj.SetMinimization()
        solver.SetTimeLimit(int(time_limit_s * 1000))
        params = pywraplp.MPSolverParameters()
        params.SetDoubleParam(pywraplp.MPSolverParameters.RELATIVE_MIP_GAP, rel_gap)
        t = time.time()
        status = solver.Solve(params)
        dt = time.time() - t
        names = {pywraplp.Solver.OPTIMAL: "optimal", pywraplp.Solver.FEASIBLE: "feasible", pywraplp.Solver.INFEASIBLE: "infeasible", pywraplp.Solver.UNBOUNDED: "unbounded"}
        st = names.get(status, "error")
        vals = [x.solution_value() for x in xs] if st in ("optimal", "feasible") else []
        return SolveResult(st, solver.Objective().Value() if vals else None, vals, dt, self.name, version=solver.SolverVersion(),
                           options={"time_limit_s": time_limit_s, "rel_gap": rel_gap})
