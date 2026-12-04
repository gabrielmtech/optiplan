import os
import tempfile
import unittest

import openpyxl
from openpyxl.worksheet.table import Table

from optiplan_engine.data_normalization.normalizer import normalize
from optiplan_engine.io.v10_loader import LoaderError, load_v10
from optiplan_engine.model import norm_code
from tests.engine.helpers import DS, V10_PATH

RA = ["Codigo PA", "IndiceRota", "Etapa", "Equipamento", "Velocidade Und PA/Hs", "Lote Padrao PA CX", "Campanha", "Setup", "Troca de Lote", "Rota Oficial"]
VC = ["Codigo PA", "IndiceRota", "Preço", "Pendencia", "Lote", "Volume", " ", "Volume Simulado", "Indice", "Personalizar"]
VE = ["Codigo PA", "Volume Previsto Caixa S/ Rend", "Caixas", "Volume Previsto Und"]
EQ = ["Etapa", "Equipamento", "OEE", "Tempo Efetivo", "Carga Máquina", "Carga Acumulada"]
CAD = ["Equipamento", "Turno", "Horas Disp", "Horas de Debito", "Padrão Setup h", "Padrão Troca de Lote h", "Campanha Máxima Validada Numero lotes"]


def add_table(ws, name, header, rows, row0=1, col0=1):
    for j, h in enumerate(header):
        ws.cell(row0, col0 + j, h)
    for i, r in enumerate(rows, 1):
        for j, v in enumerate(r):
            ws.cell(row0 + i, col0 + j, v)
    ref = f"{openpyxl.utils.get_column_letter(col0)}{row0}:{openpyxl.utils.get_column_letter(col0 + len(header) - 1)}{row0 + len(rows)}"
    ws.add_table(Table(displayName=name, ref=ref))


def make_workbook(path, row0=1, col0=1, drop=None):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Simulação"
    ra = [[12.0, 1, "Compressão", "COMP 1", 100.0, 10.0, 2, 3.0, 1.0, "Sim"], ["Lanç.27.01", 1, "Compressão", "COMP 1", 50.0, 20.0, 1, 3.0, 1.0, "Sim"],
          ["0012", 1, "Compressão", "COMP 1", 50.0, 20.0, 1, 3.0, 1.0, "Sim"]]
    vc = [[12.0, 1, 5.0, 2.0, 10.0, 0, 3, 0, 0, "Sim"], ["Lanç.27.01", 1, 7.0, 1.0, 20.0, 0, 4, 0, 0, "Sim"], ["0012", 1, 1.0, 1.0, 20.0, 0, 1, 0, 0, "Sim"]]
    ve = [[12.0, 500.0, 2.0, 1000.0], ["Lanç.27.01", 300.0, 1.0, 300.0], ["0012", 200.0, 1.0, 200.0]]
    eq = [["Compressão", "COMP 1", 0.5, 40.0, 0, 0.0]]
    cad = [["COMP 1", "T", 100.0, 20.0, 3.0, 1.0, 2]]
    tables = {"ra": ("Rotas_Abertas", RA, ra), "vc": ("Volume_Consolidado", VC, vc), "ve": ("Volume_Exclusivo", VE, ve), "eq": ("Equipamentos__2", EQ, eq), "cad": ("TabelaCad", CAD, cad)}
    c = col0
    for key, (name, hdr, rows) in tables.items():
        if key == drop:
            continue
        sheet = wb.create_sheet(name[:20]) if key == "cad" else ws
        add_table(sheet, name, hdr, rows, row0 if key != "cad" else 4, c if key != "cad" else 2)
        c += len(hdr) + 1 if key != "cad" else 0
    wb.save(path)


class LoaderTests(unittest.TestCase):
    def test_codigos_sempre_texto(self):
        self.assertEqual(norm_code(12.0), "12"); self.assertEqual(norm_code("0012"), "0012"); self.assertEqual(norm_code(" Lanç.27.01 "), "Lanç.27.01"); self.assertEqual(norm_code(None), "")

    def test_importa_e_preserva_codigos(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.xlsx"); make_workbook(p)
            ds = load_v10(p)
        self.assertEqual({v.product for v in ds.variables}, {"12", "Lanç.27.01", "0012"})
        self.assertEqual(len(ds.stages), 3); self.assertIn("COMP 1", ds.equipment)
        self.assertEqual(ds.equipment["COMP 1"].turno, "T"); self.assertEqual(ds.equipment["COMP 1"].setup_h, 3.0)
        self.assertEqual(ds.variables[0].aj, 3.0)           # coluna imediatamente após 'Volume' é o AJ
        self.assertTrue(any(i.code == "PRODUCT_CODE_TEXT" for i in ds.issues))

    def test_cabecalhos_deslocados_sao_detectados(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "b.xlsx"); make_workbook(p, row0=7, col0=4)
            ds = load_v10(p)
        self.assertEqual(ds.meta["contagens"]["variaveis"], 3)

    def test_coluna_obrigatoria_ausente_gera_erro_claro(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.xlsx"); make_workbook(p, drop="ve")
            with self.assertRaises(LoaderError) as cm:
                load_v10(p)
        self.assertIn("volume_exclusivo", str(cm.exception))

    @unittest.skipUnless(V10_PATH and os.path.exists(V10_PATH), "defina OPTIPLAN_V10_XLSM para o teste com o arquivo real")
    def test_v10_real(self):
        ds = load_v10(V10_PATH)
        c = ds.meta["contagens"]
        self.assertEqual((c["produtos"], c["rotas"], c["variaveis"], c["linhas_de_etapa"], c["equipamentos"], c["linhas_de_demanda"]), (92, 222, 228, 628, 28, 106))
        self.assertTrue(any(not v.product.isdigit() for v in ds.variables))      # código alfanumérico preservado
        self.assertEqual(sorted({round(v.aj) for v in ds.variables}), [1, 2, 3, 4])


class NormalizerTests(unittest.TestCase):
    def base(self):
        d = DS("x").eq("E1", 0.5, 100, setup=1.0)
        d.route("A", 1, [("E1", 10.0, 1.0, 1.0, 0.0)], lot=10.0).route("A", 1, [("E1", 10.0, 1.0, 1.0, 0.0)], lot=10.0)   # variável duplicada
        d.route("B", 1, [("E1", 10.0, 1.0, 1.0, 0.0)], lot=10.0, var_lot=None)                                              # lote em branco
        d.dem("A", 100.0).dem("A", 0.0).dem("B", 50.0)
        return d.build()

    def test_as_is_preserva_duplicatas_e_substitui_lote_em_branco_com_registro(self):
        n, log = normalize(self.base(), "as_is")
        self.assertEqual(len(n.variables), 3); self.assertEqual(len(n.demand), 3)
        self.assertEqual([v.lot for v in n.variables if v.product == "B"], [10.0])
        codes = {i.code for i in log}
        self.assertTrue({"LOT_BLANK_SUBSTITUTED", "DUP_VARIABLE", "DUP_DEMAND_ROW", "DEMAND_BLOCKED_BY_ZERO_ROW"} <= codes)

    def test_normalized_remove_duplicatas_e_usa_linha_com_demanda(self):
        n, log = normalize(self.base(), "normalized")
        self.assertEqual(len(n.variables), 2); self.assertEqual(sorted((d.product, d.demand_boxes) for d in n.demand), [("A", 100.0), ("B", 50.0)])
        self.assertTrue({"DUP_VARIABLE_REMOVED", "DUP_DEMAND_MERGED"} <= {i.code for i in log})

    def test_rota_de_uma_unica_etapa_e_registrada_sem_alterar_dados(self):
        d = DS("x").eq("E1", 0.5, 100).route("A", 1, [("E1", 10.0, 1, 0, 0)]).route("B", 1, [("E1", 10.0, 1, 0, 0), ("E1", 10.0, 1, 0, 0)]).dem("A", 1.0).dem("B", 1.0)
        n, log = normalize(d.build(), "normalized")
        issue = next(i for i in log if i.code == "ROUTE_SINGLE_STAGE")
        self.assertEqual(issue.details["produtos"], ["A"]); self.assertEqual(len(n.stages), 3)

    def test_politica_invalida(self):
        with self.assertRaises(ValueError):
            normalize(self.base(), "outra")

    def test_equipamento_sem_capacidade_e_produto_sem_rota_sao_registrados(self):
        d = DS("x").eq("Z", 0.0, 100).route("A", 1, [("Z", 10.0, 1.0, 0.0, 0.0)]).dem("A", 10.0).dem("SEMROTA", 5.0)
        _, log = normalize(d.build(), "as_is")
        self.assertTrue({"EQUIPMENT_NO_CAPACITY", "PRODUCT_NO_ROUTE"} <= {i.code for i in log})


if __name__ == "__main__":
    unittest.main()
