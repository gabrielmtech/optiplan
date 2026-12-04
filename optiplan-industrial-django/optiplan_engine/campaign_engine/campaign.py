"""Relógio da campanha de validação: DIAS CORRIDOS desde o início do lote, correndo durante qualquer parada."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

EPS = 1e-9


@dataclass
class CampaignClock:
    days: float
    start: Optional[float] = None       # hora absoluta (h desde o início do período)

    @property
    def deadline(self) -> Optional[float]:
        return None if self.start is None else self.start + self.days * 24.0

    def start_if_needed(self, t: float) -> None:
        if self.start is None:
            self.start = t

    def expired(self, t: float) -> bool:
        """Vencida se t >= início + dias*24h. Vale também no instante exato do fim de um lote."""
        return self.start is not None and t >= self.deadline - EPS

    def reset(self) -> None:
        """Após o setup a contagem é reiniciada; ela só começa na RETOMADA da produção."""
        self.start = None
