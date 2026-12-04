import datetime as dt
import unittest

from optiplan_engine.adapters.monitor import MonitorEvent, SimulatedMonitor, clean_events, safe_fetch
from optiplan_engine.flow_engine.flow import StageQuantity, estimate_buffer, reconcile_quantities
from optiplan_engine.industrial_rules.rules import CampaignConfig, RoleMap
from optiplan_engine.material_engine.materials import Purchase, evaluate_materials


class CampanhaEPapeis(unittest.TestCase):
    ROLES = RoleMap.from_dict({"ENVASADORA 1": {"filler_controls_validation": True}, "ENCART 1": {"final_reference": True}})

    def test_sem_validacao_a_campanha_fica_desligada_mesmo_com_15_dias(self):
        self.assertFalse(CampaignConfig(15, False).configured)
        self.assertEqual(self.ROLES.campaign_equipment(CampaignConfig(15, False)), set())

    def test_sem_duracao_a_campanha_fica_desligada(self):
        self.assertFalse(CampaignConfig(None, True).configured)

    def test_so_equipamento_mapeado_como_envasadora_recebe_campanha(self):
        self.assertEqual(self.ROLES.campaign_equipment(CampaignConfig(15, True)), {"ENVASADORA 1"})
        self.assertEqual(RoleMap().campaign_equipment(CampaignConfig(15, True)), set())      # sem mapeamento: nada é assumido

    def test_encartuchadeira_so_com_mapeamento(self):
        self.assertEqual(self.ROLES.final_reference_equipment(), {"ENCART 1"}); self.assertEqual(RoleMap().final_reference_equipment(), set())


class BufferEPerdas(unittest.TestCase):
    def test_sem_dados_buffer_zero(self):
        for args in ((None, None, None), (0.0, [(0, 0), (1, 10)], None), (0.0, [(0, 0)], [(0, 0)])):
            b = estimate_buffer(*args, at_time=5.0)
            self.assertEqual((b.value, b.estimated), (0.0, False)); self.assertTrue(b.reason)

    def test_com_dados_suficientes_estima_pela_equacao(self):
        b = estimate_buffer(10.0, [(0, 0), (4, 100)], [(0, 0), (4, 40)], at_time=5.0)
        self.assertTrue(b.estimated); self.assertAlmostEqual(b.value, 10 + 100 - 40)

    def test_serie_inconsistente_nao_inventa_buffer_negativo(self):
        b = estimate_buffer(0.0, [(0, 0), (4, 10)], [(0, 0), (4, 50)], at_time=5.0)
        self.assertEqual((b.value, b.estimated), (0.0, False)); self.assertTrue(b.warnings)

    def test_encartuchadeira_define_a_quantidade_final_e_a_diferenca_e_perda(self):
        recs = [StageQuantity("Envase", "ENV 1", 1000.0), StageQuantity("Acond. Secundário", "ENCART 1", 950.0)]
        r = reconcile_quantities(recs, "ENCART 1", "ENV 1")
        self.assertEqual((r.final_quantity, r.loss), (950.0, 50.0)); self.assertIn("perda", r.loss_label)
        self.assertEqual(len(r.trace), 2)                                                      # quantidades intermediárias preservadas

    def test_sem_mapeamento_a_quantidade_final_fica_indefinida(self):
        r = reconcile_quantities([StageQuantity("Envase", "ENV 1", 1000.0)], None)
        self.assertIsNone(r.final_quantity); self.assertTrue(r.warnings)

    def test_encartuchado_maior_que_envasado_e_inconsistencia(self):
        r = reconcile_quantities([StageQuantity("E", "ENV 1", 900.0), StageQuantity("A", "ENCART 1", 950.0)], "ENCART 1", "ENV 1")
        self.assertEqual(r.final_quantity, 950.0); self.assertIsNone(r.loss); self.assertTrue(r.warnings)


class Materiais(unittest.TestCase):
    TODAY, NEED = dt.date(2027, 2, 1), dt.date(2027, 2, 20)

    def test_sem_bom_fica_pendente_de_dados_e_nao_inventa_consumo(self):
        s = evaluate_materials(None, {"M": 100.0}, [], self.NEED, self.TODAY)
        self.assertEqual(s.state, "PENDENTE_DADOS"); self.assertEqual(s.max_producible, {})

    def test_ordem_estoque_compra_confirmada_compra_prevista_como_risco(self):
        bom = {"P": {"M": 2.0}}
        compras = [Purchase("M", 50, dt.date(2027, 2, 10), True), Purchase("M", 80, dt.date(2027, 2, 15), False)]
        s = evaluate_materials(bom, {"M": 100.0}, compras, self.NEED, self.TODAY)
        self.assertEqual(s.state, "ATIVA"); self.assertAlmostEqual(s.max_producible["P"], (100 + 50 + 80) / 2)
        self.assertAlmostEqual(s.risks[0]["quantidade_em_risco"], 80 / 2)                      # só a compra PREVISTA é risco

    def test_compra_futura_nao_e_material_disponivel_hoje(self):
        bom = {"P": {"M": 1.0}}
        tarde = [Purchase("M", 500, dt.date(2027, 3, 15), True)]                               # chega depois da data de necessidade
        s = evaluate_materials(bom, {"M": 10.0}, tarde, self.NEED, self.TODAY)
        self.assertAlmostEqual(s.max_producible["P"], 10.0)

    def test_material_limitante_define_o_maximo(self):
        s = evaluate_materials({"P": {"M1": 1.0, "M2": 4.0}}, {"M1": 1000.0, "M2": 40.0}, [], self.NEED, self.TODAY)
        self.assertAlmostEqual(s.max_producible["P"], 10.0)


class Monitorador(unittest.TestCase):
    NOW = dt.datetime(2027, 2, 1, 12, tzinfo=dt.timezone.utc)

    def test_indisponibilidade_nao_propaga_erro(self):
        snap = safe_fetch(SimulatedMonitor(fail=True), self.NOW)
        self.assertEqual(snap.status, "unavailable"); self.assertTrue(snap.simulated)
        self.assertEqual(snap.freshness(self.NOW, dt.timedelta(hours=1)), "indisponível")

    def test_excecao_do_adaptador_e_contida(self):
        class Quebrado:
            name = "x"
            def fetch(self, now): raise RuntimeError("falha")
        self.assertEqual(safe_fetch(Quebrado(), self.NOW).status, "unavailable")

    def test_dado_antigo_e_sinalizado_como_desatualizado(self):
        snap = SimulatedMonitor(fetched_at=self.NOW - dt.timedelta(hours=5)).fetch(self.NOW)
        self.assertEqual(snap.freshness(self.NOW, dt.timedelta(hours=1)), "desatualizado")
        self.assertEqual(SimulatedMonitor(fetched_at=self.NOW).fetch(self.NOW).freshness(self.NOW, dt.timedelta(hours=1)), "atual")

    def test_duplicados_e_fora_de_ordem(self):
        t = lambda m: self.NOW + dt.timedelta(minutes=m)
        ev = [MonitorEvent("a", "E1", "setup", t(5), t(6)), MonitorEvent("b", "E1", "stop", t(1), t(7)), MonitorEvent("a", "E1", "setup", t(5), t(8))]
        clean, dup, ooo = clean_events(ev)
        self.assertEqual((len(clean), dup, ooo), (2, 1, 1)); self.assertEqual([e.event_id for e in clean], ["b", "a"])


if __name__ == "__main__":
    unittest.main()
