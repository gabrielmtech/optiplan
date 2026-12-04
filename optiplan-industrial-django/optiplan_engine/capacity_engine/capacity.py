"""Capacidade efetiva e calendário.

Paridade V10: Tempo Efetivo = (Horas Disp - Horas de Débito) x OEE  (OEE sobre o TEMPO, uma única vez).
Operacional: o calendário vira janelas de disponibilidade em horas absolutas desde o início do período.
O calendário do V10 só traz HORAS por turno (não horários de início): as janelas são posicionadas no início do
dia (turnos de 24h: contínuos; exceção de segunda-feira alinhada à direita, de sábado à esquerda). Premissa
declarada. A reprodução das 'Horas Disponiveis' do V10 é testada (6 turnos).
"""
from __future__ import annotations

import datetime as dt

from ..model import CalendarSpec

EPS = 1e-9


def effective_time(horas_disp: float, horas_debito: float, oee: float) -> float:
    """Regra do V10. Nunca negativa."""
    return max(0.0, (horas_disp - horas_debito)) * max(0.0, oee)


def _merge(windows):
    out = []
    for s, e in sorted(windows):
        if e - s <= EPS:
            continue
        if out and s <= out[-1][1] + EPS:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def shift_windows(cal: CalendarSpec, shift_name: str) -> list:
    shift = cal.shifts.get(shift_name)
    if shift is None:
        return []
    exceptions = {(t, wk): h for t, wk, h in cal.exceptions}
    holidays = set(cal.holidays)
    windows, day, index = [], cal.start, 0
    while day <= cal.end:
        base = index * 24.0
        index += 1
        skip = (shift.skip_holidays and day in holidays) or (shift.skip_sunday and day.weekday() == 6) or (shift.skip_saturday and day.weekday() == 5)
        iso = day.isoweekday()
        if not skip:
            hours = exceptions.get((shift_name, iso), shift.hours)
            hours = max(0.0, min(24.0, hours))
            if shift.hours >= 24 - EPS and (shift_name, iso) in exceptions and iso == 1:
                windows.append((base + 24 - hours, base + 24))      # segunda: começa tarde, termina à meia-noite
            else:
                windows.append((base, base + hours))
        day += dt.timedelta(days=1)
    return _merge(windows)


def total_hours(windows) -> float:
    return sum(e - s for s, e in windows)


def equipment_windows(cal: CalendarSpec, shift_name: str, horas_debito: float = 0.0) -> list:
    """Janelas do equipamento. As paradas planejadas do V10 são HORAS agregadas (sem data): removidas do FIM do período (premissa declarada)."""
    windows = shift_windows(cal, shift_name)
    remaining = max(0.0, horas_debito)
    out = []
    for s, e in reversed(windows):
        cut = min(remaining, e - s)
        remaining -= cut
        if e - s - cut > EPS:
            out.append((s, e - cut))
    return sorted(out)


def horizon_hours(cal: CalendarSpec) -> float:
    return ((cal.end - cal.start).days + 1) * 24.0
