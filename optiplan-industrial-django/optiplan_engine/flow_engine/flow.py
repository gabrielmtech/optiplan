"""Fluxo entre equipamentos e reconciliação de quantidades.

Buffer(t) = Buffer inicial + Produção acumulada - Consumo acumulado. Só é estimado com dados suficientes; caso
contrário vale ZERO, com o motivo registrado (nunca inventamos quantidade intermediária). Buffer estimado não é
quantidade concluída.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BufferEstimate:
    value: float
    estimated: bool
    reason: str
    warnings: list = field(default_factory=list)


def _at(series: list, t: float) -> float:
    """Valor acumulado em t (último ponto <= t). Série = [(t, acumulado)] ordenada."""
    val = 0.0
    for ts, q in series:
        if ts <= t:
            val = q
        else:
            break
    return val


def estimate_buffer(initial: Optional[float], produced: Optional[list], consumed: Optional[list], at_time: float, min_points: int = 2) -> BufferEstimate:
    if produced is None or consumed is None:
        return BufferEstimate(0.0, False, "sem série de produção e/ou consumo: buffer considerado zero")
    if len(produced) < min_points or len(consumed) < min_points:
        return BufferEstimate(0.0, False, f"dados insuficientes (< {min_points} pontos por série): buffer considerado zero")
    value = (initial or 0.0) + _at(sorted(produced), at_time) - _at(sorted(consumed), at_time)
    if value < 0:
        return BufferEstimate(0.0, False, "série inconsistente (consumo > produção + inicial): buffer considerado zero", [f"saldo calculado {value:.2f}"])
    return BufferEstimate(value, True, "estimado por produção e consumo acumulados")


@dataclass
class StageQuantity:
    stage: str
    equipment: str
    quantity: float
    source: str = "informado"


@dataclass
class Reconciliation:
    final_quantity: Optional[float]
    final_equipment: Optional[str]
    loss: Optional[float]
    loss_label: str
    trace: list
    warnings: list = field(default_factory=list)


def reconcile_quantities(records: list, final_equipment: Optional[str], filler_equipment: Optional[str] = None) -> Reconciliation:
    """Quantidade final = a registrada pela encartuchadeira. Diferença para o envase = PERDA (sem % assumido)."""
    trace = [{"etapa": r.stage, "equipamento": r.equipment, "quantidade": r.quantity, "fonte": r.source} for r in records]
    if not final_equipment:
        return Reconciliation(None, None, None, "", trace, ["Encartuchadeira de referência NÃO mapeada: quantidade final indefinida."])
    final = [r for r in records if r.equipment == final_equipment]
    if not final:
        return Reconciliation(None, final_equipment, None, "", trace, [f"Sem registro da encartuchadeira '{final_equipment}'."])
    fq = final[-1].quantity
    warnings, loss, label = [], None, ""
    filler = [r for r in records if r.equipment == filler_equipment] if filler_equipment else []
    if filler:
        diff = filler[-1].quantity - fq
        if diff < 0:
            warnings.append("Quantidade encartuchada maior que a envasada: inconsistência, perda não calculada.")
        else:
            loss, label = diff, "perda (envasado - encartuchado)"
    elif filler_equipment:
        warnings.append(f"Sem registro do envase '{filler_equipment}': perda não calculada.")
    return Reconciliation(fq, final_equipment, loss, label, trace, warnings)
