"""Testes da camada de leitura/validação da importação (sem banco). Cobrem o contrato de rastreabilidade:
nenhuma linha some, duplicidade idêntica ≠ conflito, unidade do OEE explícita."""
import os
import tempfile
import unittest

import openpyxl

from planning.services.importing.analysis import analyze_workbook, detect_oee_unit
from planning.services.importing.reader import WorkbookError, normalize, open_workbook, read_sheet

DEZ = os.environ.get("OPTIPLAN_DEZ_XLSM", "")
FEV = os.environ.get("OPTIPLAN_V10_XLSM", "")

PH = ["Cod Projeto", "Codigo", "Codigo Oficial", "Produto", "Familia", "Site"]
RH = ["Codigo PA", "Descrição PA", "Etapa", "Sequencia Interna Etapa", "Equipamento", "Rota Oficial", "Rota Considerada", "Lote Padrao PA CX", "Velocidade Und PA/Hs"]
EH = ["Site", "Setor", "Etapa", "Equipamento", "Periodo", "Turno", "OEE", "Horas de Debito", "Horas Disp", "Padrão Setup h"]


def P(code, name="Prod", family="F1", off=None, cod=None):
    return ["PRJ", cod if cod is not None else code, off if off is not None else code, name, family, "S1"]


def R(code, seq, equip, oficial="Sim", stage="Envase", speed=100.0, lot=1000.0, considered=True, name="Prod"):
    return [code, name, stage, seq, equip, oficial, considered, lot, speed]


def E(name, oee=0.5, site="S1", sector="SET", stage="Envase", shift="Turno 1", hd=100.0, hdeb=5.0, setup=1.5):
    return [site, sector, stage, name, "Dezembro", shift, oee, hdeb, hd, setup]


def make(path, produtos=(), rotas=(), equip=(), oee_fmt="0%", head=(4, 2, 3), ph=PH, rh=RH, eh=EH):
    wb = openpyxl.Workbook()
    wb.active.title = "Resumo"
    for title, header, rows, hrow, junk in (("Produtos", ph, produtos, head[0], 2), ("Rotas", rh, rotas, head[1], 0), ("Equipamentos", eh, equip, head[2], 1)):
        ws = wb.create_sheet(title)
        for r in range(1, hrow):
            ws.cell(r, 1, f"cabeçalho/observação {r}")
        for c, h in enumerate(header, 1):
            ws.cell(hrow, c, h)
        for i, row in enumerate(rows, 1):
            for c, v in enumerate(row, 1):
                cell = ws.cell(hrow + i, c, v)
                if title == "Equipamentos" and header[c - 1] == "OEE" and oee_fmt:
                    cell.number_format = oee_fmt
    wb.save(path)


class Base(unittest.TestCase):
    def run_case(self, **kw):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.xlsx")
            make(p, **kw)
            return analyze_workbook(p)

    def codes(self, res):
        return [i.code for i in res.report.issues]

    def assertReconciled(self, res):
        for name, rec in res.reconciliation.items():
            self.assertTrue(rec["conciliado"], f"{name} não concilia: {rec}")


class Cabecalho(Base):
    def test_cabecalho_em_linhas_diferentes_e_mapeamento_por_nome(self):
        res = self.run_case(produtos=[P("1")], rotas=[R("1", 1, "EQ1")], equip=[E("EQ1")], head=(7, 1, 5))
        self.assertEqual([res.sheets[k]["linha_do_cabecalho"] for k in ("produtos", "rotas", "equipamentos")], [7, 1, 5])
        self.assertEqual(res.sheets["rotas"]["colunas_mapeadas"]["product_name"], "Descrição PA")
        self.assertFalse(res.fatal)

    def test_nomes_com_caixa_acento_e_espacos_diferentes(self):
        res = self.run_case(produtos=[P("1")], rotas=[R("1", 1, "EQ1")], equip=[E("EQ1")], ph=["COD PROJETO", " codigo ", "CODIGO  OFICIAL", "produto", "FAMÍLIA", "site"])
        self.assertEqual(len(res.products), 1); self.assertEqual(normalize(" Descrição  PA "), normalize("descricao pa"))

    def test_alias_legado_decricao_e_oee_cogtive_ainda_funcionam(self):
        res = self.run_case(produtos=[P("1")], rotas=[R("1", 1, "EQ1")], equip=[E("EQ1")], rh=[("Decricao" if h == "Descrição PA" else h) for h in RH], eh=[("OEE COGTIVE" if h == "OEE" else h) for h in EH])
        self.assertEqual(res.sheets["rotas"]["colunas_mapeadas"]["product_name"], "Decricao"); self.assertEqual(res.oee[0].source, "cogtive")

    def test_aba_ou_coluna_obrigatoria_ausente_e_fatal_com_mensagem(self):
        res = self.run_case(produtos=[P("1")], rotas=[R("1", 1, "EQ1")], equip=[E("EQ1")], rh=[h for h in RH if h != "Sequencia Interna Etapa"])
        self.assertTrue(res.fatal); self.assertFalse(res.can_persist); self.assertIn("ABA_OU_CABECALHO_NAO_ENCONTRADO", self.codes(res))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.xlsx"); wb = openpyxl.Workbook(); wb.save(p)
            with self.assertRaises(WorkbookError):
                read_sheet(open_workbook(p), "produtos")


class Produtos(Base):
    def test_codigos_alfanumericos_e_zeros_a_esquerda_preservados_como_texto(self):
        res = self.run_case(produtos=[P(12.0, "A"), P("Lanç.27.04", "B"), P("0012", "C")])
        self.assertEqual(sorted(p.official_code for p in res.products), ["0012", "12", "Lanç.27.04"])

    def test_duplicidade_identica_e_registrada_sem_perder_linhas(self):
        res = self.run_case(produtos=[P("1"), P("1"), P("2")])
        self.assertEqual(len(res.products), 2); self.assertIn("PRODUTO_DUPLICIDADE_IDENTICA", self.codes(res)); self.assertNotIn("PRODUTO_CONFLITO", self.codes(res))
        self.assertEqual(res.reconciliation["produtos"], {"lidas": 3, "aproveitadas": 2, "duplicadas": 1, "retidas": 0, "ignoradas": 0, "conciliado": True})

    def test_mesmo_codigo_com_informacoes_divergentes_e_conflito_e_nada_e_escolhido(self):
        res = self.run_case(produtos=[P("9", family="50"), P("9", family="52"), P("2")])
        self.assertEqual([p.official_code for p in res.products], ["2"]); self.assertEqual(len(res.products_withheld), 2)
        issue = next(i for i in res.report.issues if i.code == "PRODUTO_CONFLITO")
        self.assertEqual((issue.action, issue.details["campos_divergentes"]), ("retido_para_analise", ["family"]))
        self.assertEqual([l["family"] for l in issue.details["linhas"]], ["50", "52"]); self.assertReconciled(res)

    def test_linhas_sem_codigo_ou_nome_sao_ignoradas_com_aba_linha_e_campo(self):
        res = self.run_case(produtos=[P("1"), ["P", "", "", "Sem código", "F", "S"], P("3", name="")])
        issues = {i.code: i for i in res.report.issues if i.code in ("PRODUTO_SEM_CODIGO", "PRODUTO_SEM_NOME")}
        self.assertEqual(issues["PRODUTO_SEM_CODIGO"].row, 6); self.assertEqual(issues["PRODUTO_SEM_NOME"].row, 7); self.assertEqual(issues["PRODUTO_SEM_CODIGO"].sheet, "Produtos")
        self.assertEqual(res.reconciliation["produtos"]["ignoradas"], 2); self.assertReconciled(res)


class Equipamentos(Base):
    def test_equipamento_incompleto_e_sem_horas_sao_sinalizados(self):
        res = self.run_case(equip=[E("EQ1", site="", shift="", hd=0.0), E("EQ2", hdeb=None)])
        c = self.codes(res)
        self.assertIn("EQUIPAMENTO_INCOMPLETO", c); self.assertIn("EQUIPAMENTO_SEM_HORAS_DISPONIVEIS", c); self.assertIn("EQUIPAMENTO_SEM_HORAS_DE_DEBITO", c)
        self.assertEqual(len(res.equipment), 2)

    def test_equipamento_sem_nome_e_duplicidades(self):
        res = self.run_case(equip=[E("EQ1"), E("eq1 "), E("EQ2"), E("EQ2", sector="OUTRO"), E("")])
        c = self.codes(res)
        self.assertIn("EQUIPAMENTO_DUPLICIDADE_IDENTICA", c); self.assertIn("EQUIPAMENTO_CONFLITO", c); self.assertIn("EQUIPAMENTO_SEM_NOME", c)
        self.assertEqual([e.name for e in res.equipment], ["EQ1"]); self.assertEqual(len(res.equipment_withheld), 2); self.assertReconciled(res)


class OEE(Base):
    def oee(self, values, fmt="0%"):
        res = self.run_case(equip=[E(f"EQ{i}", oee=v) for i, v in enumerate(values)], oee_fmt=fmt)
        return res, [(o.status, o.value) for o in res.oee]

    def test_formato_percentual_do_excel_e_fracao(self):
        res, r = self.oee([0.408, 0.85])
        self.assertEqual(r, [("ok", 0.408), ("ok", 0.85)]); self.assertTrue(all(o.unit == "fraction" for o in res.oee))

    def test_zero_vazio_e_invalido_sao_tres_coisas_diferentes(self):
        res, r = self.oee([0, None, "abc", -0.2, 0.5])
        self.assertEqual([s for s, _ in r], ["zero", "empty", "invalid", "invalid", "ok"])
        c = self.codes(res)
        self.assertTrue({"OEE_ZERO", "OEE_VAZIO", "OEE_INVALIDO"} <= set(c))
        self.assertEqual([o.status for o in res.oee if o.status == "zero"], ["zero"]); self.assertEqual(r[0][1], 0.0)   # zero é valor, não ausência

    def test_acima_de_100_em_coluna_fracao_nao_e_reescalado_nem_descartado_em_silencio(self):
        res, r = self.oee([0.4, 1.289, 0.5])
        self.assertEqual(r[1], ("above_100", 1.289))
        i = next(i for i in res.report.issues if i.code == "OEE_ACIMA_DE_100"); self.assertEqual((i.action, i.row), ("retido_para_analise", 5))   # cabeçalho na linha 3: 2º valor = linha 5

    def test_coluna_em_percentual_sem_formato_e_dividida_por_100_de_forma_explicita(self):
        res, r = self.oee([85, 90, 40], fmt="General")
        self.assertEqual([round(v, 2) for _, v in r], [0.85, 0.9, 0.4]); self.assertTrue(all(o.unit == "percent" for o in res.oee))
        self.assertTrue(any(i.code == "OEE_UNIDADE_DETECTADA" and "percent" in i.message for i in res.report.issues))

    def test_coluna_misturada_sem_formato_e_ambigua_e_pede_validacao(self):
        res, r = self.oee([0.5, 85, 0.6, 70], fmt="General")
        self.assertEqual({s for s, _ in r}, {"ambiguous_unit"}); self.assertIn("OEE_UNIDADE_AMBIGUA", self.codes(res))
        self.assertEqual(detect_oee_unit([0.5, 85, 0.6, 70], ["General"] * 4)[0], "ambiguous")

    def test_texto_com_simbolo_de_percentual(self):
        res, r = self.oee(["85%", "40,5 %"], fmt="General")
        self.assertEqual([round(v, 3) for _, v in r], [0.85, 0.405])


class Rotas(Base):
    BASE = dict(produtos=[P("1"), P("2")], equip=[E("EQ1"), E("EQ2"), E("EQ3")])

    def test_alternativas_sao_preservadas_sem_combinacoes_artificiais(self):
        rows = [R("1", 1, "EQ1", "Sim", "Pesagem"), R("1", 2, "EQ2", "Sim", "Envase"), R("1", 2, "EQ3", "Não", "Envase")]
        res = self.run_case(rotas=rows, **self.BASE)
        self.assertEqual(len(res.steps), 3)                                   # exatamente as linhas da planilha: nenhuma combinação criada
        self.assertEqual({(s.sequence, s.equipment): s.role for s in res.steps}, {(1, "EQ1"): "official", (2, "EQ2"): "official", (2, "EQ3"): "alternative"})
        self.assertEqual(res.report.counts["etapas"]["posicoes_com_alternativas"], 1); self.assertEqual(res.report.counts["etapas"]["posicoes_(produto,sequencia)"], 2)

    def test_sequencia_invalida_e_equipamento_ausente_sao_ignorados_com_motivo(self):
        rows = [R("1", 1, "EQ1"), R("1", "ABC", "EQ2"), R("1", None, "EQ3"), R("1", 2, ""), R("1", 0, "EQ1")]
        res = self.run_case(rotas=rows, **self.BASE)
        c = self.codes(res)
        self.assertEqual(c.count("ETAPA_SEQUENCIA_INVALIDA"), 3); self.assertEqual(c.count("ETAPA_SEM_EQUIPAMENTO"), 1)
        self.assertEqual(len(res.steps), 1); self.assertEqual(res.reconciliation["etapas"]["ignoradas"], 4); self.assertReconciled(res)

    def test_duplicidade_identica_x_conflito_de_papel_x_conflito_de_velocidade(self):
        rows = [R("1", 1, "EQ1", "Sim"), R("1", 1, "EQ1", "Sim"),                                   # idênticas
                R("1", 2, "EQ2", "Sim"), R("1", 2, "EQ2", "Não"),                                   # papel oficial × alternativo
                R("2", 1, "EQ3", "Sim", speed=100.0), R("2", 1, "EQ3", "Sim", speed=250.0)]         # velocidade diferente
        res = self.run_case(rotas=rows, **self.BASE)
        c = self.codes(res)
        self.assertEqual((c.count("ETAPA_DUPLICIDADE_IDENTICA"), c.count("ETAPA_CONFLITO")), (1, 2))
        self.assertEqual(len(res.steps), 1); self.assertEqual(len(res.steps_withheld), 4); self.assertEqual(len(res.steps_duplicate), 1); self.assertReconciled(res)
        div = {tuple(i.details["campos_divergentes"]) for i in res.report.issues if i.code == "ETAPA_CONFLITO"}
        self.assertEqual(div, {("role",), ("speed",)})

    def test_posicao_sem_oficial_produto_e_equipamento_nao_cadastrados_nao_criam_cadastro(self):
        rows = [R("1", 1, "EQ1", "Não"), R("99", 1, "EQX", "Sim", name="Produto de rota")]
        res = self.run_case(rotas=rows, **self.BASE)
        c = self.codes(res)
        self.assertIn("POSICAO_SEM_EQUIPAMENTO_OFICIAL", c); self.assertIn("PRODUTO_DA_ROTA_NAO_CADASTRADO", c); self.assertIn("EQUIPAMENTO_DA_ROTA_NAO_CADASTRADO", c)
        self.assertNotIn("99", {p.official_code for p in res.products}); self.assertNotIn("EQX", {e.name for e in res.equipment})

    def test_etapas_de_produto_em_conflito_ficam_retidas(self):
        res = self.run_case(produtos=[P("1", family="a"), P("1", family="b"), P("2")], rotas=[R("1", 1, "EQ1"), R("2", 1, "EQ1")], equip=[E("EQ1")])
        self.assertEqual([s.product_code for s in res.steps], ["2"]); self.assertEqual([s.product_code for s in res.steps_withheld], ["1"]); self.assertIn("ETAPA_DE_PRODUTO_RETIDO", self.codes(res))

    def test_papel_desconhecido_e_alerta_mas_nao_perde_a_etapa(self):
        res = self.run_case(rotas=[R("1", 1, "EQ1", "talvez")], **self.BASE)
        self.assertEqual(res.steps[0].role, "unknown"); self.assertIn("ETAPA_ROTA_OFICIAL_INVALIDA", self.codes(res))

    def test_velocidade_e_lote_sao_lidos_das_colunas_reais(self):
        res = self.run_case(rotas=[R("1", 1, "EQ1", speed=4200.0, lot=10400.0)], **self.BASE)
        self.assertEqual((res.steps[0].speed, res.steps[0].lot), (4200.0, 10400.0))


@unittest.skipUnless(DEZ and os.path.exists(DEZ), "defina OPTIPLAN_DEZ_XLSM para o teste de aceite com a planilha de dezembro")
class PlanilhaDeDezembro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = analyze_workbook(DEZ)

    def test_numeros_de_referencia_do_qa(self):
        c = self.res.report.counts
        self.assertEqual(self.res.sheets["produtos"]["linha_do_cabecalho"], 4)
        self.assertEqual((c["produtos"]["linhas_lidas"], c["produtos"]["codigos_distintos"], c["produtos"]["codigos_alfanumericos_preservados"]), (228, 226, 3))
        self.assertEqual(sorted(k for p in self.res.products for k in [p.official_code] if not k.isdigit()), ["Lanç.27.04", "Lanç.27.14", "Lanç.27.15"])
        self.assertEqual(c["equipamentos"]["linhas_lidas"], 61); self.assertEqual(c["equipamentos"]["nomes_distintos"], 61)
        e = c["etapas"]
        self.assertEqual((e["linhas_lidas"], e["produtos_distintos_nas_linhas_lidas"], e["equipamentos_distintos_nas_linhas_lidas"], e["linhas_com_Rota_Oficial_Sim"], e["linhas_com_Rota_Oficial_Nao"]), (769, 151, 59, 645, 124))
        o = c["oee"]
        self.assertEqual((o["registros_identificados_(coluna_OEE)"], o["zero"], o["above_100"], o["ok"], o["empty"], o["invalid"]), (61, 2, 3, 56, 0, 0))

    def test_nenhuma_linha_some(self):
        for name, rec in self.res.reconciliation.items():
            self.assertTrue(rec["conciliado"], (name, rec))
        self.assertEqual(self.res.reconciliation["etapas"]["lidas"], 769)

    def test_conflitos_e_duplicidades_reais_classificados(self):
        by = self.res.report.by_code()
        self.assertEqual(by.get("PRODUTO_CONFLITO"), 2); self.assertNotIn("PRODUTO_DUPLICIDADE_IDENTICA", by)
        self.assertEqual({i.key for i in self.res.report.issues if i.code == "PRODUTO_CONFLITO"}, {"9069", "9074"})
        self.assertEqual((by.get("ETAPA_DUPLICIDADE_IDENTICA"), by.get("ETAPA_CONFLITO")), (1, 10))
        self.assertEqual(sorted(i.key for i in self.res.report.issues if i.code == "OEE_ACIMA_DE_100"), ["BOX - PES - COL/INJ UPPII", "HOGNER L 01 - ESTR - INJ UPPII", "HOGNER L 06 - ESTR - INJ UPPII"])
        self.assertEqual(sorted(i.key for i in self.res.report.issues if i.code == "OEE_ZERO"), ["ENCARTUCHADEIRA ECO 60", "MANIPULAÇÃO SUSPENSÃO"])

    def test_alternativas_preservadas_sem_combinar(self):
        total = len(self.res.steps) + len(self.res.steps_withheld) + len(self.res.steps_duplicate)
        self.assertEqual(total, 769)                                                           # cada linha da planilha tem exatamente um destino
        self.assertTrue(any(s.role == "alternative" for s in self.res.steps))


@unittest.skipUnless(FEV and os.path.exists(FEV), "defina OPTIPLAN_V10_XLSM (fevereiro) para o teste de estrutura complementar")
class PlanilhaDeFevereiroComplementar(unittest.TestCase):
    def test_estrutura_similar_e_conciliada(self):
        res = analyze_workbook(FEV)
        self.assertFalse(res.fatal)
        for rec in res.reconciliation.values():
            self.assertTrue(rec["conciliado"])


if __name__ == "__main__":
    unittest.main()
