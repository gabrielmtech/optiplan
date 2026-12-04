"""Contrato de adaptadores de monitoradores industriais (Cogtive, Traksys...). Independente de fornecedor.

NÃO existe aqui integração real: sem documentação/credenciais nada é inventado. Há apenas o contrato e um adaptador
SIMULADO para testes. A indisponibilidade do monitorador nunca bloqueia o planejamento; dado velho nunca é
apresentado como tempo real.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Optional, Protocol


@dataclass
class MonitorEvent:
    event_id: str
    equipment: str
    kind: str                  # setup | stop | production | oee ...
    event_time: dt.datetime
    received_at: dt.datetime
    value: Optional[float] = None
    source: str = ""


@dataclass
class MonitorSnapshot:
    source: str
    fetched_at: Optional[dt.datetime]
    events: list = field(default_factory=list)
    status: str = "ok"         # ok | unavailable | stale
    errors: list = field(default_factory=list)
    duplicates_dropped: int = 0
    out_of_order: int = 0
    simulated: bool = False

    def freshness(self, now: dt.datetime, max_age: dt.timedelta) -> str:
        if self.status == "unavailable" or self.fetched_at is None:
            return "indisponível"
        return "desatualizado" if now - self.fetched_at > max_age else "atual"


class MonitorAdapter(Protocol):
    name: str
    def fetch(self, now: dt.datetime) -> MonitorSnapshot: ...


def clean_events(events: list):
    """Remove duplicados (mesmo event_id) e ordena por horário do evento; conta os fora de ordem."""
    seen, unique, dup = set(), [], 0
    for e in events:
        if e.event_id in seen:
            dup += 1
            continue
        seen.add(e.event_id)
        unique.append(e)
    ooo = sum(1 for a, b in zip(unique, unique[1:]) if b.event_time < a.event_time)
    return sorted(unique, key=lambda e: e.event_time), dup, ooo


class SimulatedMonitor:
    """Adaptador SIMULADO (apenas testes/demonstração). Marcado como simulated=True em todo snapshot."""
    name = "simulado"

    def __init__(self, events=None, fetched_at=None, fail=False):
        self.events, self.fetched_at, self.fail = events or [], fetched_at, fail

    def fetch(self, now):
        if self.fail:
            return MonitorSnapshot(self.name, None, [], "unavailable", ["falha simulada de comunicação"], simulated=True)
        clean, dup, ooo = clean_events(self.events)
        return MonitorSnapshot(self.name, self.fetched_at or now, clean, "ok", [], dup, ooo, simulated=True)


def safe_fetch(adapter, now: dt.datetime) -> MonitorSnapshot:
    """Nunca propaga erro do monitorador: planejamento continua sem ele."""
    try:
        return adapter.fetch(now)
    except Exception as exc:  # noqa: BLE001 - fronteira externa
        return MonitorSnapshot(getattr(adapter, "name", "desconhecido"), None, [], "unavailable", [f"{type(exc).__name__}: {exc}"])
