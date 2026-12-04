import datetime as dt
import unittest

from optiplan_engine.capacity_engine.capacity import effective_time, equipment_windows, shift_windows, total_hours
from optiplan_engine.model import CalendarSpec, ShiftDef

# Dados do calendário do V10 (turnos, exceções e feriados de 2027) — valores lidos do arquivo.
SHIFTS = {"12/36 FULL": ShiftDef("12/36 FULL", 24, False, False, False), "ADM": ShiftDef("ADM", 10, True, True, True), "Sem Turno": ShiftDef("Sem Turno", 0, False, False, False),
          "Turno 1": ShiftDef("Turno 1", 8, True, True, True), "Turno 2": ShiftDef("Turno 2", 16, True, True, True), "Turno 3": ShiftDef("Turno 3", 24, True, True, False)}
EXC = [("Turno 1", 6, 0.0), ("Turno 2", 6, 0.0), ("Turno 3", 6, 6.5), ("Turno 3", 1, 18.0)]
HOL = [dt.date(2027, 1, 1), dt.date(2027, 2, 9), dt.date(2027, 3, 26)]
CAL = CalendarSpec(dt.date(2027, 2, 1), dt.date(2027, 2, 28), SHIFTS, EXC, HOL)


class CapacityTests(unittest.TestCase):
    def test_oee_sobre_o_tempo_uma_unica_vez(self):
        self.assertAlmostEqual(effective_time(304, 5, 0.408), (304 - 5) * 0.408)
        self.assertEqual(effective_time(10, 20, 0.5), 0.0)       # débito maior que o disponível: nunca negativo

    def test_calendario_reproduz_horas_disponiveis_do_v10(self):
        esperado = {"12/36 FULL": 672, "ADM": 190, "Sem Turno": 0, "Turno 1": 152, "Turno 2": 304, "Turno 3": 458}
        for turno, h in esperado.items():
            with self.subTest(turno=turno):
                self.assertAlmostEqual(total_hours(shift_windows(CAL, turno)), h)

    def test_turno_3_continuo_com_excecoes_de_segunda_e_sabado(self):
        w = shift_windows(CAL, "Turno 3")
        self.assertAlmostEqual(w[0][0], 6.0)                                   # segunda 01/02: 18h, começa às 06:00
        self.assertTrue(any(abs(s - (7 * 24 + 6)) < 1e-9 for s, _ in w))      # segunda 08/02 (após domingo parado) também às 06:00
        self.assertTrue(any(abs(e - (5 * 24 + 6.5)) < 1e-9 for _, e in w))    # sábado 06/02 termina às 06:30 (6,5h)
        self.assertLess(len(w), 6)                                              # terça a sexta são contínuas e fundidas

    def test_paradas_planejadas_removidas_do_fim(self):
        w = equipment_windows(CAL, "Turno 1", horas_debito=20.0)
        self.assertAlmostEqual(total_hours(w), 152 - 20.0)

    def test_turno_inexistente_sem_janelas(self):
        self.assertEqual(shift_windows(CAL, "NaoExiste"), [])


if __name__ == "__main__":
    unittest.main()
