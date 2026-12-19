"""
Testes da biblioteca (vespera.core: Projeto, renderizar, exportar_figura) e da linha de comando (vespera.cli).
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

import matplotlib

matplotlib.use("Agg")

import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from vespera import cli  # noqa: E402
from vespera.config.presets import PRESETS_BARRAS, PRESETS_BOXPLOT, PRESETS_DISPERSAO, PRESETS_LINHAS  # noqa: E402
from vespera.config.themes import DEFAULT_CONFIG  # noqa: E402
from vespera.core import Projeto, exportar_figura, renderizar  # noqa: E402
from vespera.core.renderizacao import (  # noqa: E402
    TIPOS_GRAFICO,
    config_completa,
    formato_por_extensao,
    hachuras_barras,
)

# Assinatura dos primeiros bytes de cada formato exportado
ASSINATURAS = {
    "png": b"\x89PNG",
    "tif": (b"II*\x00", b"MM\x00*"),
    "pdf": b"%PDF",
    "svg": b"<?xml",
}


def _primeiro_preset(presets: dict) -> dict:
    return next(iter(presets.values()))


def _rodar_cli(argv: list) -> tuple:
    saida, erro = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
        codigo = cli.main(argv)
    return codigo, saida.getvalue(), erro.getvalue()


class TestBibliotecaSemQt(unittest.TestCase):
    def test_nucleo_nao_carrega_o_qt(self):
        # É o que permite usar vespera.core em scripts, em servidores e dentro do QGIS (que usa PyQt)
        codigo = (
            "import sys, matplotlib; matplotlib.use('Agg');"
            "import vespera.core as c; p = c.Projeto('dispersao'); p.renderizar();"
            "c.TIPOS_GRAFICO; c.DEFAULT_CONFIG;"
            "assert not [m for m in sys.modules if m.startswith(('PySide6', 'PyQt'))], 'Qt carregado'"
        )
        raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        r = subprocess.run([sys.executable, "-c", codigo], cwd=raiz, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_importar_vespera_core_e_leve(self):
        raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        codigo = "import sys, vespera.core; assert 'matplotlib' not in sys.modules and 'pandas' not in sys.modules"
        r = subprocess.run([sys.executable, "-c", codigo], cwd=raiz, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class TestProjeto(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _caminho(self, nome: str) -> str:
        return os.path.join(self.tmp.name, nome)

    def test_tipo_desconhecido(self):
        with self.assertRaises(ValueError):
            Projeto("pizza")

    def test_projeto_novo_tem_dados_de_exemplo_e_renderiza(self):
        for tipo in TIPOS_GRAFICO:
            with self.subTest(tipo=tipo):
                proj = Projeto(tipo)
                self.assertGreater(len(proj.dados), 0)
                fig = proj.renderizar()
                self.assertTrue(fig.axes)

    def test_salvar_e_abrir_preserva_dados_e_configuracao(self):
        df = pd.DataFrame({"Ponto": ["A", "B", "C"], "X": [1.0, 2.0, 3.0], "Y": [2.1, 3.9, 6.2]})
        proj = Projeto("dispersao", df, nome="Teste", titulo_grafico="T", min_y=0, max_y=7,
                       config={"exibir_equacao_dispersao": True, "min_x": 0.5, "max_x": 3.5})
        caminho = proj.salvar(self._caminho("teste.vespera"))

        lido = Projeto.abrir(caminho)
        self.assertEqual(lido.tipo, "dispersao")
        self.assertEqual(lido.nome, "Teste")
        self.assertEqual(lido.titulo_grafico, "T")
        self.assertEqual((lido.min_y, lido.max_y), (0.0, 7.0))
        self.assertEqual(list(lido.dados.columns), ["Ponto", "X", "Y"])
        self.assertEqual(lido.dados["Y"].tolist(), [2.1, 3.9, 6.2])
        self.assertTrue(lido.config["exibir_equacao_dispersao"])
        meta = lido.metadados()
        self.assertEqual((meta["min_x"], meta["max_x"]), (0.5, 3.5))

    def test_limites_x_da_dispersao_vem_dos_dados_quando_nao_salvos(self):
        df = pd.DataFrame({"Ponto": ["A", "B"], "X": [30.04, 36.96], "Y": [1.0, 2.0]})
        meta = Projeto("dispersao", df).metadados()
        self.assertEqual((meta["min_x"], meta["max_x"]), (30.0, 37.0))

    def test_boxplot_preserva_ordem_dos_grupos(self):
        df = pd.DataFrame({"Ponto": ["P1", "P2"], "Zeta": [1.0, 2.0], "Alfa": [3.0, 4.0]})
        caminho = Projeto("boxplot", df).salvar(self._caminho("box.vespera"))
        self.assertEqual(list(Projeto.abrir(caminho).dados.columns), ["Ponto", "Zeta", "Alfa"])

    def test_arquivo_invalido(self):
        caminho = self._caminho("ruim.vespera")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write("isto não é json")
        with self.assertRaises(ValueError):
            Projeto.abrir(caminho)
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump({"tipo_grafico": "linhas"}, f)
        with self.assertRaisesRegex(ValueError, "dados"):
            Projeto.abrir(caminho)

    def test_exporta_em_todos_os_formatos(self):
        proj = Projeto("barras")
        for ext, assinatura in ASSINATURAS.items():
            with self.subTest(formato=ext):
                caminho = proj.exportar(self._caminho(f"fig.{ext}"), dpi=50 if ext in ("png", "tif") else None)
                with open(caminho, "rb") as f:
                    self.assertTrue(f.read(8).startswith(assinatura))

    def test_formato_nao_suportado(self):
        with self.assertRaisesRegex(ValueError, "não suportado"):
            formato_por_extensao("figura.jpg")

    def test_modelos_prontos_renderizam_pela_api(self):
        for tipo, presets in (("linhas", PRESETS_LINHAS), ("barras", PRESETS_BARRAS),
                              ("dispersao", PRESETS_DISPERSAO), ("boxplot", PRESETS_BOXPLOT)):
            for nome, p in presets.items():
                with self.subTest(modelo=nome):
                    fig = renderizar(tipo, p["df"], config_completa(p.get("config", {})), {
                        "titulo_grafico": p.get("titulo_grafico", ""), "rotulo_x": "x", "rotulo_y": "y",
                        "min_y": p.get("min_y", 0), "max_y": p.get("max_y", 1),
                    })
                    self.assertTrue(fig.axes)
                    exportar_figura(fig, self._caminho("m.svg"))


class TestConfiguracao(unittest.TestCase):
    def test_config_completa_parte_do_padrao(self):
        cfg = config_completa({"tamanho_fonte": 14})
        self.assertEqual(cfg["tamanho_fonte"], 14)
        for chave in DEFAULT_CONFIG:
            self.assertIn(chave, cfg)

    def test_padrao_tem_opcoes_do_boxplot(self):
        for chave in ("largura_box", "mostrar_medias", "mostrar_outliers", "mostrar_pontos_jitter"):
            self.assertIn(chave, DEFAULT_CONFIG)

    def test_hachuras_aceitam_nome_da_lista_e_codigo(self):
        cfg = config_completa({"opcao_paleta_barras": "Personalizada", "hachura_bosque": "//",
                               "hachura_estacionamento": "Cruzado / Xadrez (xx)"})
        hachuras = hachuras_barras(cfg)
        self.assertEqual(hachuras["Bosque"], "//")
        self.assertEqual(hachuras["Estacionamento"], "xx")
        self.assertIsNone(hachuras["Desvio_Bosque"])  # "Nenhum (Sólido)" no padrão


class TestVersaoDoPacote(unittest.TestCase):
    def test_pyproject_acompanha_version_json(self):
        import re

        raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(raiz, "version.json"), encoding="utf-8") as f:
            versao = json.load(f)["version"]  # SemVer: 1.2.0-dev.1
        with open(os.path.join(raiz, "pyproject.toml"), encoding="utf-8") as f:
            pyproject = re.search(r'^version = "([^"]+)"', f.read(), re.M).group(1)
        pep440 = re.sub(r"-(dev|alpha|beta|rc)\.?(\d+)", lambda m: f".{m.group(1)}{m.group(2)}", versao)
        pep440 = pep440.replace(".alpha", "a").replace(".beta", "b").replace(".rc", "rc")
        self.assertEqual(pyproject, pep440)


class TestLinhaDeComando(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.proj_a = Projeto("linhas").salvar(os.path.join(self.tmp.name, "a.vespera"))
        self.proj_b = Projeto("dispersao").salvar(os.path.join(self.tmp.name, "b.json"))

    def test_render_com_saida(self):
        destino = os.path.join(self.tmp.name, "fig.png")
        codigo, saida, _ = _rodar_cli(["render", self.proj_a, "-o", destino, "--dpi", "40"])
        self.assertEqual(codigo, 0)
        self.assertIn("fig.png", saida)
        with open(destino, "rb") as f:
            self.assertEqual(f.read(4), b"\x89PNG")

    def test_render_em_lote_com_curinga_e_pasta(self):
        pasta = os.path.join(self.tmp.name, "figuras")
        padrao = os.path.join(self.tmp.name, "*.vespera")
        codigo, _, _ = _rodar_cli(["render", padrao, self.proj_b, "--formato", "svg", "--pasta", pasta])
        self.assertEqual(codigo, 0)
        self.assertEqual(sorted(os.listdir(pasta)), ["a.svg", "b.svg"])

    def test_render_saida_unica_com_varios_projetos(self):
        codigo, _, erro = _rodar_cli(["render", self.proj_a, self.proj_b, "-o", "x.pdf"])
        self.assertEqual(codigo, 2)
        self.assertIn("-o", erro)

    def test_render_arquivo_inexistente(self):
        codigo, _, erro = _rodar_cli(["render", os.path.join(self.tmp.name, "nada.vespera")])
        self.assertEqual(codigo, 1)
        self.assertIn("ERRO", erro)

    def test_info_json(self):
        codigo, saida, _ = _rodar_cli(["info", self.proj_b, "--json"])
        self.assertEqual(codigo, 0)
        resumo = json.loads(saida)
        self.assertEqual(resumo["tipo"], "dispersao")
        self.assertEqual(resumo["series"], ["X", "Y"])

    def test_versao(self):
        codigo, saida, _ = _rodar_cli(["versao"])
        self.assertEqual(codigo, 0)
        self.assertTrue(saida.startswith("Vespera Sci "))

    def test_sem_comando_abre_o_aplicativo_com_o_arquivo(self):
        chamado = {}
        import vespera.gui.app as app

        original = app.executar
        app.executar = lambda arquivo=None: chamado.setdefault("arquivo", arquivo) and 0
        try:
            cli.main([self.proj_a])
        finally:
            app.executar = original
        self.assertEqual(chamado["arquivo"], self.proj_a)

    def test_dois_arquivos_sem_comando(self):
        codigo, _, erro = _rodar_cli([self.proj_a, self.proj_b])
        self.assertEqual(codigo, 2)
        self.assertIn("Uso", erro)


if __name__ == "__main__":
    unittest.main()
