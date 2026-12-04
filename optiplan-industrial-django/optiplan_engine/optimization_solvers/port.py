"""Porta de solver: o modelo industrial não conhece o solver."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Protocol

from ..optimization_models.ir import MipModel


@dataclass
class SolveResult:
    status: str                     # optimal | feasible | infeasible | unbounded | error
    objective: Optional[float]
    values: list
    runtime_s: float
    backend: str
    version: str = ""
    options: dict = field(default_factory=dict)
    message: str = ""


class SolverPort(Protocol):
    name: str

    def solve(self, model: MipModel, time_limit_s: float = 60.0, rel_gap: float = 0.0) -> SolveResult: ...
