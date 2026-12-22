"""Testes da sugestão automática (arquivo solto → o que ele parece ser → gráfico montado)."""

import os
import sys
import tempfile
import unittest

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from vespera.core import drx  # noqa: E402
from vespera.core.sugestao import analisar_arquivos, ler_tabela, montar_projeto  # noqa: E402


def _ids(analise):
    return [a.id for a in analise.acoes]


class TestSugestao(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def _arquivo(self, nome, texto):
        caminho = os.path.join(self.dir, nome)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(texto)
        return caminho

    # ---------- leitura ----------
    def test_ler_tabela_virgula_decimal_e_ponto_e_virgula(self):
        c = self._arquivo("a.csv", "Grupo;Média;DP\nA;12,5;1,1\nB;1.234,5;2,0\n")
        df = ler_tabela(c)
        self.assertEqual(list(df.columns), ["Grupo", "Média", "DP"])
        self.assertAlmostEqual(df["Média"][0], 12.5)
        self.assertAlmostEqual(df["Média"][1], 1234.5)
        self.assertEqual(df["Grupo"].tolist(), ["A", "B"])

    def test_ler_tabela_sem_cabecalho_e_espacos(self):
        df = ler_tabela(self._arquivo("b.txt", "1 2.5\n2 3.5\n3 4.0\n"))
        self.assertEqual(list(df.columns), ["Coluna 1", "Coluna 2"])
        self.assertEqual(len(df), 3)

    def test_ler_xlsx(self):
        c = os.path.join(self.dir, "c.xlsx")
        pd.DataFrame({"Hora": ["6h", "7h", "8h"], "Bosque": [22.0, 22.5, 23.1]}).to_excel(c, index=False)
        df = ler_tabela(c)
        self.assertEqual(df["Bosque"].tolist(), [22.0, 22.5, 23.1])

    # ---------- análise ----------
    def test_media_e_desvio_sugere_barras(self):
        c = self._arquivo("barras.csv", "Tratamento;Massa;DP massa;Altura;DP altura\n"
                                        "Controle;12,3;1,1;30,2;2,0\nN 50;15,8;1,4;35,1;2,4\n")
        a = analisar_arquivos([c])
        self.assertEqual(a.tipo, "planilha")
        self.assertEqual(_ids(a)[0], "barras")
        proj = montar_projeto(a, "barras")
        self.assertEqual(proj.tipo, "barras")
        self.assertEqual(proj.config["rotulo_s1"], "Massa")
        self.assertEqual(proj.config["rotulo_s2"], "DP massa")
        self.assertEqual(proj.dados["Desvio_Estacionamento"].tolist(), [2.0, 2.4])
        self.assertEqual(proj.min_y, 0.0)
        self.assertGreater(proj.max_y, 35.1 + 2.4)
        proj.renderizar()

    def test_duas_colunas_sugere_dispersao(self):
        linhas = "\n".join(f"{x},{30 - 0.2 * x:.2f}" for x in range(20))
        a = analisar_arquivos([self._arquivo("d.csv", "Umidade,Temperatura\n" + linhas)])
        self.assertEqual(_ids(a)[0], "dispersao")
        proj = montar_projeto(a, "dispersao")
        self.assertEqual(proj.config["rotulo_x"], "Umidade")
        self.assertEqual(list(proj.dados.columns), ["Ponto", "X", "Y"])
        proj.renderizar()

    def test_muitas_medidas_sugere_boxplot_e_nao_linhas(self):
        rng = np.random.default_rng(0)
        df = pd.DataFrame({"A": rng.normal(20, 2, 30), "B": rng.normal(23, 3, 30), "C": rng.normal(21, 1, 30)}).round(2)
        c = os.path.join(self.dir, "box.tsv")
        df.to_csv(c, sep="\t", index=False)
        a = analisar_arquivos([c])
        self.assertEqual(_ids(a)[0], "boxplot")
        self.assertNotIn("linhas", _ids(a))  # coluna A fora de ordem não serve de eixo
        montar_projeto(a, "boxplot").renderizar()

    def test_series_no_tempo_sugere_linhas(self):
        texto = "Hora,Bosque,Rua\n" + "\n".join(f"{h}h,{20 + h * 0.5},{22 + h * 0.6}" for h in range(6, 18))
        a = analisar_arquivos([self._arquivo("l.csv", texto)])
        self.assertEqual(_ids(a)[0], "linhas")
        proj = montar_projeto(a, "linhas")
        self.assertEqual(list(proj.dados.columns), ["Hora", "Bosque", "Rua"])
        proj.renderizar()

    def test_difratograma_em_colunas_e_xy(self):
        tt = np.arange(10, 80, 0.02)
        texto = "\n".join(f"{x:.2f};{100 + 50 * np.exp(-((x - 28.5) / 0.1) ** 2):.0f}" for x in tt)
        a = analisar_arquivos([self._arquivo("amostra.csv", texto)])
        self.assertEqual(a.tipo, "drx")
        self.assertEqual(_ids(a), ["drx_grafico", "drx_maud"])
        xy = self._arquivo("amostra.xy", texto.replace(";", " "))
        cif = self._arquivo("fase.cif", drx.fase_exemplo_ceo2().para_cif())
        a = analisar_arquivos([xy, cif])
        self.assertEqual(a.tipo, "drx")
        self.assertEqual(len(a.caminhos), 2)
        self.assertIn("CIF", a.descricao)

    def test_cif_sozinho_e_projeto(self):
        cif = self._arquivo("fase.cif", drx.fase_exemplo_ceo2().para_cif())
        self.assertEqual(analisar_arquivos([cif]).tipo, "cif")
        self.assertEqual(analisar_arquivos([self._arquivo("p.vespera", "{}")]).tipo, "projeto")

    def test_formato_desconhecido_explica(self):
        a = analisar_arquivos([self._arquivo("foto.jpg", "x")])
        self.assertEqual(a.tipo, "desconhecido")
        self.assertFalse(a.acoes)
        self.assertIn(".jpg", a.erro)
        a = analisar_arquivos([self._arquivo("texto.csv", "nome\nAna\nBia\n")])
        self.assertFalse(a.acoes)
        self.assertIn("números", a.erro)

    def test_linha_de_comando(self):
        import contextlib
        import io

        from vespera import cli

        c = self._arquivo("b.csv", "Grupo;Média;DP\nA;12,5;1,1\nB;14,0;2,0\n")
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            self.assertEqual(cli.main(["sugerir", c]), 0)
        self.assertIn("barras", saida.getvalue())
        pdf = os.path.join(self.dir, "fig.pdf")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["sugerir", c, "--acao", "barras", "-o", pdf]), 0)
        self.assertGreater(os.path.getsize(pdf), 1000)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["sugerir", c, "--acao", "pizza", "-o", pdf]), 1)

    def test_nucleo_nao_carrega_qt(self):
        import subprocess

        codigo = ("import sys; import vespera.core.sugestao as s; "
                  "sys.exit(1 if any(m.startswith('PySide6') for m in sys.modules) else 0)")
        raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.assertEqual(subprocess.run([sys.executable, "-c", codigo], cwd=raiz).returncode, 0)


class TestCartaoSugestao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError as exc:
            raise unittest.SkipTest(f"Qt indisponível: {exc}")
        cls.app = QApplication.instance() or QApplication([])

    def test_cartao_mostra_acoes_e_devolve_a_escolhida(self):
        from PySide6.QtWidgets import QPushButton

        from vespera.gui.sugestao_dialog import SugestaoDialog

        with tempfile.TemporaryDirectory() as d:
            c = os.path.join(d, "b.csv")
            with open(c, "w", encoding="utf-8") as f:
                f.write("Grupo;Média;DP\nA;12,5;1,1\nB;14,0;2,0\n")
            dlg = SugestaoDialog(analisar_arquivos([c]))
        cartoes = [b for b in dlg.findChildren(QPushButton) if b.objectName().startswith("cartaoAcao")]
        self.assertEqual(cartoes[0].objectName(), "cartaoAcaoRecomendada")
        self.assertEqual(cartoes[0].accessibleName(), "Barras com média e desvio")
        cartoes[0].click()
        self.assertEqual(dlg.acao_escolhida, "barras")


if __name__ == "__main__":
    unittest.main()
