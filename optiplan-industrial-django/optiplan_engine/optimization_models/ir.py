"""Modelo MILP neutro de solver (Intermediate Representation). Os adaptadores de solver só lêem isto."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class VarDef:
    name: str
    lb: float = 0.0
    ub: Optional[float] = None
    integer: bool = False
    binary: bool = False
    obj: float = 0.0


@dataclass
class ConstraintDef:
    name: str
    tag: str                  # origem da restrição (demand | capacity | lower | link | material ...)
    coeffs: dict              # {índice da variável: coeficiente}
    ub: Optional[float] = None
    lb: Optional[float] = None
    meta: dict = field(default_factory=dict)


@dataclass
class MipModel:
    name: str
    sense: str = "max"
    variables: list = field(default_factory=list)
    constraints: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)
