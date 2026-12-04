"""Contratos versionados: EngineRequest -> EngineResponse (dados serializáveis)."""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import uuid
from dataclasses import dataclass, field
from typing import Optional

from . import ENGINE_VERSION, SCHEMA_VERSION


@dataclass
class EngineRequest:
    mode: str = "parity"                    # parity | operational
    xlsm_path: Optional[str] = None
    dataset: object = None                  # DataSet já carregado (alternativa ao xlsm_path)
    data_policy: str = "as_is"              # só paridade: as_is | normalized
    objective: str = "legacy"               # legacy (só paridade) | units | value
    solver: str = "cbc"                     # cbc | scip | highs | highs_direct
    price_unit: str = "unconfirmed"         # unconfirmed | per_box | per_unit
    campaign_days: Optional[float] = None
    campaign_validated: bool = False
    roles: dict = field(default_factory=dict)
    initial_codes: dict = field(default_factory=dict)
    assume_initial_setup: bool = True
    max_iterations: int = 6
    time_limit_s: float = 60.0
    rel_gap: Optional[float] = None         # None: paridade 0 (exato); operacional 0,001 (0,1%)
    monitor: object = None                  # MonitorAdapter (opcional; nunca bloqueia)
    bom: Optional[dict] = None
    material_stock: Optional[dict] = None
    purchases: Optional[list] = None
    user: str = ""
    scenario_id: str = ""
    schema_version: str = SCHEMA_VERSION

    def echo(self) -> dict:
        d = {k: v for k, v in dataclasses.asdict(self).items() if k not in ("dataset", "monitor", "bom", "material_stock", "purchases")}
        d["tem_monitor"] = self.monitor is not None
        d["tem_bom"] = bool(self.bom)
        return d


@dataclass
class EngineResponse:
    schema_version: str = SCHEMA_VERSION
    engine_version: str = ENGINE_VERSION
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    created_at: str = field(default_factory=lambda: dt.datetime.now(dt.timezone.utc).isoformat())
    status: str = "ok"                      # ok | partial | blocked | infeasible | error
    mode: str = ""
    objective: str = ""
    data_policy: str = ""
    message: str = ""
    reference_label: str = ""
    request: dict = field(default_factory=dict)
    input_fingerprint: str = ""
    data_source: dict = field(default_factory=dict)
    solver: dict = field(default_factory=dict)
    runtime_s: float = 0.0
    objective_value: Optional[float] = None
    totals: dict = field(default_factory=dict)
    plan: list = field(default_factory=list)
    equipment_load: list = field(default_factory=list)
    demand_coverage: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    alerts: list = field(default_factory=list)
    explanation: dict = field(default_factory=dict)
    validation: dict = field(default_factory=dict)
    timeline: dict = field(default_factory=dict)
    iterations: list = field(default_factory=list)
    flow: dict = field(default_factory=dict)
    quantities: dict = field(default_factory=dict)
    materials: dict = field(default_factory=dict)
    monitor: dict = field(default_factory=dict)
    oee_reference: str = ""

    def to_dict(self) -> dict:
        return json.loads(json.dumps(dataclasses.asdict(self), default=str))
