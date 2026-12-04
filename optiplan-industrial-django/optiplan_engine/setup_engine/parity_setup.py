"""Setup/troca do modo PARIDADE (aproximação agregada do V10). NÃO é a regra operacional completa.

fractional_*: regra da aba Simulação (linear, sem arredondamento).
roundup_*:    leitura da regra da aba Rotas (ROUNDUP/condicional), usada só para VERIFICAR a solução.
"""
from __future__ import annotations

import math


def fractional_hours_per_x(lot_x: float, speed: float, lot_route: float, campaign: float, setup_h: float, troca_h: float) -> float:
    """Horas por 1 unidade de x (1 lote da variável): produção + setup/troca fracionários."""
    lots_route = lot_x / lot_route
    camp = max(campaign, 1.0)
    n_setup = lots_route / camp
    n_troca = lots_route - n_setup
    return lot_x / speed + n_setup * setup_h + n_troca * troca_h


def roundup_hours(volume: float, speed: float, lot_route: float, campaign: float, setup_h: float, troca_h: float) -> float:
    if volume <= 1e-9:
        return 0.0
    lots = math.ceil(volume / lot_route - 1e-9)
    camp = max(campaign, 1.0)
    setups = setup_h if lots < camp else math.ceil(lots / camp) * setup_h
    trocas = troca_h if lots < 1 else lots * troca_h
    return volume / speed + setups + trocas
