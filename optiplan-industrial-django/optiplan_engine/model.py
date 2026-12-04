"""Modelo de dados interno do motor (independente de fornecedor e de Django)."""
from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Issue:
    code: str
    severity: str  # info | warning | error
    message: str
    details: dict = field(default_factory=dict)


@dataclass
class EquipmentSpec:
    name: str
    stage: str = ""
    oee: float = 0.0
    horas_disp: float = 0.0
    horas_debito: float = 0.0
    tempo_efetivo: float = 0.0
    turno: str = ""
    setup_h: Optional[float] = None
    troca_h: Optional[float] = None
    campanha_lotes: Optional[float] = None
    carga_acumulada: float = 0.0


@dataclass
class StageRow:
    """Uma linha de Rotas_Abertas: etapa de uma rota (produto × índice de rota) em um equipamento."""
    product: str
    route: int
    stage: str
    equipment: str
    speed: float
    lot: float
    campaign: float
    setup_h: float
    troca_h: float
    official: bool = True


@dataclass
class VariableSpec:
    """Uma linha de Volume_Consolidado: variável de decisão x[p,r] (nº inteiro de lotes)."""
    idx: int
    product: str
    route: int
    lot: Optional[float]
    price: float = 0.0
    pendencia: float = 0.0
    aj: float = 0.0
    indice: float = 0.0
    personalizar: str = ""


@dataclass
class DemandRow:
    product: str
    demand_boxes: float
    boxes_per_unit: Optional[float]  # coluna "Caixas" do V10 (unidades por caixa)
    row: int = 0


@dataclass
class ShiftDef:
    name: str
    hours: float
    skip_holidays: bool
    skip_sunday: bool
    skip_saturday: bool


@dataclass
class CalendarSpec:
    start: dt.date
    end: dt.date
    shifts: dict
    exceptions: list  # [(turno, dia_da_semana_ISO 1=segunda, horas)]
    holidays: list


@dataclass
class DataSet:
    source: str
    equipment: dict
    stages: list
    variables: list
    demand: list
    calendar: Optional[CalendarSpec] = None
    issues: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return json.loads(json.dumps(dataclasses.asdict(self), default=str))

    def fingerprint(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def norm_code(value) -> str:
    """Códigos de produto SEMPRE como texto: 12.0 -> '12'; 'Lanç.27.01' preservado; '0012' preservado."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    return str(value).strip()
