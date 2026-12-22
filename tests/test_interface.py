"""Testes da janela: barra de atividades, painéis sob demanda e sugestão ao soltar arquivos."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


class TestJanela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError as exc:
            raise unittest.SkipTest(f"Qt indisponível: {exc}")
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from vespera.core.project_manager import ProjectManager
        from vespera.gui.main_window import VesperaMainWindow

        # Nada do banco de projetos nem das preferências reais é lido ou gravado
        self._patches = [
            mock.patch.object(ProjectManager, "ler_banco", lambda self: {"projetos": {}}),
            mock.patch.object(ProjectManager, "gravar_banco", lambda self, *a, **k: None),
            mock.patch.object(VesperaMainWindow, "_obter_projetos_recentes", lambda self: []),
            mock.patch.object(VesperaMainWindow, "closeEvent", lambda self, e: e.accept()),
        ]
        for p in self._patches:
            p.start()
        self.w = VesperaMainWindow()
        self.w.resize(1440, 900)
        self.w.show()
        self.app.processEvents()
        self.w._carregar_preset("Dia 14 de Agosto")
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        for p in self._patches:
            p.stop()

    def test_janela_estreita_abre_sem_propriedades(self):
        self.assertFalse(self.w.sidebar.isVisible())
        self.assertTrue(self.w.moldura_esquerda.isVisible())
        self.assertTrue(self.w.barra_atividades.botao("dados").isChecked())

    def test_icone_ativo_fecha_e_outro_troca_a_secao(self):
        barra = self.w.barra_atividades
        barra.botao("estatistica").click()
        self.assertEqual(self.w.table_widget.tabs.currentIndex(), 1)
        self.assertEqual(self.w.lbl_titulo_painel.text(), "ESTATÍSTICA")
        self.assertFalse(barra.botao("dados").isChecked())
        barra.botao("estatistica").click()
        self.assertFalse(self.w.moldura_esquerda.isVisible())
        self.assertFalse(any(barra.botao(k).isChecked() for k in ("dados", "estatistica")))
        barra.botao("dados").click()
        self.assertTrue(self.w.moldura_esquerda.isVisible())

    def test_clique_no_grafico_abre_propriedades(self):
        self.w._mostrar_contexto("legenda")
        self.assertTrue(self.w.sidebar.isVisible())
        self.assertTrue(self.w.barra_atividades.botao("propriedades").isChecked())

    def test_drx_esconde_secoes_da_tabela(self):
        self.w._alternar_modo("drx")
        self.app.processEvents()
        self.assertTrue(self.w.barra_atividades.botao("estatistica").isHidden())
        self.assertEqual(self.w.lbl_titulo_painel.text(), "DIFRATOGRAMAS")

    def test_planilha_solta_vira_grafico_sugerido(self):
        from vespera.gui import sugestao_dialog

        with tempfile.TemporaryDirectory() as d:
            c = os.path.join(d, "medidas.csv")
            with open(c, "w", encoding="utf-8") as f:
                f.write("Grupo;Média;DP\nA;12,5;1,1\nB;14,0;2,0\n")

            def escolher_recomendada(dlg):
                dlg.acao_escolhida = dlg.analise.acoes[0].id
                return 1

            with mock.patch.object(sugestao_dialog.SugestaoDialog, "exec", escolher_recomendada):
                self.w._sugerir_para_arquivos([c])
        self.assertEqual(self.w.tipo_grafico_atual, "barras")
        self.assertEqual(self.w.txt_nome_projeto.text(), "medidas")
        self.assertEqual(self.w.paginas.currentIndex(), 1)


if __name__ == "__main__":
    unittest.main()
