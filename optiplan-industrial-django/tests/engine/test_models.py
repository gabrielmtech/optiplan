import unittest

from optiplan_engine.industrial_rules.rules import FinancialBlocked
from optiplan_engine.optimization_models.builders import EngineInputError, build_operational_model, build_parity_model
from optiplan_engine.optimization_models.ir import ConstraintDef, MipModel, VarDef
from optiplan_engine.optimization_solvers.highs_solver import get_solver
from optiplan_engine.validation_engine.validator import check_constraints
from tests.engine.helpers import DS, solve


def one_route(oee=0.5, speed=10.0, lot=10.0, demand=10000.0, setup=0.0, camp=1.0, carga=0.0, horas=100.0):
    return (DS().eq("E1", oee, horas, carga=carga).route("A", 1, [("E1", speed, camp, setup, 0.0)], lot=lot).dem("A", demand).build())


def x_of(ds, objective="units", **kw):
    m = build_parity_model(ds, objective, **kw)
    r = solve(m)
    return m, r, [round(v) for v in r.values[:len(ds.variables)]]


class ParityModelTests(unittest.TestCase):
    def test_produto_com_uma_unica_rota(self):
        m, r, x = x_of(one_route())
        self.assertEqual(r.status, "optimal"); self.assertEqual(x, [50])            # 100h x 0,5 = 50h; 1h por lote

    def test_oee_aplicado_uma_unica_vez(self):
        m = build_parity_model(one_route(oee=0.5), "units")
        cap = next(c for c in m.constraints if c.tag == "capacity")
        self.assertAlmostEqual(cap.ub, 50.0)                                       # (H - débito) x OEE
        self.assertAlmostEqual(cap.coeffs[0], 1.0)                                 # horas por lote = L/velocidade (SEM OEE)

    def test_alteracao_de_oee(self):
        self.assertEqual(x_of(one_route(oee=0.8))[2], [80])

    def test_alteracao_de_velocidade(self):
        self.assertEqual(x_of(one_route(speed=20.0))[2], [100])                    # 0,5h por lote -> 100 lotes em 50h

    def test_tamanho_de_lote_e_integralidade(self):
        m, r, x = x_of(one_route(lot=30.0))                                        # 3h por lote -> 16,67 -> 16 inteiro
        self.assertEqual(x, [16]); self.assertEqual((30.0 * x[0]) % 30.0, 0.0)

    def test_demanda_limita_a_producao(self):
        m, r, x = x_of(one_route(demand=100.0)); self.assertEqual(x, [10])

    def test_demanda_superior_a_capacidade(self):
        ds = one_route(demand=1e6); m, r, x = x_of(ds)
        self.assertLess(30.0 * 0 + 10.0 * x[0], 1e6); self.assertEqual(x, [50])

    def test_carga_acumulada_reduz_capacidade(self):
        self.assertEqual(x_of(one_route(carga=10.0))[2], [40])

    def test_setup_e_troca_fracionarios_do_v10(self):
        d = DS().eq("E1", 1.0, 1000).route("A", 1, [("E1", 10.0, 4.0, 2.0, 1.0)], lot=10.0).dem("A", 1e6)
        m = build_parity_model(d.build(), "units")
        self.assertAlmostEqual(m.constraints[0].coeffs[0], 1.0 + 0.25 * 2.0 + 0.75 * 1.0)   # 2,25 h por lote

    def test_varias_rotas_sao_todas_avaliadas(self):
        d = (DS().eq("E1", 0.5, 20).eq("E2", 0.5, 20).route("A", 1, [("E1", 5.0, 1, 0, 0)]).route("A", 2, [("E2", 20.0, 1, 0, 0)]).dem("A", 1e6))
        m, r, x = x_of(d.build()); self.assertEqual(len(m.variables), 2); self.assertEqual(x, [5, 20])

    def test_equipamento_indisponivel(self):
        d = DS().eq("DOWN", 0.0, 100).eq("E2", 0.5, 100).route("A", 1, [("DOWN", 10.0, 1, 0, 0)]).route("A", 2, [("E2", 10.0, 1, 0, 0)]).dem("A", 1e6)
        m, r, x = x_of(d.build()); self.assertEqual(x, [0, 50])

    def test_rota_inativa_ou_incompativel_fica_inelegivel(self):
        d = DS().eq("E1", 0.5, 100).route("A", 1, [("E1", 0.0, 1, 0, 0)]).route("B", 1, [("NAOEXISTE", 10.0, 1, 0, 0)]).dem("A", 1e6).dem("B", 1e6)
        ds = d.build(); m = build_parity_model(ds, "units")
        self.assertIn(0, m.meta["ineligible"]); self.assertIn(1, m.meta["ineligible"])
        self.assertEqual([v.ub for v in m.variables], [0.0, 0.0])

    def test_estrategias_escolhem_decisoes_diferentes(self):
        d = (DS().eq("E1", 0.5, 100).route("A", 1, [("E1", 10.0, 1, 0, 0)], price=10.0, aj=1.0).route("B", 1, [("E1", 10.0, 1, 0, 0)], price=5.0, aj=1.0)
             .dem("A", 1e6, caixas=1.0).dem("B", 1e6, caixas=5.0)).build()
        _, _, xu = x_of(d, "units")
        _, _, xlegacy = x_of(d, "legacy")
        _, _, xbox = x_of(d, "value", price_unit="per_box")
        _, _, xunit = x_of(d, "value", price_unit="per_unit")
        self.assertEqual(xu, [0, 50])        # unidades: B rende 5x mais unidades por caixa
        self.assertEqual(xlegacy, [50, 0])   # objetivo legado do V10
        self.assertEqual(xbox, [50, 0])      # valor, preço POR CAIXA
        self.assertEqual(xunit, [0, 50])     # valor, preço POR UNIDADE: a decisão INVERTE -> por isso a unidade precisa ser confirmada

    def test_valor_bloqueado_sem_unidade_confirmada(self):
        with self.assertRaises(FinancialBlocked) as cm:
            build_parity_model(one_route(), "value")
        self.assertIn("unidade do preço", str(cm.exception))
        self.assertIn("UNIDADES", str(cm.exception))                              # e diz que unidades continua disponível
        build_parity_model(one_route(), "units")                                   # unidades não depende da unidade do preço

    def test_cenario_sem_solucao_viavel(self):
        ds = one_route(); ds.variables[0].indice = 1e6                             # mínimo impossível dentro da capacidade
        r = solve(build_parity_model(ds, "units")); self.assertEqual(r.status, "infeasible")

    def test_consistencia_matematica_sem_producao_negativa(self):
        for ds in (one_route(), one_route(lot=30.0), one_route(oee=0.8)):
            m, r, x = x_of(ds); self.assertEqual(check_constraints(m, r.values), []); self.assertTrue(all(v >= 0 for v in r.values))

    def test_validador_detecta_violacao_injetada(self):
        m, r, x = x_of(one_route()); bad = list(r.values); bad[0] = 80
        self.assertTrue(any(v["tipo"] == "viola_capacity" for v in check_constraints(m, bad)))
        bad[0] = -1.0
        self.assertTrue(any(v["tipo"] == "producao_negativa" for v in check_constraints(m, bad)))

    def test_demanda_nao_e_reduzida_por_estoque(self):
        m = build_parity_model(one_route(demand=123.0), "units")                   # engine usa a demanda recebida, sem abater estoque
        self.assertEqual(next(c for c in m.constraints if c.tag == "demand").ub, 123.0)


class OperationalModelTests(unittest.TestCase):
    def ds(self, setup=4.0, products=("A",), demands=None):
        d = DS().eq("E1", 0.5, 100, setup=setup)
        for p in products:
            d.route(p, 1, [("E1", 10.0, 1, 0.0, 0.0)], lot=10.0).dem(p, (demands or {}).get(p, 1e6))
        return d.build()

    def test_oee_so_no_tempo_produtivo_e_setup_sem_oee(self):
        m = build_operational_model(self.ds(), "units", "unconfirmed", {"E1": 100.0})
        cap = next(c for c in m.constraints if c.tag == "capacity")
        self.assertAlmostEqual(cap.coeffs[0], 10.0 / (10.0 * 0.5))                 # 2 h por lote: produção / (velocidade x OEE)
        self.assertAlmostEqual(cap.coeffs[m.meta["u_index"]["A|E1"]], 4.0)         # setup em relógio: 4h, NÃO 8h

    def test_cada_codigo_ativo_gera_um_setup(self):
        d2 = self.ds(products=("A", "B"), demands={"A": 300.0, "B": 160.0})      # 30 + 16 lotes: os dois códigos são necessários
        r = solve(build_operational_model(d2, "units", "unconfirmed", {"E1": 100.0}))
        x = [round(v) for v in r.values[:2]]
        self.assertEqual(x, [30, 16])                                             # (100 - 2 setups x 4h) / 2h = 46 lotes
        # Sem limite de demanda, produzir um único código (1 setup) é melhor que dois: o setup é contabilizado de verdade.
        r0 = solve(build_operational_model(self.ds(products=("A", "B")), "units", "unconfirmed", {"E1": 100.0}))
        self.assertEqual(sum(round(v) for v in r0.values[:2]), 48)
        r1 = solve(build_operational_model(self.ds(), "units", "unconfirmed", {"E1": 100.0}))
        self.assertEqual(round(r1.values[0]), 48)                                 # (100 - 4h) / 2h

    def test_exige_dados_normalizados(self):
        d = self.ds(); d.meta["politica"] = "as_is"
        with self.assertRaises(EngineInputError):
            build_operational_model(d, "units", "unconfirmed", {"E1": 100.0})

    def test_valor_bloqueado_tambem_no_operacional(self):
        with self.assertRaises(FinancialBlocked):
            build_operational_model(self.ds(), "value", "unconfirmed", {"E1": 100.0})

    def test_equipamento_sem_calendario_nao_produz(self):
        m = build_operational_model(self.ds(), "units", "unconfirmed", {"E1": 0.0})
        self.assertEqual(m.variables[0].ub, 0.0)


class SolverTests(unittest.TestCase):
    def small(self):
        m = MipModel("t", variables=[VarDef("a", 0, None, True, obj=3), VarDef("b", 0, None, True, obj=2)])
        m.constraints.append(ConstraintDef("c1", "capacity", {0: 2, 1: 1}, ub=10.5))
        m.constraints.append(ConstraintDef("c2", "demand", {0: 1}, ub=4))
        return m

    def test_quatro_backends_concordam(self):
        objs = {name: get_solver(name).solve(self.small(), 30.0, 0.0) for name in ("cbc", "scip", "highs", "highs_direct")}
        vals = {n: round(r.objective, 6) for n, r in objs.items()}
        self.assertEqual(len(set(vals.values())), 1, vals); self.assertTrue(all(r.status == "optimal" for r in objs.values()))

    def test_solver_desconhecido(self):
        with self.assertRaises(ValueError):
            get_solver("inexistente")

    def test_inviabilidade_e_reportada(self):
        m = self.small(); m.constraints.append(ConstraintDef("lb", "lower", {1: 1}, lb=100))
        self.assertEqual(get_solver("cbc").solve(m).status, "infeasible")


if __name__ == "__main__":
    unittest.main()
