"""Sequenciador determinístico (camada 2): linha do tempo por equipamento.

Regras (confirmadas no prompt de implementação):
- Toda troca de código exige setup (tempo fixo por equipamento) -> evento de setup, sempre contabilizado.
- Vencimento da campanha (dias corridos, desde o início do lote; relógio corre nas paradas) exige setup, mesmo se
  o vencimento coincidir com o fim de um lote. Só se o equipamento tiver campanha ATIVA (mapeada e validada).
- Se vencer no meio do lote: para, faz o setup e RETOMA O MESMO LOTE com a quantidade restante (mesmo lot_id).
- Depois do setup a campanha reinicia na retomada. Troca de código antes do vencimento também reinicia.
- O setup consome tempo de RELÓGIO contínuo e pode atravessar turnos; a produção só retoma quando o setup terminou
  E o equipamento está disponível. O OEE já está embutido na taxa de produção (velocidade x OEE), nunca no setup.
Limites: ordem dos lotes = heurística determinística (por código do produto), NÃO ótima; sem precedência entre etapas
(depende do mapeamento de conexões).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..campaign_engine.campaign import CampaignClock

EPS = 1e-9
QEPS = 1e-6


@dataclass
class Job:
    product: str
    quantity: float
    lot_size: float
    rate: float           # quantidade por hora PRODUTIVA de relógio (velocidade x OEE)
    route: int = 0


@dataclass
class Event:
    kind: str             # production | setup
    equipment: str
    start: float
    end: float
    product: str
    lot_id: str
    quantity: float = 0.0
    reason: str = ""
    lot_resumed: bool = False


@dataclass
class SequenceResult:
    equipment: str
    events: list
    end_time: float
    produced: float
    unscheduled: list
    campaign_active: bool
    setup_hours: dict = field(default_factory=dict)
    setup_count: dict = field(default_factory=dict)
    production_hours: float = 0.0
    notes: list = field(default_factory=list)

    @property
    def completed(self) -> bool:
        return not self.unscheduled


def _next_available(t: float, windows: list):
    for s, e in windows:
        if e > t + EPS:
            return max(s, t), e
    return None


def sequence_equipment(equipment: str, jobs: list, windows: list, setup_h: float, campaign_days: Optional[float] = None,
                       initial_code: Optional[str] = None, assume_initial_setup: bool = True) -> SequenceResult:
    jobs = sorted([j for j in jobs if j.quantity > QEPS], key=lambda j: (j.product, j.route))
    events, unscheduled, notes = [], [], []
    clock = CampaignClock(campaign_days) if campaign_days else None
    current = initial_code
    if current is None and not assume_initial_setup and jobs:
        current = jobs[0].product
    if current is None:
        notes.append("Código inicial do equipamento desconhecido: setup inicial contabilizado (conservador).")
    t = 0.0
    produced = 0.0
    out_of_calendar = False
    for job in jobs:
        n_full = int(job.quantity // job.lot_size) if job.lot_size > 0 else 0
        lots = [job.lot_size] * n_full
        rest = job.quantity - n_full * job.lot_size
        if rest > QEPS or not lots:
            lots.append(rest if rest > QEPS else job.quantity)
        for k, lot_qty in enumerate(lots, 1):
            lot_id = f"{job.product}@{equipment}#{job.route}.{k}"
            remaining = lot_qty
            while remaining > QEPS:
                if out_of_calendar:
                    unscheduled.append({"produto": job.product, "lote": lot_id, "quantidade": remaining})
                    break
                slot = _next_available(t, windows)
                if slot is None:
                    out_of_calendar = True
                    continue
                start, wend = slot
                reasons = []
                if current != job.product:
                    reasons.append("setup_inicial" if current is None else "troca_de_codigo")
                if clock and clock.expired(start):
                    reasons.append("vencimento_de_campanha")
                if reasons:
                    end = start + setup_h
                    events.append(Event("setup", equipment, start, end, job.product, lot_id, 0.0, "+".join(reasons), lot_resumed=remaining < lot_qty - QEPS))
                    t, current = end, job.product
                    if clock:
                        clock.reset()
                    continue
                if clock:
                    clock.start_if_needed(start)
                need = remaining / job.rate
                span = min(need, wend - start)
                if clock:
                    span = min(span, clock.deadline - start)
                qty = remaining if abs(span - need) <= EPS else span * job.rate
                events.append(Event("production", equipment, start, start + span, job.product, lot_id, qty))
                t, remaining, produced = start + span, remaining - qty, produced + qty
    sh, sc, ph = {}, {}, 0.0
    for ev in events:
        if ev.kind == "setup":
            for r in ev.reason.split("+"):
                sh[r] = sh.get(r, 0.0) + (ev.end - ev.start)
                sc[r] = sc.get(r, 0) + 1
        else:
            ph += ev.end - ev.start
    return SequenceResult(equipment, events, t, produced, unscheduled, clock is not None, sh, sc, ph, notes)
