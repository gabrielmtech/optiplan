"""Configurações de regras industriais. Nada aqui é assumido: o que não foi validado fica DESLIGADO."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

PRICE_UNITS_CONFIRMED = ("per_box", "per_unit")
FINANCIAL_BLOCK_MESSAGE = (
    "Estratégia de VALOR bloqueada: a unidade do preço (por caixa ou por unidade) NÃO foi confirmada. "
    "Informe price_unit='per_box' ou 'per_unit' no pedido depois de validar com a equipe. "
    "A estratégia de UNIDADES não depende disso e continua disponível.")


class FinancialBlocked(Exception):
    pass


@dataclass
class CampaignConfig:
    """Campanha de validação em DIAS CORRIDOS. `days=None` ou `validated=False` => campanha desligada."""
    days: Optional[float] = None
    validated: bool = False

    @property
    def configured(self) -> bool:
        return self.validated and self.days is not None and self.days > 0


@dataclass
class EquipmentRole:
    filler_controls_validation: bool = False   # envasadora que controla a validação (setup por vencimento)
    final_reference: bool = False              # encartuchadeira cuja quantidade é a final
    downstream: list = field(default_factory=list)  # equipamentos conectados a jusante


@dataclass
class RoleMap:
    """Mapeamento equipamento -> papel. Vazio por padrão: NENHUM papel é assumido."""
    roles: dict = field(default_factory=dict)

    def role(self, equipment: str) -> Optional[EquipmentRole]:
        return self.roles.get(equipment)

    def campaign_equipment(self, campaign: CampaignConfig) -> set:
        if not campaign.configured:
            return set()
        return {n for n, r in self.roles.items() if r.filler_controls_validation}

    def final_reference_equipment(self) -> set:
        return {n for n, r in self.roles.items() if r.final_reference}

    @staticmethod
    def from_dict(data: dict) -> "RoleMap":
        return RoleMap({name: EquipmentRole(**{k: v for k, v in spec.items() if k in EquipmentRole.__dataclass_fields__}) for name, spec in (data or {}).items()})
