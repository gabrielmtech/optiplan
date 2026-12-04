import unittest

from optiplan_engine.setup_engine.sequencer import Job, sequence_equipment
from optiplan_engine.validation_engine.validator import validate_timeline

W = [(0.0, 1000.0)]


def seq(jobs, windows=W, setup=2.0, camp=None, initial="A", assume=True):
    return sequence_equipment("E1", jobs, windows, setup, camp, initial, assume)


def kinds(r):
    return [(e.kind, e.product, round(e.start, 3), round(e.end, 3), e.reason) for e in r.events]


class SetupPorTrocaDeCodigo(unittest.TestCase):
    def test_troca_de_codigo_gera_setup_obrigatorio(self):
        r = seq([Job("A", 1000, 1000, 10), Job("B", 1000, 1000, 10)])
        self.assertEqual(kinds(r), [("production", "A", 0, 100, ""), ("setup", "B", 100, 102, "troca_de_codigo"), ("production", "B", 102, 202, "")])
        self.assertEqual(r.setup_count, {"troca_de_codigo": 1}); self.assertAlmostEqual(r.setup_hours["troca_de_codigo"], 2.0)

    def test_mesmo_codigo_nao_gera_setup(self):
        r = seq([Job("A", 3000, 1000, 10)]); self.assertEqual(r.setup_count, {})

    def test_setup_inicial_conservador_ou_desligado(self):
        self.assertEqual(seq([Job("A", 1000, 1000, 10)], initial=None).setup_count, {"setup_inicial": 1})
        self.assertEqual(seq([Job("A", 1000, 1000, 10)], initial=None, assume=False).setup_count, {})

    def test_setup_com_tempo_fixo_por_equipamento(self):
        r = seq([Job("A", 1000, 1000, 10), Job("B", 1000, 1000, 10), Job("C", 1000, 1000, 10)], setup=5.5)
        self.assertEqual([round(e.end - e.start, 6) for e in r.events if e.kind == "setup"], [5.5, 5.5])

    def test_ordem_deterministica(self):
        a = seq([Job("B", 1000, 1000, 10), Job("A", 1000, 1000, 10)]); b = seq([Job("A", 1000, 1000, 10), Job("B", 1000, 1000, 10)])
        self.assertEqual(kinds(a), kinds(b))


class CampanhaDeValidacao(unittest.TestCase):
    def test_vencimento_no_meio_do_lote_interrompe_e_retoma_o_mesmo_lote(self):
        r = seq([Job("A", 5000, 1000, 10)], camp=10)       # 10 dias = 240 h; 100 h por lote
        setups = [e for e in r.events if e.kind == "setup"]
        self.assertEqual((round(setups[0].start), round(setups[0].end), setups[0].reason, setups[0].lot_resumed), (240, 242, "vencimento_de_campanha", True))
        lote3 = [e for e in r.events if e.kind == "production" and e.lot_id.endswith(".3")]
        self.assertEqual(len(lote3), 2); self.assertAlmostEqual(sum(e.quantity for e in lote3), 1000.0)   # só a quantidade restante: 400 + 600
        self.assertEqual({e.lot_id for e in r.events}, {f"A@E1#0.{k}" for k in range(1, 6)})              # nenhum lote novo por causa do setup
        self.assertAlmostEqual(r.produced, 5000.0)

    def test_contagem_reinicia_na_retomada(self):
        r = seq([Job("A", 5000, 1000, 10)], camp=10)
        starts = [round(e.start) for e in r.events if e.kind == "setup"]
        self.assertEqual(starts, [240, 482])                # 242 (retomada) + 240 h = 482

    def test_vencimento_exatamente_no_fim_do_lote_exige_setup_antes_do_proximo(self):
        r = seq([Job("A", 3600, 1200, 10)], camp=10)        # lotes de 120 h: o 2º termina em 240 h = vencimento
        s = [e for e in r.events if e.kind == "setup"]
        self.assertEqual((len(s), round(s[0].start), s[0].reason, s[0].lot_resumed), (1, 240, "vencimento_de_campanha", False))

    def test_vencimento_no_fim_sem_proximo_lote_nao_gera_setup(self):
        self.assertEqual(seq([Job("A", 2400, 1200, 10)], camp=10).setup_count, {})

    def test_troca_de_codigo_antes_do_vencimento_reinicia_a_campanha(self):
        r = seq([Job("A", 1000, 1000, 10), Job("B", 4000, 4000, 10)], camp=10)
        camp_setups = [e for e in r.events if e.kind == "setup" and "vencimento" in e.reason]
        self.assertEqual(round(camp_setups[0].start), 342)  # B começou em 102 -> 102 + 240 (não em 240)

    def test_relogio_corre_durante_paradas(self):
        r = seq([Job("A", 1000, 1000, 10)], windows=[(0, 50), (400, 1000)], camp=10)
        s = [e for e in r.events if e.kind == "setup"][0]
        self.assertEqual((round(s.start), s.reason, s.lot_resumed), (400, "vencimento_de_campanha", True))   # venceu (240 h) durante a parada
        self.assertAlmostEqual(r.produced, 1000.0)

    def test_troca_de_codigo_e_vencimento_juntos_geram_um_unico_setup(self):
        r = seq([Job("A", 2400, 1200, 10), Job("B", 1000, 1000, 10)], camp=10)
        s = [e for e in r.events if e.kind == "setup"]
        self.assertEqual(len(s), 1); self.assertEqual(s[0].reason, "troca_de_codigo+vencimento_de_campanha")

    def test_sem_campanha_configurada_nao_ha_vencimento(self):
        self.assertEqual(seq([Job("A", 5000, 1000, 10)], camp=None).setup_count, {})


class CalendarioETurnos(unittest.TestCase):
    def test_setup_atravessa_turnos_sem_ser_truncado(self):
        r = seq([Job("A", 1000, 1000, 10), Job("B", 1000, 1000, 10)], windows=[(0, 110), (200, 500)], setup=30.0)
        s = [e for e in r.events if e.kind == "setup"][0]
        self.assertEqual((round(s.start), round(s.end)), (100, 130))                           # passa do fim do turno (110) sem truncar
        prod_b = [e for e in r.events if e.kind == "production" and e.product == "B"][0]
        self.assertEqual(round(prod_b.start), 200)                                              # produção só retoma com o equipamento disponível

    def test_producao_pausa_no_fim_do_turno_e_continua_no_proximo(self):
        r = seq([Job("A", 1000, 1000, 10)], windows=[(0, 40), (100, 200)])
        self.assertEqual([(round(e.start), round(e.end)) for e in r.events], [(0, 40), (100, 160)]); self.assertAlmostEqual(r.produced, 1000.0)

    def test_calendario_esgotado_marca_quantidade_nao_programada(self):
        r = seq([Job("A", 1000, 1000, 10)], windows=[(0, 50)])
        self.assertFalse(r.completed); self.assertAlmostEqual(sum(u["quantidade"] for u in r.unscheduled), 500.0)


class ValidacaoDaLinhaDoTempo(unittest.TestCase):
    def test_linha_do_tempo_valida_passa(self):
        r = seq([Job("A", 2000, 1000, 10), Job("B", 1000, 1000, 10)], camp=10)
        self.assertEqual(validate_timeline([r], {"E1": W}, {"E1": 2.0}, {"E1": 10}), [])

    def test_detecta_troca_de_codigo_sem_setup(self):
        r = seq([Job("A", 1000, 1000, 10), Job("B", 1000, 1000, 10)])
        r.events = [e for e in r.events if e.kind != "setup"]
        self.assertTrue(any(p["tipo"] == "troca_de_codigo_sem_setup" for p in validate_timeline([r], {"E1": W}, {"E1": 2.0}, {})))

    def test_detecta_producao_apos_vencimento_de_campanha(self):
        r = seq([Job("A", 5000, 1000, 10)], camp=10)
        r.events = [e for e in r.events if e.kind != "setup"]
        self.assertTrue(any(p["tipo"] == "producao_apos_vencimento_de_campanha" for p in validate_timeline([r], {"E1": W}, {"E1": 2.0}, {"E1": 10})))

    def test_detecta_producao_fora_do_calendario(self):
        r = seq([Job("A", 1000, 1000, 10)])
        self.assertTrue(any(p["tipo"] == "producao_fora_do_calendario" for p in validate_timeline([r], {"E1": [(500, 600)]}, {"E1": 2.0}, {})))


if __name__ == "__main__":
    unittest.main()
