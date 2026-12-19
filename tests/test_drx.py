"""
Testes do módulo de difração de raios X (vespera.core.drx): leitores de difratograma, CIF, reflexões,
arquivo para o MAUD, gráfico, projeto e linha de comando. Usa só arquivos sintéticos gerados aqui.
"""

import contextlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from vespera import cli  # noqa: E402
from vespera.core import Projeto  # noqa: E402
from vespera.core import drx  # noqa: E402
from vespera.core.drx_grafico import formula_quimica  # noqa: E402

# Posições conhecidas do CeO2 (fluorita, a = 5,411 Å, Cu Kα1)
PICOS_CEO2 = {(1, 1, 1): 28.55, (2, 0, 0): 33.08, (2, 2, 0): 47.48, (3, 1, 1): 56.34}

CIF_NACL = """
# NaCl (halita), escrito para os testes
data_NaCl
_chemical_formula_sum 'Na Cl'
_cell_length_a 5.6402(3)
_cell_length_b 5.6402(3)
_cell_length_c 5.6402(3)
_cell_angle_alpha 90
_cell_angle_beta 90.0
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'F m -3 m'
loop_
_symmetry_equiv_pos_site_id
_symmetry_equiv_pos_as_xyz
1 'x, y, z'
2 'x, y+1/2, z+1/2'
3 'x+1/2, y, z+1/2'
4 'x+1/2, y+1/2, z'
5 '-x, -y, -z'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
Na1 Na+ 0 0 0 1.0
Cl1 Cl- 0.5 0.5 0.5 1.
"""


def _raw_shimadzu(caminho, contagens, inicio=10.0, passo=0.02, lam=1.5406):
    n = len(contagens)
    cab = bytearray(968)
    cab[:12] = b"Shimadzu XRD"
    cab[16:24] = b"Ver 4.5\0"
    cab[220:222] = b"Cu"
    for off, val in ((224, int(lam * 1e5)), (244, 400), (248, 300), (600, int(passo * 1e4)),
                     (608, int(inicio * 1e4)), (612, int(round((inicio + (n - 1) * passo) * 1e4))), (624, n)):
        struct.pack_into("<I", cab, off, val)
    with open(caminho, "wb") as f:
        f.write(bytes(cab) + struct.pack(f"<{n}I", *contagens))


class TestLeitores(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _arq(self, nome, texto):
        caminho = os.path.join(self.d, nome)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(texto)
        return caminho

    def test_shimadzu_raw(self):
        caminho = os.path.join(self.d, "a.RAW")
        _raw_shimadzu(caminho, list(range(100, 151)))
        dif = drx.ler_difratograma(caminho)
        self.assertEqual(len(dif), 51)
        self.assertAlmostEqual(dif.dois_theta[0], 10.0)
        self.assertAlmostEqual(dif.dois_theta[-1], 11.0)
        self.assertEqual(dif.intensidade[-1], 150)
        self.assertAlmostEqual(dif.comprimento_onda, 1.5406)
        self.assertEqual((dif.meta["kV"], dif.meta["mA"], dif.meta["formato"]), (40.0, 30.0, "Shimadzu RAW"))

    def test_raw_de_outra_versao_da_mensagem_clara(self):
        caminho = os.path.join(self.d, "b.RAW")
        _raw_shimadzu(caminho, [1, 2, 3, 4])
        with open(caminho, "r+b") as f:
            f.seek(624)
            f.write(struct.pack("<I", 999999))
        with self.assertRaisesRegex(ValueError, "Exporte o arquivo em texto"):
            drx.ler_difratograma(caminho)

    def test_raw_binario_de_outro_fabricante(self):
        caminho = os.path.join(self.d, "c.raw")
        with open(caminho, "wb") as f:
            f.write(b"RAW1.01\0\0\0" + bytes(200))
        with self.assertRaisesRegex(ValueError, "ainda não suportado"):
            drx.ler_difratograma(caminho)

    def test_shimadzu_ascii(self):
        texto = ("*Profile Data Ascii Dump (XRD)\n Target = Cu\n Voltage = 30.0 (kV)\n Current = 30.0 (mA)\n"
                 "   <2Theta>   <   I   >\n    10.0000      118\n    10.0200      126\n    10.0400      116\n")
        dif = drx.ler_difratograma(self._arq("s.txt", texto))
        self.assertEqual(list(dif.intensidade), [118, 126, 116])
        self.assertEqual(dif.meta["alvo"], "Cu")
        self.assertEqual(dif.meta["kV"], 30.0)

    def test_xy_com_virgula_decimal_e_cabecalho(self):
        texto = "Amostra X\n2theta;intensidade\n10,00;5,5\n10,02;6,0\n10,04;7,25\n"
        dif = drx.ler_difratograma(self._arq("v.csv", texto))
        np.testing.assert_allclose(dif.dois_theta, [10.0, 10.02, 10.04])
        np.testing.assert_allclose(dif.intensidade, [5.5, 6.0, 7.25])

    def test_csv_com_ponto_e_xy_com_espacos(self):
        dif = drx.ler_difratograma(self._arq("p.csv", "2theta,I\n20.0,1\n20.1,2\n20.2,3\n"))
        self.assertEqual(list(dif.intensidade), [1, 2, 3])
        dif = drx.ler_difratograma(self._arq("e.xy", "# comentário\n20.0  1  0.1\n20.1  2  0.1\n20.2  3  0.1\n"))
        self.assertEqual(list(dif.dois_theta), [20.0, 20.1, 20.2])

    def test_texto_que_nao_e_difratograma(self):
        with self.assertRaisesRegex(ValueError, "não encontrei"):
            drx.ler_difratograma(self._arq("conversa.txt", "oi, tudo bem?\nmanda o arquivo\n"))
        with self.assertRaisesRegex(ValueError, "não parece ser 2θ"):
            drx.ler_difratograma(self._arq("t.txt", "1000 1\n2000 2\n3000 3\n"))

    def test_xrdml(self):
        texto = """<?xml version="1.0"?>
<xrdMeasurements xmlns="http://www.xrdml.com/XRDMeasurement/1.5">
 <xrdMeasurement><usedWavelength><kAlpha1 unit="Angstrom">1.5405980</kAlpha1></usedWavelength>
  <scan><dataPoints>
   <positions axis="2Theta" unit="deg"><startPosition>20.00</startPosition><endPosition>20.04</endPosition></positions>
   <counts unit="counts">10 20 30</counts>
  </dataPoints></scan></xrdMeasurement></xrdMeasurements>"""
        dif = drx.ler_difratograma(self._arq("m.xrdml", texto))
        np.testing.assert_allclose(dif.dois_theta, [20.0, 20.02, 20.04])
        self.assertEqual(list(dif.intensidade), [10, 20, 30])
        self.assertAlmostEqual(dif.comprimento_onda, 1.540598)


class TestMaud(unittest.TestCase):
    def test_exportar_e_converter_em_lote(self):
        with tempfile.TemporaryDirectory() as d:
            bom = os.path.join(d, "amostra.csv")
            with open(bom, "w", encoding="utf-8") as f:
                f.write("2θ;I\n10,00;5,5\n10,02;6\n10,04;7\n")
            ruim = os.path.join(d, "conversa.txt")
            with open(ruim, "w", encoding="utf-8") as f:
                f.write("nada aqui")
            saida = os.path.join(d, "maud")
            resultados = drx.converter_para_maud([bom, ruim], saida)
            self.assertIsNone(resultados[0][2])
            self.assertIsNotNone(resultados[1][2])  # erro relatado, sem interromper o lote
            with open(resultados[0][1], encoding="ascii") as f:
                linhas = f.read().splitlines()
            self.assertEqual(linhas, ["10.0000 5.5", "10.0200 6", "10.0400 7"])  # sem cabeçalho, ponto decimal


class TestCif(unittest.TestCase):
    def test_parser_le_incertezas_aspas_e_loops(self):
        d = drx.ler_cif_dados(CIF_NACL)
        self.assertEqual(d["_bloco"], "NaCl")
        self.assertEqual(d["_chemical_formula_sum"], "Na Cl")
        self.assertEqual(d["_symmetry_equiv_pos_as_xyz"][1], "x, y+1/2, z+1/2")
        self.assertEqual(d["_atom_site_type_symbol"], ["Na+", "Cl-"])
        self.assertAlmostEqual(drx._valor_cif("5.6402(3)"), 5.6402)
        self.assertIsNone(drx._valor_cif("?"))

    def test_campo_de_texto_com_ponto_e_virgula(self):
        d = drx.ler_cif_dados("data_x\n_publ_section_title\n;\nUm título\nem duas linhas\n;\n_cell_length_a 3\n")
        self.assertEqual(d["_publ_section_title"], "Um título\nem duas linhas")
        self.assertEqual(d["_cell_length_a"], "3")

    def test_operacao_de_simetria_sem_eval(self):
        rot, trans = drx._parse_operacao("-y+1/2, x-z, 1/4+z")
        np.testing.assert_allclose(rot, [[0, -1, 0], [1, 0, -1], [0, 0, 1]])
        np.testing.assert_allclose(trans, [0.5, 0, 0.25])
        with self.assertRaises(ValueError):
            drx._parse_operacao("__import__('os')")
        with self.assertRaises(ValueError):
            drx._parse_operacao("x, y")

    def test_fase_do_cif(self):
        fase = drx.Fase.de_cif(CIF_NACL)
        self.assertEqual(fase.nome, "NaCl")
        self.assertEqual(fase.grupo_espacial, "F m -3 m")
        self.assertEqual(len(fase.operacoes), 5)
        self.assertEqual([a[0] for a in fase.atomos], ["Na", "Cl"])
        tt = [round(r.dois_theta, 2) for r in fase.reflexoes(1.5406, 20, 50)]
        self.assertTrue(any(abs(v - 31.70) < 0.02 for v in tt))  # (200), o pico mais forte da halita
        self.assertEqual(len(tt), 3)  # (111), (200), (220): os de índices misturados são proibidos na rede F

    def test_cif_sem_cela_ou_sem_simetria(self):
        with self.assertRaisesRegex(ValueError, "cela"):
            drx.Fase.de_cif("data_x\n_cell_length_a 4\n")
        fase = drx.Fase.de_cif("data_x\n_cell_length_a 4\n_cell_length_b 4\n_cell_length_c 4\n"
                               "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n")
        self.assertTrue(any("simetria" in a for a in fase.avisos))
        self.assertTrue(fase.reflexoes(1.5406, 10, 60))


class TestReflexoes(unittest.TestCase):
    def setUp(self):
        self.fase = drx.fase_exemplo_ceo2()
        self.refl = self.fase.reflexoes(1.5406, 10, 80)

    def test_posicoes_e_extincoes_do_ceo2(self):
        por_hkl = {r.hkl: r for r in self.refl}
        for hkl, tt in PICOS_CEO2.items():
            self.assertAlmostEqual(por_hkl[hkl].dois_theta, tt, delta=0.03)
        self.assertNotIn((1, 0, 0), por_hkl)
        self.assertNotIn((2, 1, 0), por_hkl)  # índices misturados: extinto na rede F
        self.assertEqual(len(self.refl), 8)

    def test_intensidades_relativas(self):
        por_hkl = {r.hkl: r for r in self.refl}
        self.assertEqual(max(self.refl, key=lambda r: r.intensidade).hkl, (1, 1, 1))
        self.assertAlmostEqual(por_hkl[(1, 1, 1)].intensidade, 100.0)
        self.assertGreater(por_hkl[(2, 2, 0)].intensidade, por_hkl[(2, 0, 0)].intensidade)
        self.assertEqual(por_hkl[(3, 1, 1)].multiplicidade, 24)

    def test_rotulos(self):
        r = drx.Reflexao(30.0, 3.0, (1, -1, 0), 50.0)
        self.assertEqual(r.rotulo, "(1-10)")
        self.assertEqual(r.rotulo_grafico, r"$(1\bar{1}0)$")
        self.assertEqual(drx.Reflexao(30.0, 3.0, (1, 1, 1), 50.0).rotulo_grafico, "(111)")
        self.assertEqual(drx.Reflexao(30.0, 3.0, (10, 2, 0), 50.0).rotulo, "(10 2 0)")

    def test_ida_e_volta_pelo_cif_gerado(self):
        copia = drx.fase_do_dict(self.fase.para_dict())
        self.assertEqual(len(copia.operacoes), len(self.fase.operacoes))
        np.testing.assert_allclose([r.dois_theta for r in copia.reflexoes(1.5406, 10, 80)],
                                   [r.dois_theta for r in self.refl])

    def test_formula_no_grafico(self):
        self.assertEqual(formula_quimica("CeO2"), "CeO$_{2}$")
        self.assertEqual(formula_quimica("Ce0.7Gd0.3O1.85"), "Ce$_{0.7}$Gd$_{0.3}$O$_{1.85}$")
        self.assertEqual(formula_quimica("Óxido de cério"), "Óxido de cério")


class TestTabelaEProjeto(unittest.TestCase):
    def test_dataframe_mesma_grade_e_grades_diferentes(self):
        x = np.arange(10, 12.001, 0.02)
        a = drx.Difratograma("A", x, np.ones_like(x))
        b = drx.Difratograma("A", x, 2 * np.ones_like(x))
        df = drx.dataframe_de_difratogramas([a, b])
        self.assertEqual(list(df.columns), [drx.COLUNA_2THETA, "A", "A (2)"])
        self.assertEqual(len(df), len(x))
        c = drx.Difratograma("C", np.arange(11, 13.001, 0.05), np.full(41, 3.0))
        df = drx.dataframe_de_difratogramas([a, c])
        self.assertAlmostEqual(df[drx.COLUNA_2THETA].iloc[-1], 13.0, places=3)
        self.assertTrue(np.isnan(df["A"].iloc[-1]))  # fora da faixa medida fica vazio
        self.assertTrue(np.isnan(df["C"].iloc[0]))

    def test_projeto_drx_salva_reabre_e_exporta(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Projeto(tipo="drx")
            self.assertEqual(len(proj.config["drx_fases"]), 1)  # exemplo já com a fase CeO2
            caminho = proj.salvar(os.path.join(d, "drx.vespera"))
            reaberto = Projeto.abrir(caminho)
            self.assertEqual(reaberto.tipo, "drx")
            self.assertEqual(reaberto.dados.shape, proj.dados.shape)
            meta = reaberto.metadados()
            self.assertEqual((meta["rotulo_x"], meta["min_x"], meta["max_x"]), ("2θ (graus)", 10.0, 80.0))
            for ext in ("pdf", "png", "svg"):
                saida = reaberto.exportar(os.path.join(d, f"f.{ext}"))
                self.assertGreater(os.path.getsize(saida), 1000)

    def test_grafico_marca_fases_e_hkl_na_amostra_certa(self):
        x = np.round(np.arange(10, 80.001, 0.02), 4)
        fase = drx.fase_exemplo_ceo2()
        df = pd.DataFrame({drx.COLUNA_2THETA: x, "Ruído": 100 + np.sin(x) * 5,
                           "CeO2": drx.padrao_simulado(fase, x)})
        fig = Projeto(tipo="drx", dados=df, config={"drx_fases": [fase.para_dict()]}).renderizar()
        ax = fig.axes[0]
        textos = [t.get_text() for t in ax.texts]
        self.assertIn("(111)", textos)
        # O hkl fica sobre a curva do CeO2 (a de cima, empilhada), não sobre a de ruído
        y_111 = next(t.xy[1] for t in ax.texts if t.get_text() == "(111)")
        self.assertGreater(y_111, 150)
        rotulos = [t.get_text() for t in ax.get_legend().get_texts()]
        self.assertEqual(rotulos, ["Ruído", "CeO2", "CeO$_{2}$"])

    def test_amostra_oculta_e_sem_dados(self):
        fig = Projeto(tipo="drx", config={"drx_amostras_ocultas": ["CeO2 calcinado 500 °C"]}).renderizar()
        self.assertEqual(len(fig.axes[0].get_lines()), 2)  # 1 curva + item da fase na legenda
        vazio = Projeto(tipo="drx", dados=pd.DataFrame({drx.COLUNA_2THETA: []}), config={"drx_fases": []})
        self.assertIn("Importe", vazio.renderizar().axes[0].texts[0].get_text())


class TestLinhaDeComandoDrx(unittest.TestCase):
    def _rodar(self, *args):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            codigo = cli.main(list(args))
        return codigo, saida.getvalue(), erro.getvalue()

    def test_fluxo_completo(self):
        with tempfile.TemporaryDirectory() as d:
            raw = os.path.join(d, "amostra.RAW")
            x = np.round(np.arange(10, 80.001, 0.02), 4)
            _raw_shimadzu(raw, drx.padrao_simulado(drx.fase_exemplo_ceo2(), x).astype(int).tolist())
            cif = os.path.join(d, "CeO2.cif")
            with open(cif, "w", encoding="utf-8") as f:
                f.write(drx.fase_exemplo_ceo2().para_cif())

            codigo, saida, _ = self._rodar("drx", "info", raw, "--json")
            self.assertEqual(codigo, 0)
            self.assertEqual(json.loads(saida)["pontos"], 3501)

            codigo, saida, _ = self._rodar("drx", "fases", cif, "--faixa", "20", "40")
            self.assertEqual(codigo, 0)
            self.assertIn("(111)", saida)
            self.assertIn("28.5", saida)

            codigo, _, _ = self._rodar("drx", "converter", os.path.join(d, "*.RAW"), "--pasta", os.path.join(d, "m"))
            self.assertEqual(codigo, 0)
            self.assertTrue(os.path.exists(os.path.join(d, "m", "amostra_maud.txt")))

            fig, proj = os.path.join(d, "fig.png"), os.path.join(d, "drx.vespera")
            codigo, _, _ = self._rodar("drx", "grafico", raw, "--cif", cif, "-o", fig, "--projeto", proj)
            self.assertEqual(codigo, 0)
            self.assertTrue(os.path.getsize(fig) > 1000)
            self.assertEqual(Projeto.abrir(proj).config["drx_fases"][0]["nome"], "CeO2")
            codigo, _, _ = self._rodar("render", proj, "-o", os.path.join(d, "fig.svg"))
            self.assertEqual(codigo, 0)

    def test_erros(self):
        codigo, _, erro = self._rodar("drx", "info", "nao_existe.RAW")
        self.assertEqual(codigo, 1)
        self.assertIn("ERRO", erro)
        codigo, _, _ = self._rodar("drx", "grafico", "nao_existe.xy")
        self.assertEqual(codigo, 1)

    def test_nucleo_drx_nao_carrega_qt(self):
        codigo = ("import sys; import vespera.core.drx, vespera.core.drx_grafico; "
                  "sys.exit(1 if any(m.startswith('PySide6') for m in sys.modules) else 0)")
        raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.assertEqual(subprocess.run([sys.executable, "-c", codigo], cwd=raiz).returncode, 0)


class TestPainelDrx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError as exc:
            raise unittest.SkipTest(f"Qt indisponível: {exc}")
        cls.app = QApplication.instance() or QApplication([])

    def test_importar_ocultar_e_config(self):
        from vespera.gui.drx_painel import DrxPainel

        painel = DrxPainel()
        proj = Projeto(tipo="drx")
        painel.carregar(proj.dados, proj.config_completa(), "Difratogramas", "")
        self.assertEqual(painel.lista_amostras.count(), 2)
        with tempfile.TemporaryDirectory() as d:
            caminho = os.path.join(d, "nova.xy")
            with open(caminho, "w", encoding="utf-8") as f:
                f.write("\n".join(f"{10 + i * 0.02:.2f} {i}" for i in range(50)))
            sinais = []
            painel.alterado.connect(lambda: sinais.append(1))
            self.assertEqual(painel.importar_arquivos([caminho]), 1)
        self.assertTrue(sinais)
        self.assertEqual(painel.lista_amostras.count(), 3)
        from PySide6.QtCore import Qt

        painel.lista_amostras.item(0).setCheckState(Qt.Unchecked)
        cfg = painel.obter_config()
        self.assertEqual(cfg["drx_amostras_ocultas"], ["CeO2 calcinado 500 °C"])
        self.assertEqual(len(cfg["drx_fases"]), 1)
        self.assertEqual(painel.obter_metadados()["rotulo_y"], "Intensidade (u.a.)")


if __name__ == "__main__":
    unittest.main()
