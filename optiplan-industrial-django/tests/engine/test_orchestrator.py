import datetime as dt
import os
import tempfile
import unittest

from optiplan_engine.contracts import EngineRequest
from optiplan_engine.adapters.monitor import SimulatedMonitor
from optiplan_engine.optimization_history.store import list_runs, load_run, save_run
from optiplan_engine.scenario_engine.orchestrator import run, run_parity_pair
from tests.engine.helpers import DS, V10_PATH


def synthetic(policy="normalized", dup=False):
    d = DS(policy).eq("E1", 0.5, 672, setup=4.0, turno="T")
    d.route("A", 1, [("E1", 10.0, 1, 0, 0)], lot=100.0, price=2.0).route("B", 1, [("E1", 10.0, 1, 0, 0)], lot=100.0, price=3.0)
    d.dem("A", 3000.0, 2.0).dem("B", 3000.0, 2.0)
    if dup:
        d.dem("A", 0.0, 2.0)
    return d.cal(28).build()


def req(ds, **kw):
    return EngineRequest(dataset=ds, **kw)


class Paridade(unittest.TestCase):
    def test_politicas_lado_a_lado_e_divergencia_explicada_sem_forcar_igualdade(self):
        out = run_parity_pair(req(synthetic("as_is", dup=True), objective="units"))
        a, b, c = out["as_is"], out["normalized"], out["comparison"]
        self.assertEqual((a.status, b.status), ("ok", "ok")); self.assertTrue(c["divergencia"])
        self.assertLess(a.totals["volume_planejado_caixas"], b.totals["volume_planejado_caixas"])   # linha duplicada de demanda 0 bloqueava o produto A
        self.assertTrue(any(x["classe"] == "Diferença de dados" for x in c["causas"])); self.assertIn("Nenhuma igualdade foi forçada", c["notificacao"])
        self.assertTrue(all(v["concordam"] for v in c["validacao_cruzada_de_solver"].values()))

    def test_sem_divergencia_quando_nao_ha_problema_de_dados(self):
        out = run_parity_pair(req(synthetic("as_is"), objective="units"))
        self.assertFalse(out["comparison"]["divergencia"])

    def test_resposta_rotula_a_referencia_como_reconstruida(self):
        r = run(req(synthetic("as_is"), mode="parity", objective="units"))
        self.assertIn("RECONSTRUÍDO", r.reference_label); self.assertIn("NÃO é um resultado resolvido pelo Excel", r.reference_label)

    def test_valor_bloqueado_com_mensagem_e_unidades_funciona(self):
        b = run(req(synthetic(), mode="parity", objective="value", data_policy="normalized"))
        self.assertEqual(b.status, "blocked"); self.assertIn("NÃO foi confirmada", b.message)
        self.assertEqual(run(req(synthetic(), mode="parity", objective="units", data_policy="normalized")).status, "ok")
        ok = run(req(synthetic(), mode="parity", objective="value", data_policy="normalized", price_unit="per_box"))
        self.assertEqual(ok.status, "ok")

    def test_snapshot_reproduzivel(self):
        r1, r2 = (run(req(synthetic(), mode="parity", objective="units", data_policy="normalized")) for _ in range(2))
        self.assertEqual(r1.input_fingerprint, r2.input_fingerprint); self.assertEqual(r1.objective_value, r2.objective_value)
        self.assertNotEqual(r1.run_id, r2.run_id)

    def test_explicacao_derivada_dos_dados(self):
        r = run(req(synthetic(), mode="parity", objective="units", data_policy="normalized"))
        self.assertTrue(r.explanation["gargalos"]); self.assertTrue(r.explanation["rotas_escolhidas"])
        self.assertEqual(r.explanation["gargalos"][0]["equipamento"], "E1")


class Operacional(unittest.TestCase):
    def test_trocas_de_codigo_geram_setup_e_linha_do_tempo_valida(self):
        r = run(req(synthetic(), mode="operational", objective="units"))
        self.assertIn(r.status, ("ok", "partial")); self.assertTrue(r.validation["ok"], r.validation)
        tl = r.timeline["E1"]; self.assertGreaterEqual(sum(tl["setups"].values()), 2)           # setup inicial + troca de código (A e B)
        self.assertTrue(any("troca_de_codigo" in k or "setup_inicial" in k for k in tl["setups"]))

    def test_campanha_nao_ativa_sem_validacao_e_sem_mapeamento(self):
        r = run(req(synthetic(), mode="operational", objective="units", campaign_days=15))               # 15 dias, NÃO validado
        self.assertTrue(any("NÃO ativada" in a for a in r.alerts)); self.assertFalse(r.timeline["E1"]["campanha_ativa"])
        r2 = run(req(synthetic(), mode="operational", objective="units", campaign_days=15, campaign_validated=True))   # validado, sem mapeamento
        self.assertTrue(any("NENHUM equipamento" in a for a in r2.alerts)); self.assertFalse(r2.timeline["E1"]["campanha_ativa"])

    def test_campanha_ativa_gera_setup_por_vencimento_e_realimenta_o_milp(self):
        r = run(req(synthetic(), mode="operational", objective="units", campaign_days=3, campaign_validated=True,
                    roles={"E1": {"filler_controls_validation": True}}))
        tl = r.timeline["E1"]; self.assertTrue(tl["campanha_ativa"])
        self.assertIn("vencimento_de_campanha", tl["setups"])
        self.assertTrue(r.validation["ok"], r.validation["violacoes_da_linha_do_tempo"])
        self.assertTrue(tl["completo"] or r.status == "partial")

    def test_laco_entre_camadas_reduz_capacidade_quando_o_plano_nao_cabe(self):
        r = run(req(synthetic(), mode="operational", objective="units", campaign_days=1, campaign_validated=True, roles={"E1": {"filler_controls_validation": True}}, max_iterations=8))
        self.assertGreater(len(r.iterations), 1)                                                 # o sequenciador mostrou que não cabia
        self.assertTrue(r.iterations[1]["escala_de_capacidade"])                                 # capacidade reduzida e MILP resolvido de novo
        self.assertTrue(r.validation["ok"])

    def test_buffer_zero_sem_dados_e_encartuchadeira_nao_mapeada(self):
        r = run(req(synthetic(), mode="operational", objective="units"))
        self.assertEqual((r.flow["buffer"], r.flow["estimado"]), (0.0, False)); self.assertFalse(r.quantities["referencia_final_mapeada"])
        self.assertTrue(any("Encartuchadeira" in a for a in r.alerts))

    def test_planejamento_continua_com_monitorador_indisponivel(self):
        r = run(req(synthetic(), mode="operational", objective="units", monitor=SimulatedMonitor(fail=True)))
        self.assertIn(r.status, ("ok", "partial")); self.assertEqual(r.monitor["estado"], "indisponível"); self.assertIn("continua", r.monitor["mensagem"])

    def test_dado_desatualizado_do_monitorador_e_sinalizado(self):
        old = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=9)
        r = run(req(synthetic(), mode="operational", objective="units", monitor=SimulatedMonitor(fetched_at=old)))
        self.assertEqual(r.monitor["estado"], "desatualizado"); self.assertTrue(r.monitor["simulado"])

    def test_materiais_pendentes_sem_bom(self):
        self.assertEqual(run(req(synthetic(), mode="operational", objective="units")).materials["estado"], "PENDENTE_DADOS")

    def test_modo_operacional_sem_calendario_da_erro_claro(self):
        d = synthetic(); d.calendar = None
        self.assertEqual(run(req(d, mode="operational", objective="units")).status, "error")

    def test_valor_bloqueado_no_operacional(self):
        self.assertEqual(run(req(synthetic(), mode="operational", objective="value")).status, "blocked")


class Historico(unittest.TestCase):
    def test_execucoes_sao_imutaveis_e_nao_sobrescrevem(self):
        r = run(req(synthetic(), mode="parity", objective="units", data_policy="normalized")).to_dict()
        with tempfile.TemporaryDirectory() as d:
            p = save_run(r, d)
            with self.assertRaises(FileExistsError):
                save_run(r, d)
            r2 = run(req(synthetic(), mode="parity", objective="units", data_policy="normalized")).to_dict()
            save_run(r2, d)
            self.assertEqual(len(list_runs(d)), 2); self.assertEqual(load_run(p)["run_id"], r["run_id"])
        for k in ("run_id", "created_at", "engine_version", "solver", "input_fingerprint", "objective", "oee_reference", "issues", "validation", "request"):
            self.assertIn(k, r)


@unittest.skipUnless(V10_PATH and os.path.exists(V10_PATH), "defina OPTIPLAN_V10_XLSM para o teste de integração com o arquivo real")
class V10Real(unittest.TestCase):
    def test_paridade_v10_real(self):
        out = run_parity_pair(EngineRequest(xlsm_path=V10_PATH, objective="legacy"))
        a, b, c = out["as_is"], out["normalized"], out["comparison"]
        self.assertEqual((a.status, b.status), ("ok", "ok")); self.assertTrue(c["divergencia"])
        self.assertAlmostEqual(a.objective_value, 121189.8777, places=3); self.assertAlmostEqual(b.objective_value, 128015.4777, places=3)
        self.assertTrue(all(v["concordam"] for v in c["validacao_cruzada_de_solver"].values()))
        self.assertEqual([x["produto"] for x in c["produtos_com_volume_diferente"]], ["9069"])

    def test_operacional_v10_real(self):
        r = run(EngineRequest(mode="operational", xlsm_path=V10_PATH, objective="units"))
        self.assertEqual(r.status, "ok"); self.assertTrue(r.validation["ok"]); self.assertGreater(r.totals["cobertura"], 0.5)
        self.assertEqual(run(EngineRequest(mode="operational", xlsm_path=V10_PATH, objective="value")).status, "blocked")


if __name__ == "__main__":
    unittest.main()
