"""Construtor de dados SINTÉTICOS para testes (não são dados industriais reais)."""
import datetime as dt
import os

from optiplan_engine.capacity_engine.capacity import effective_time
from optiplan_engine.model import (CalendarSpec, DataSet, DemandRow, EquipmentSpec, ShiftDef, StageRow, VariableSpec)

V10_PATH = os.environ.get("OPTIPLAN_V10_XLSM", "")


class DS:
    def __init__(self, policy="normalized"):
        self.equipment, self.stages, self.variables, self.demand = {}, [], [], []
        self.policy, self.calendar = policy, None

    def eq(self, name, oee=0.5, horas_disp=100.0, debito=0.0, turno="T", setup=0.0, troca=0.0, tempo=None, carga=0.0):
        t = effective_time(horas_disp, debito, oee) if tempo is None else tempo
        self.equipment[name] = EquipmentSpec(name, "Etapa", oee, horas_disp, debito, t, turno, setup, troca, 1.0, carga)
        return self

    def route(self, product, route, steps, lot=10.0, price=1.0, pend=1.0, aj=1.0, var_lot="same", indice=0.0):
        """steps: [(equipamento, velocidade, campanha, setup_h, troca_h)] ; lot = lote da rota."""
        for i, (e, speed, camp, setup, troca) in enumerate(steps):
            self.stages.append(StageRow(product, route, f"E{i}", e, speed, lot, camp, setup, troca))
        self.variables.append(VariableSpec(len(self.variables), product, route, lot if var_lot == "same" else var_lot, price, pend, aj, indice))
        return self

    def dem(self, product, boxes, caixas=2.0):
        self.demand.append(DemandRow(product, boxes, caixas, len(self.demand)))
        return self

    def cal(self, days=28, shifts=None):
        shifts = shifts or {"T": ShiftDef("T", 24.0, False, False, False)}
        self.calendar = CalendarSpec(dt.date(2027, 2, 1), dt.date(2027, 2, 1) + dt.timedelta(days=days - 1), shifts, [], [])
        return self

    def build(self):
        return DataSet("sintetico", self.equipment, self.stages, self.variables, self.demand, self.calendar, [], {"politica": self.policy})


def solve(model, solver="highs_direct", gap=0.0):
    from optiplan_engine.optimization_solvers.highs_solver import get_solver
    return get_solver(solver).solve(model, 30.0, gap)
