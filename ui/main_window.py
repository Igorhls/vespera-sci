"""
Janela Principal (QMainWindow) do Vespera Sci Desktop.
Repaginação visual completa: ícones vetoriais SVG nítidos, logotipo oficial Vespera Alpha,
eliminação total de emojis e barras responsivas sem cortes horizontais.
"""

import json
import logging
import os
import threading
from datetime import datetime

import numpy as np
import pandas as pd
from PySide6.QtCore import QSettings, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.presets import PRESETS_BARRAS, PRESETS_BOXPLOT, PRESETS_DISPERSAO, PRESETS_LINHAS
from config.themes import DEFAULT_CONFIG
from core.plot_engine import (
    MODO_DESVIO_ERRO,
    renderizar_grafico_barras,
    renderizar_grafico_boxplot,
    renderizar_grafico_dispersao,
    renderizar_grafico_linhas,
)
from core.paths import diretorio_recursos
from core.project_manager import ProjectManager
from core.updater import ler_versao_local
from ui.data_table_widget import DataTableWidget
from ui.icons import get_icon
from ui.plot_canvas_widget import PlotCanvasWidget
from ui.home_widget import TelaInicial
from ui.sidebar_controls import ColorButton, SidebarControlsWidget
from ui.styles import ACCENT, ICONE_NEUTRO, THEME_DARK, THEME_LIGHT, build_palette, build_qss

logger = logging.getLogger(__name__)


class VesperaMainWindow(QMainWindow):
    """Janela principal do estúdio científico Vespera Sci."""


    # Resultado da verificação de atualização feita em outra thread (entregue na thread da interface)
    _resultadoAtualizacao = Signal(dict)

    def __init__(self):
        super().__init__()
        self.info_versao = ler_versao_local()
        self.setWindowTitle(f"Vespera Sci {self._rotulo_versao()} — Estúdio Científico de Dados e Gráficos")
        self.resize(1760, 920)
        # O gráfico se adapta ao espaço disponível, então notebooks (1280x720 / 1366x768) são suportados
        self.setMinimumSize(1200, 660)

        # Ícone oficial da janela e da barra de tarefas
        icon_path = os.path.join(diretorio_recursos(), "assets", "app_icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.project_manager = ProjectManager()
        self.banco_projetos = self.project_manager.ler_banco()

        self.tipo_grafico_atual = "linhas"
        self.nome_projeto_atual = "Dia 14 de agosto"
        self.caminho_arquivo_atual = None
        self.cfg_atual = DEFAULT_CONFIG.copy()
        self.settings = QSettings("VesperaSci", "VesperaSci")
        self.tema_atual = str(self.settings.value("theme", "light"))
        saved_geom = self.settings.value("geometry")
        if saved_geom:
            self.restoreGeometry(saved_geom)

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(75)
        self._debounce_timer.timeout.connect(self._executar_atualizacao_grafico)

        self._apply_theme()
        self._build_menu()
        self._build_ui()
        self._atualizar_botao_tema()
        self._inicializar_sessao()
        self._mostrar_inicio()
        QTimer.singleShot(4000, self._verificar_atualizacao_em_segundo_plano)

    def _rotulo_versao(self) -> str:
        versao = self.info_versao.get("version", "")
        status = self.info_versao.get("status", "")
        return f"v{versao}" + (f" ({status})" if status else "")

    
    def closeEvent(self, event):
        try:
            self.settings.setValue("geometry", self.saveGeometry())
            self.settings.setValue("theme", self.tema_atual)
            self.settings.setValue("splitter_3_paineis", self.splitter.saveState())
        except Exception:
            logger.exception("Falha ao salvar preferências da janela")
        super().closeEvent(event)

    def _apply_theme(self):
        tema = THEME_DARK if self.tema_atual == "dark" else THEME_LIGHT
        QApplication.instance().setPalette(build_palette(tema))
        self.setStyleSheet(build_qss(tema))

    def _alternar_tema(self):
        self.tema_atual = "dark" if self.tema_atual == "light" else "light"
        self._apply_theme()
        self._atualizar_botao_tema()

    def _atualizar_botao_tema(self):
        if self.tema_atual == "dark":
            self.btn_toggle_theme.setIcon(get_icon("sun", color="#fbbf24", size=17))
            self.btn_toggle_theme.setToolTip("Ativar modo claro")
        else:
            self.btn_toggle_theme.setIcon(get_icon("moon", color=ICONE_NEUTRO, size=17))
            self.btn_toggle_theme.setToolTip("Ativar modo escuro")

    @staticmethod
    def _permitir_paineis_estreitos(*paineis):
        """Combos e campos numéricos reservam a largura do maior item/valor possível (nomes longos de
        modelos, faixas de ±1.000.000), o que impedia os painéis laterais de ficarem estreitos.
        Aqui eles passam a encolher; a lista do combo continua mostrando o texto completo."""
        for painel in paineis:
            for combo in painel.findChildren(QComboBox):
                combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                combo.setMinimumContentsLength(6)
                combo.setMinimumWidth(72)  # o Qt mantém em cache a largura mínima antiga do combo
                # Sem isso o QFormLayout usa a largura "preferida" (a do item mais longo) como mínimo
                combo.setSizePolicy(QSizePolicy.Ignored, combo.sizePolicy().verticalPolicy())
                combo.view().setMinimumWidth(combo.view().sizeHintForColumn(0) + 24)
            # Botões de cor mostram o nome da série; podem encurtá-lo (a bolinha de cor continua visível)
            for botao in painel.findChildren(ColorButton):
                botao.setSizePolicy(QSizePolicy.Ignored, botao.sizePolicy().verticalPolicy())
                botao.setMinimumWidth(56)
            for campo in painel.findChildren(QAbstractSpinBox):
                campo.setMinimumWidth(64)
            # Títulos e explicações longas quebram linha em vez de alargar o painel
            for rotulo in painel.findChildren(QLabel):
                if len(rotulo.text()) > 40:
                    rotulo.setWordWrap(True)
            # Grupos e abas seguem a largura do painel em vez da "preferida" (soma dos textos mais longos)
            for caixa in painel.findChildren(QGroupBox) + painel.findChildren(QTabWidget):
                caixa.setSizePolicy(QSizePolicy.Ignored, caixa.sizePolicy().verticalPolicy())
            # Cada item de layout guarda em cache o tamanho antigo do seu widget; updateGeometry() o
            # descarta e propaga o novo mínimo até o painel
            for widget in painel.findChildren(QWidget):
                widget.updateGeometry()
            painel.updateGeometry()

    @staticmethod
    def _separador_vertical():
        sep = QFrame()
        sep.setObjectName("separadorBarra")
        sep.setFixedSize(1, 24)
        return sep

    def _construir_menu_projetos(self) -> QMenu:
        menu = QMenu(self)

        def _acao(texto, icone, slot, atalho=None):
            act = QAction(get_icon(icone, size=15), texto, self)
            if atalho:
                act.setShortcut(atalho)
                act.setShortcutVisibleInContextMenu(True)
            act.triggered.connect(slot)
            menu.addAction(act)
            return act

        _acao("Novo projeto em branco", "plus", self._novo_projeto_em_branco, QKeySequence.New)
        _acao("Abrir arquivo de projeto...", "folder", self._abrir_arquivo_projeto, QKeySequence.Open)
        _acao("Modelos prontos...", "wand", self._abrir_galeria_modelos)
        menu.addSeparator()
        _acao("Salvar como...", "save", self._salvar_projeto_como, QKeySequence("Ctrl+Shift+S"))
        menu.addSeparator()
        self.menu_projetos_salvos = menu.addMenu(get_icon("briefcase", size=15), "Projetos salvos")
        menu.addSeparator()
        act_excluir = _acao("Remover projeto atual da lista de salvos...", "trash", self._excluir_projeto_atual)
        act_excluir.setIcon(get_icon("trash", color="#dc2626", size=15))
        return menu

    def _alternar_submenu(self):
        visivel = not self.sidebar.isVisible()
        self.sidebar.setVisible(visivel)
        self.btn_toggle_submenu.setChecked(visivel)

    # -----------------------------------------------------------------------
    # Tela inicial e editor
    # -----------------------------------------------------------------------
    def _ao_carregar_projeto(self):
        """Chamado sempre que um projeto/modelo/planilha é carregado: atualiza o seletor e abre o editor."""
        self._atualizar_botoes_modo()
        self._mostrar_editor()

    def _mostrar_editor(self):
        if not hasattr(self, "paginas"):
            return
        self.paginas.setCurrentIndex(1)
        for item in self._itens_so_editor:
            item.setVisible(True)
        self.lbl_pagina_inicio.setVisible(False)

    def _mostrar_inicio(self):
        self.tela_inicial.definir_continuar(self.txt_nome_projeto.text().strip())
        self.tela_inicial.definir_recentes(self._recentes_para_inicio())
        self.paginas.setCurrentIndex(0)
        for item in self._itens_so_editor:
            item.setVisible(False)
        self.lbl_pagina_inicio.setVisible(True)

    def _recentes_para_inicio(self, limite: int = 6):
        """Projetos salvos, do atualizado mais recentemente para o mais antigo."""
        nomes_tipo = {"linhas": "Linhas", "barras": "Barras", "dispersao": "Dispersão", "boxplot": "Boxplot"}

        def _data(p):
            try:
                return datetime.strptime(p.get("atualizado_em", ""), "%d/%m/%Y às %H:%M:%S")
            except ValueError:
                return datetime.min

        projetos = self.banco_projetos.get("projetos", {})
        ordenados = sorted(projetos.items(), key=lambda par: _data(par[1]), reverse=True)[:limite]
        recentes = []
        for nome, p in ordenados:
            data = _data(p)
            quando = data.strftime("%d/%m/%Y") if data != datetime.min else "sem data"
            recentes.append((nome, f"{nomes_tipo.get(p.get('tipo_grafico'), 'Linhas')} · salvo em {quando}"))
        return recentes

    def _novo_grafico_do_tipo(self, tipo: str):
        """Cartões da tela inicial: projeto em branco do tipo escolhido."""
        modelos_em_branco = {
            "barras": "Criar Novo — Barras (Média e Desvio)",
            "dispersao": "Criar Novo — Dispersão (X vs Y)",
            "boxplot": "Criar Novo — Boxplot (Distribuição)",
        }
        if tipo in modelos_em_branco:
            self._carregar_preset(modelos_em_branco[tipo])
        else:
            self._novo_projeto_em_branco()
        self._mostrar_editor()

    # -----------------------------------------------------------------------
    # Atualização verificada em segundo plano (sem travar a janela)
    # -----------------------------------------------------------------------
    def _verificar_atualizacao_em_segundo_plano(self):
        canal = str(self.settings.value("update_channel", "stable"))
        if canal not in ("stable", "dev"):
            canal = "stable"

        def _tarefa():
            try:
                from core.updater import verificar_atualizacao_github

                resultado = verificar_atualizacao_github(canal=canal, timeout=8)
            except Exception:
                logger.debug("Verificação de atualização em segundo plano falhou", exc_info=True)
                return
            self._resultadoAtualizacao.emit(resultado)

        # Thread "daemon": se o app fechar no meio da consulta, ela não segura a saída
        threading.Thread(target=_tarefa, name="verificar-atualizacao", daemon=True).start()

    def _on_resultado_atualizacao(self, resultado: dict):
        if not resultado.get("tem_atualizacao"):
            return
        versao = resultado.get("versao_remota") or resultado.get("sha_remoto") or ""
        texto = f"Nova versão disponível{f' ({versao})' if versao else ''}. Veja as novidades e atualize quando quiser."
        self.tela_inicial.mostrar_aviso_atualizacao(texto)
        self.status_bar.showMessage(texto, 15000)
        self.btn_check_update.setIcon(get_icon("refresh", color=ACCENT, size=17))
        self.btn_check_update.setToolTip("Nova versão disponível — clique para ver")

    def _mostrar_contexto(self, tipo: str):
        """Clique no gráfico: abre o painel de propriedades já nas opções do elemento clicado."""
        if not self.sidebar.isVisible():
            self._alternar_submenu()
        self.sidebar.mostrar_contexto(tipo)

    def _alternar_tabela(self):
        visivel = not self.table_widget.isVisible()
        self.table_widget.setVisible(visivel)
        self.btn_toggle_table.setChecked(visivel)

    def _alternar_grafico(self):
        # A figura é a área central e fica sempre visível; Ctrl+G apenas a devolve ao foco
        self.plot_widget.setVisible(True)
        self.plot_widget.canvas.setFocus()

    def _build_menu(self):
        menubar = self.menuBar()

        menu_arq = menubar.addMenu("&Arquivo")

        act_novo = QAction("Novo Projeto", self)
        act_novo.setIcon(get_icon("plus", size=16))
        act_novo.setShortcut(QKeySequence.New)
        act_novo.triggered.connect(self._novo_projeto_em_branco)
        menu_arq.addAction(act_novo)

        act_abrir = QAction("Abrir Projeto (.vespera / .json)...", self)
        act_abrir.setIcon(get_icon("folder", size=16))
        act_abrir.setShortcut(QKeySequence.Open)
        act_abrir.triggered.connect(self._abrir_arquivo_projeto)
        menu_arq.addAction(act_abrir)

        self.menu_recentes = menu_arq.addMenu("Projetos Recentes")
        self._atualizar_menu_recentes()

        act_salvar = QAction("Salvar Projeto", self)
        act_salvar.setIcon(get_icon("save", size=16))
        act_salvar.setShortcut(QKeySequence.Save)
        act_salvar.triggered.connect(self._salvar_projeto)
        menu_arq.addAction(act_salvar)

        act_salvar_como = QAction("Salvar Projeto Como...", self)
        act_salvar_como.setIcon(get_icon("save", size=16))
        act_salvar_como.setShortcut(QKeySequence("Ctrl+Shift+S"))
        act_salvar_como.triggered.connect(self._salvar_projeto_como)
        menu_arq.addAction(act_salvar_como)

        menu_arq.addSeparator()

        act_galeria = QAction("Galeria de Modelos Prontos...", self)
        act_galeria.setIcon(get_icon("wand", size=16))
        act_galeria.triggered.connect(self._abrir_galeria_modelos)
        menu_arq.addAction(act_galeria)

        act_imp_xlsx = QAction("Importar Planilha (.xlsx / .csv)...", self)
        act_imp_xlsx.setIcon(get_icon("file-spreadsheet", size=16))
        act_imp_xlsx.triggered.connect(self._importar_planilha)
        menu_arq.addAction(act_imp_xlsx)

        act_exp_xlsx = QAction("Exportar Planilha Excel com Gráfico...", self)
        act_exp_xlsx.setIcon(get_icon("file-spreadsheet", size=16))
        act_exp_xlsx.triggered.connect(lambda: self.plot_widget._solicitar_exportacao_excel() if hasattr(self, "plot_widget") else None)
        menu_arq.addAction(act_exp_xlsx)

        act_exp_svg = QAction("Exportar Gráfico em SVG Vetorial...", self)
        act_exp_svg.setIcon(get_icon("download", size=16))
        act_exp_svg.triggered.connect(lambda: self.plot_widget._exportar_svg() if hasattr(self, "plot_widget") else None)
        menu_arq.addAction(act_exp_svg)

        menu_arq.addSeparator()

        act_sair = QAction("Sair", self)
        act_sair.setShortcut(QKeySequence.Quit)
        act_sair.triggered.connect(self.close)
        menu_arq.addAction(act_sair)

        menu_exibir = menubar.addMenu("&Exibir")
        act_tema = QAction("Alternar Tema Claro / Escuro", self)
        act_tema.setIcon(get_icon("moon", size=16))
        act_tema.triggered.connect(self._alternar_tema)
        menu_exibir.addAction(act_tema)

        menu_exibir.addSeparator()

        act_sub = QAction("Painel de Propriedades do Gráfico", self)
        act_sub.setIcon(get_icon("sliders", size=16))
        act_sub.setShortcut(QKeySequence("Ctrl+E"))
        act_sub.triggered.connect(self._alternar_submenu)
        menu_exibir.addAction(act_sub)

        act_table = QAction("Painel de Dados", self)
        act_table.setIcon(get_icon("table", size=16))
        act_table.setShortcut(QKeySequence("Ctrl+T"))
        act_table.triggered.connect(self._alternar_tabela)
        menu_exibir.addAction(act_table)

        act_plot = QAction("Focar no Gráfico", self)
        act_plot.setIcon(get_icon("chart-line", size=16))
        act_plot.setShortcut(QKeySequence("Ctrl+G"))
        act_plot.triggered.connect(self._alternar_grafico)
        menu_exibir.addAction(act_plot)

        menu_ajuda = menubar.addMenu("A&juda")
        act_update = QAction("Verificar Atualizações no GitHub...", self)
        act_update.setIcon(get_icon("github", size=16))
        act_update.triggered.connect(self._acionar_verificacao_atualizacao)
        menu_ajuda.addAction(act_update)

        act_sobre = QAction("Sobre o Vespera Sci", self)
        act_sobre.setIcon(get_icon("app-icon", size=16))
        act_sobre.triggered.connect(self._mostrar_sobre)
        menu_ajuda.addAction(act_sobre)

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Os três painéis são criados antes da barra superior, que usa o menu de exportação do gráfico
        self.table_widget = DataTableWidget()
        self.plot_widget = PlotCanvasWidget()
        self.sidebar = SidebarControlsWidget()

        # -------------------------------------------------------------------
        # 1. Barra superior: Marca / Projeto | Tipo de gráfico | Painéis, Salvar, Exportar, Tema
        # -------------------------------------------------------------------
        header_frame = QFrame()
        header_frame.setObjectName("headerBar")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(14, 8, 14, 8)
        header_layout.setSpacing(8)

        icon_path = os.path.join(diretorio_recursos(), "assets", "app_icon.png")
        if os.path.exists(icon_path):
            lbl_logo = QLabel()
            pix = QPixmap(icon_path).scaled(22, 22, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            lbl_logo.setPixmap(pix)
            header_layout.addWidget(lbl_logo)

        status_versao = (self.info_versao.get("status") or "").upper()
        selo = (
            f" <span style='background-color: {ACCENT}; color: white; font-size: 10px; font-weight: 700; "
            f"padding: 2px 6px; border-radius: 4px;'>{status_versao}</span>"
            if status_versao
            else ""
        )
        # A marca leva de volta à tela inicial
        self.btn_marca = QPushButton("Vespera Sci")
        self.btn_marca.setObjectName("btnMarca")
        self.btn_marca.setCursor(Qt.PointingHandCursor)
        self.btn_marca.setToolTip(f"Tela inicial · versão {self.info_versao.get('version', '')}")
        self.btn_marca.clicked.connect(self._mostrar_inicio)
        header_layout.addWidget(self.btn_marca)
        if selo:
            lbl_selo = QLabel(selo)
            header_layout.addWidget(lbl_selo)

        lbl_barra = QLabel("/")
        lbl_barra.setObjectName("textoSuave")
        header_layout.addWidget(lbl_barra)
        self.lbl_pagina_inicio = QLabel("Início")
        self.lbl_pagina_inicio.setObjectName("textoPagina")
        header_layout.addWidget(self.lbl_pagina_inicio)

        # Projeto: nome editável direto na barra + menu com as demais ações
        self.txt_nome_projeto = QLineEdit()
        self.txt_nome_projeto.setObjectName("campoProjeto")
        self.txt_nome_projeto.setPlaceholderText("Nome do projeto...")
        self.txt_nome_projeto.setToolTip("Nome do projeto atual (clique para renomear)")
        self.txt_nome_projeto.setMinimumWidth(140)
        self.txt_nome_projeto.setMaximumWidth(260)
        header_layout.addWidget(self.txt_nome_projeto, stretch=1)

        self.btn_projetos = QPushButton("▾")
        self.btn_projetos.setIcon(get_icon("folder", color=ICONE_NEUTRO, size=16))
        self.btn_projetos.setObjectName("btnIconMenu")
        self.btn_projetos.setToolTip("Projetos: novo, abrir, modelos prontos, projetos salvos")
        self.btn_projetos.setAccessibleName("Projetos")
        self.btn_projetos.setCursor(Qt.PointingHandCursor)
        self.btn_projetos.setMenu(self._construir_menu_projetos())
        header_layout.addWidget(self.btn_projetos)

        header_layout.addSpacing(12)

        # Seletor do tipo de gráfico: segmentado sobre um trilho
        trilho = QFrame()
        trilho.setObjectName("segmentTrack")
        trilho_layout = QHBoxLayout(trilho)
        trilho_layout.setContentsMargins(3, 3, 3, 3)
        trilho_layout.setSpacing(2)

        def _botao_modo(texto, icone, dica, modo):
            btn = QPushButton(texto)
            btn.setIcon(get_icon(icone, color=ICONE_NEUTRO, size=16))
            btn.setProperty("icone_modo", icone)
            btn.setObjectName("btnSegment")
            btn.setToolTip(dica)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda: self._alternar_modo(modo))
            trilho_layout.addWidget(btn)
            return btn

        self.btn_modo_linhas = _botao_modo("Linhas", "chart-line", "Séries ao longo dos pontos P1–Pn", "linhas")
        self.btn_modo_barras = _botao_modo("Barras", "chart-bar", "Barras agrupadas com média e desvio padrão", "barras")
        self.btn_modo_dispersao = _botao_modo("Dispersão", "chart-scatter", "Dispersão X × Y com regressão linear e R²", "dispersao")
        self.btn_modo_boxplot = _botao_modo("Boxplot", "box-plot", "Distribuição: mediana, quartis e outliers", "boxplot")
        header_layout.addWidget(trilho)

        header_layout.addStretch()

        def _botao_icone(icone, dica, acao, checavel=False, cor=ICONE_NEUTRO):
            btn = QPushButton()
            btn.setIcon(get_icon(icone, color=cor, size=17))
            btn.setObjectName("btnIcon")
            btn.setToolTip(dica)
            btn.setAccessibleName(dica)
            btn.setCursor(Qt.PointingHandCursor)
            if checavel:
                btn.setCheckable(True)
                btn.setChecked(True)
            btn.clicked.connect(acao)
            header_layout.addWidget(btn)
            return btn

        # Painéis laterais (o gráfico, no centro, fica sempre visível)
        self.btn_toggle_table = _botao_icone("table", "Mostrar/ocultar o painel de dados (Ctrl+T)", self._alternar_tabela, True)
        self.btn_toggle_submenu = _botao_icone(
            "sliders", "Mostrar/ocultar o painel de propriedades (Ctrl+E)", self._alternar_submenu, True
        )
        sep_paineis = self._separador_vertical()
        header_layout.addWidget(sep_paineis)
        self.btn_toggle_theme = _botao_icone("moon", "Ativar modo escuro", self._alternar_tema)
        self.btn_check_update = _botao_icone("refresh", "Verificar atualizações", self._acionar_verificacao_atualizacao)
        sep_acoes = self._separador_vertical()
        header_layout.addWidget(sep_acoes)
        self._separadores_editor = [sep_paineis, sep_acoes]

        self.btn_salvar_proj = QPushButton("Salvar")
        self.btn_salvar_proj.setIcon(get_icon("save", color=ICONE_NEUTRO, size=15))
        self.btn_salvar_proj.setToolTip("Salvar projeto atual (Ctrl+S)")
        self.btn_salvar_proj.setCursor(Qt.PointingHandCursor)
        self.btn_salvar_proj.clicked.connect(self._salvar_projeto)
        header_layout.addWidget(self.btn_salvar_proj)

        # Exportar: um só botão com todos os formatos (antes eram quatro botões sob o gráfico)
        self.btn_exportar = QPushButton("Exportar  ▾")
        self.btn_exportar.setIcon(get_icon("download", color="#ffffff", size=15))
        self.btn_exportar.setObjectName("btnPrimary")
        self.btn_exportar.setToolTip("Exportar a figura (PDF, SVG, PNG, TIFF) ou a planilha Excel")
        self.btn_exportar.setCursor(Qt.PointingHandCursor)
        self.btn_exportar.setMenu(self.plot_widget.criar_menu_exportacao(self))
        header_layout.addWidget(self.btn_exportar)

        root_layout.addWidget(header_frame)

        # -------------------------------------------------------------------
        # 2. Três áreas: Dados (esquerda) | Figura (centro) | Propriedades (direita)
        # -------------------------------------------------------------------
        self.table_widget.setObjectName("painelEsquerdo")
        self.table_widget.setAttribute(Qt.WA_StyledBackground, True)
        self.table_widget.setMinimumWidth(300)
        self.sidebar.setObjectName("painelDireito")

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)
        self.splitter.addWidget(self.table_widget)
        self.splitter.addWidget(self.plot_widget)
        self.splitter.addWidget(self.sidebar)
        self.splitter.setCollapsible(0, True)
        self.splitter.setCollapsible(1, False)
        self.splitter.setCollapsible(2, True)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        # Proporção inicial: painéis laterais estreitos, figura com o resto
        self.splitter.setSizes([440, 640, 360])
        estado = self.settings.value("splitter_3_paineis")
        if estado is not None:
            self.splitter.restoreState(estado)

        # Páginas: tela inicial e editor (as duas compartilham a barra superior)
        self.tela_inicial = TelaInicial()
        self.paginas = QStackedWidget()
        self.paginas.addWidget(self.tela_inicial)
        self.paginas.addWidget(self.splitter)
        root_layout.addWidget(self.paginas, stretch=1)

        # Itens da barra superior que só fazem sentido com um gráfico aberto
        self._itens_so_editor = [
            self.txt_nome_projeto, trilho, self.btn_toggle_table, self.btn_toggle_submenu,
            self.btn_salvar_proj, self.btn_exportar, *self._separadores_editor,
        ]
        self._permitir_paineis_estreitos(self.table_widget, self.sidebar)

        # Barra de status inferior
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # Conexão de sinais
        self.sidebar.configChanged.connect(self._on_sidebar_config_changed)
        self.sidebar.modeChangeRequested.connect(self._alternar_modo)
        self.sidebar.presetSelected.connect(self._carregar_preset)
        self.sidebar.importSpreadsheetRequested.connect(self._importar_planilha)
        self.sidebar.importProjectFileRequested.connect(self._importar_arquivo_projeto)
        self.sidebar.hideRequested.connect(self._alternar_submenu)

        self.table_widget.dataOrMetaChanged.connect(self._on_table_meta_changed)
        self.table_widget.hideRequested.connect(self._alternar_tabela)

        self.plot_widget.seriesVisibilityChanged.connect(self.atualizar_grafico)
        self.plot_widget.exportExcelRequested.connect(self._exportar_planilha_excel)
        self.plot_widget.elementoSelecionado.connect(self._mostrar_contexto)

        self.tela_inicial.novoGrafico.connect(self._novo_grafico_do_tipo)
        self.tela_inicial.abrirProjetoSalvo.connect(self._carregar_projeto_salvo)
        self.tela_inicial.continuarEdicao.connect(self._mostrar_editor)
        self.tela_inicial.abrirArquivo.connect(self._abrir_arquivo_projeto)
        self.tela_inicial.abrirModelos.connect(self._abrir_galeria_modelos)
        self.tela_inicial.importarPlanilha.connect(self._importar_planilha)
        self.tela_inicial.verNovidades.connect(self._acionar_verificacao_atualizacao)
        self._resultadoAtualizacao.connect(self._on_resultado_atualizacao)

    def _inicializar_sessao(self):
        self._atualizar_combo_projetos()
        ultimo = self.banco_projetos.get("ultimo_projeto_ativo")
        projetos_dict = self.banco_projetos.get("projetos", {})
        if ultimo and ultimo in projetos_dict:
            self._aplicar_projeto_dict(projetos_dict[ultimo])
            self.status_bar.showMessage(f"Projeto '{ultimo}' restaurado.")
        elif projetos_dict:
            primeiro = list(projetos_dict.keys())[0]
            self._aplicar_projeto_dict(projetos_dict[primeiro])
            self.status_bar.showMessage(f"Projeto '{primeiro}' restaurado.")
        else:
            self._novo_projeto_em_branco()
            self.status_bar.showMessage("Pronto. Digite os dados na matriz ou escolha um Modelo Pronto.")

    def _atualizar_botoes_modo(self):
        self.btn_modo_linhas.setObjectName("btnSegmentActive" if self.tipo_grafico_atual == "linhas" else "btnSegment")
        self.btn_modo_barras.setObjectName("btnSegmentActive" if self.tipo_grafico_atual == "barras" else "btnSegment")
        self.btn_modo_dispersao.setObjectName("btnSegmentActive" if self.tipo_grafico_atual == "dispersao" else "btnSegment")
        self.btn_modo_boxplot.setObjectName("btnSegmentActive" if self.tipo_grafico_atual == "boxplot" else "btnSegment")
        for btn in (self.btn_modo_linhas, self.btn_modo_barras, self.btn_modo_dispersao, self.btn_modo_boxplot):
            # Opção ativa com ícone no azul de destaque; as demais em cinza neutro
            cor = ACCENT if btn.objectName() == "btnSegmentActive" else ICONE_NEUTRO
            btn.setIcon(get_icon(btn.property("icone_modo"), color=cor, size=16))
            self.style().unpolish(btn)
            self.style().polish(btn)

    def _alternar_modo(self, novo_modo: str):
        if novo_modo == self.tipo_grafico_atual:
            return
        if novo_modo == "barras":
            self._carregar_preset("Ta (°C) — Média e Desvio Padrão (Modelo OriginLab da Pesquisa)")
        elif novo_modo == "dispersao":
            self._carregar_preset("BOSQUE — URA x Ta (Regressão R² = 0,334)")
        elif novo_modo == "boxplot":
            self._carregar_preset("Distribuição Térmica — Bosque vs. Estacionamento")
        else:
            self._carregar_preset("Dia 14 de Agosto")

    def _carregar_preset(self, nome_preset: str):
        cfg = self.sidebar.obter_config()
        cfg.update(self.plot_widget.obter_estado_series())

        if nome_preset in PRESETS_BARRAS:
            p = PRESETS_BARRAS[nome_preset]
            self.tipo_grafico_atual = "barras"
            self.nome_projeto_atual = p.get("nome_projeto", "TA - Média e Desvio Padrão")
            cfg["rotulo_x"] = p["rotulo_x"]
            cfg["rotulo_y"] = p["rotulo_y"]
            cfg["rotulo_s1"] = p.get("rotulo_s1", "Bosque")
            cfg["rotulo_s2"] = p.get("rotulo_s2", "Desvio/p (Bosque)")
            cfg["rotulo_s3"] = p.get("rotulo_s3", "Estacionamento")
            cfg["rotulo_s4"] = p.get("rotulo_s4", "Desvio/p (Estacionamento)")
            cfg["opcao_fonte"] = "Arial (Científico Internacional)"
            cfg["direcao_ticks"] = "Para fora (out)"
            cfg["ticks_topo"] = False
            cfg["ticks_dir"] = False
            if "config" in p:
                cfg.update(p["config"])
            df_alvo = p["df"].copy()
            titulo_dia = p["titulo_dia"]
            titulo_grafico = p["titulo_grafico"]
            min_y, max_y = p["min_y"], p["max_y"]

        elif nome_preset in PRESETS_LINHAS:
            p = PRESETS_LINHAS[nome_preset]
            self.tipo_grafico_atual = "linhas"
            self.nome_projeto_atual = p["titulo_dia"]
            cfg["rotulo_x"] = "Pontos"
            cfg["rotulo_y"] = "Temperatura do ar (°C)"
            cfg["direcao_ticks"] = "Para dentro (in)"
            cfg["ticks_topo"] = True
            cfg["ticks_dir"] = True
            df_alvo = p["df"].copy()
            titulo_dia = p["titulo_dia"]
            titulo_grafico = p["titulo_grafico"]
            min_y, max_y = p["min_y"], p["max_y"]

        elif nome_preset in PRESETS_DISPERSAO:
            p = PRESETS_DISPERSAO[nome_preset]
            self.tipo_grafico_atual = "dispersao"
            self.nome_projeto_atual = p.get("nome_projeto", "Dispersão URA x Ta")
            cfg["rotulo_x"] = p["rotulo_x"]
            cfg["rotulo_y"] = p["rotulo_y"]
            cfg["rotulo_s1"] = p.get("rotulo_s1", "Pontos Experimentais")
            cfg["rotulo_s2"] = p.get("rotulo_s2", "Reta de Ajuste Linear")
            cfg["opcao_fonte"] = "Arial (Científico Internacional)"
            cfg["direcao_ticks"] = "Para fora (out)"
            cfg["ticks_topo"] = True
            cfg["ticks_dir"] = True
            if "config" in p:
                cfg.update(p["config"])
            df_alvo = p["df"].copy()
            titulo_dia = p["titulo_dia"]
            titulo_grafico = p["titulo_grafico"]
            min_y, max_y = p["min_y"], p["max_y"]

        elif nome_preset == "Criar Novo — Dispersão (X vs Y)":
            self.tipo_grafico_atual = "dispersao"
            self.nome_projeto_atual = "Novo Projeto - Dispersão"
            cfg["rotulo_x"] = "Variável X"
            cfg["rotulo_y"] = "Variável Y"
            cfg["direcao_ticks"] = "Para fora (out)"
            cfg["ticks_topo"] = True
            cfg["ticks_dir"] = True
            df_alvo = pd.DataFrame({
                "Ponto": [f"P{i}" for i in range(1, 11)],
                "X": [10.0 + i for i in range(10)],
                "Y": [20.0 + i * 1.5 for i in range(10)],
            })
            titulo_dia = "X vs Y"
            titulo_grafico = "DISPERSÃO X vs Y"
            min_y, max_y = 15.0, 40.0

        elif nome_preset in PRESETS_BOXPLOT:
            p = PRESETS_BOXPLOT[nome_preset]
            self.tipo_grafico_atual = "boxplot"
            self.nome_projeto_atual = p.get("titulo_dia", "Distribuição Térmica")
            cfg["rotulo_x"] = p["rotulo_x"]
            cfg["rotulo_y"] = p["rotulo_y"]
            cfg["opcao_fonte"] = "Arial (Científico Internacional)"
            cfg["direcao_ticks"] = "Para fora (out)"
            cfg["ticks_topo"] = True
            cfg["ticks_dir"] = True
            df_alvo = p["df"].copy()
            titulo_dia = p["titulo_dia"]
            titulo_grafico = p["titulo_grafico"]
            min_y, max_y = p["min_y"], p["max_y"]

        elif nome_preset == "Criar Novo — Boxplot (Distribuição)":
            self.tipo_grafico_atual = "boxplot"
            self.nome_projeto_atual = "Novo Projeto - Boxplot"
            cfg["rotulo_x"] = "Ambientes Amostrais"
            cfg["rotulo_y"] = "Ta (°C)"
            cfg["direcao_ticks"] = "Para fora (out)"
            cfg["ticks_topo"] = True
            cfg["ticks_dir"] = True
            df_alvo = pd.DataFrame({
                "Ponto": [f"P{i}" for i in range(1, 11)],
                "Bosque": [26.0 + (i*0.2) for i in range(10)],
                "Estacionamento": [28.0 + (i*0.35) for i in range(10)],
            })
            titulo_dia = "Distribuição Térmica"
            titulo_grafico = "COMPARAÇÃO DE DISTRIBUIÇÃO"
            min_y, max_y = 20.0, 36.0

        elif nome_preset == "Criar Novo — Barras (Média e Desvio)":
            self.tipo_grafico_atual = "barras"
            self.nome_projeto_atual = "Novo Projeto - Média e Desvio"
            cfg["rotulo_x"] = "TA"
            cfg["rotulo_y"] = "Média (%)"
            cfg["direcao_ticks"] = "Para fora (out)"
            cfg["ticks_topo"] = False
            cfg["ticks_dir"] = False
            df_alvo = pd.DataFrame({
                "Mes": ["Agosto", "Dezembro"],
                "Bosque": [25.0, 26.0],
                "Desvio_Bosque": [2.0, 1.5],
                "Estacionamento": [28.0, 29.0],
                "Desvio_Estacionamento": [3.0, 2.0],
            })
            titulo_dia = "TA"
            titulo_grafico = ""
            min_y, max_y = 0.0, 35.0

        else:
            self.tipo_grafico_atual = "linhas"
            self.nome_projeto_atual = "Novo Projeto"
            cfg["rotulo_x"] = "Pontos"
            cfg["rotulo_y"] = "Temperatura do ar (°C)"
            cfg["direcao_ticks"] = "Para dentro (in)"
            cfg["ticks_topo"] = True
            cfg["ticks_dir"] = True
            df_alvo = pd.DataFrame({
                "Pontos": [f"P{i}" for i in range(1, 11)],
                "Manha": [25.0] * 10,
                "Tarde": [30.0] * 10,
                "Noite": [26.0] * 10,
            })
            titulo_dia = "Novo Dia"
            titulo_grafico = "NOVO DIA - BOSQUE"
            min_y, max_y = 20.0, 35.0

        self.txt_nome_projeto.setText(self.nome_projeto_atual)
        self.sidebar.carregar_config(cfg, self.tipo_grafico_atual)
        self.plot_widget.carregar_estado_series(cfg)
        self.table_widget.carregar_dados_e_meta(
            self.tipo_grafico_atual, df_alvo, titulo_dia, titulo_grafico, min_y, max_y, cfg
        )
        self._ao_carregar_projeto()
        self.atualizar_grafico()

    def _aplicar_projeto_dict(self, proj_dict: dict):
        tipo = proj_dict.get("tipo_grafico", "linhas")
        self.tipo_grafico_atual = tipo
        self.nome_projeto_atual = proj_dict.get("nome_projeto", proj_dict.get("titulo_dia", "Meu Projeto"))
        self.txt_nome_projeto.setText(self.nome_projeto_atual)

        default_tit = "BOSQUE URA x Ta" if tipo == "dispersao" else ("TA" if tipo == "barras" else "Dia 14 de agosto")
        default_graf = "BOSQUE URA x Ta" if tipo == "dispersao" else ("" if tipo == "barras" else "DIA 14 DE AGOSTO - BOSQUE")
        default_min_y = 34.5 if tipo == "dispersao" else (0.0 if tipo == "barras" else 24.0)
        default_max_y = 38.0 if tipo == "dispersao" else (35.0 if tipo == "barras" else 33.0)

        titulo_dia = proj_dict.get("titulo_dia", default_tit)
        titulo_grafico = proj_dict.get("titulo_grafico", default_graf)
        min_y = float(proj_dict.get("min_y", default_min_y))
        max_y = float(proj_dict.get("max_y", default_max_y))

        registros = proj_dict.get("dados", [])
        if tipo == "dispersao":
            if registros:
                df_loaded = pd.DataFrame(registros)
                cols_d = ["Ponto", "X", "Y"]
                for col in cols_d:
                    if col not in df_loaded.columns:
                        df_loaded[col] = np.nan if col != "Ponto" else ""
                df_alvo = df_loaded[cols_d].copy()
            else:
                df_alvo = PRESETS_DISPERSAO["BOSQUE — URA x Ta (Regressão R² = 0,334)"]["df"].copy()
        elif tipo == "barras":
            if registros:
                df_loaded = pd.DataFrame(registros)
                cols_b = ["Mes", "Bosque", "Desvio_Bosque", "Estacionamento", "Desvio_Estacionamento"]
                for col in cols_b:
                    if col not in df_loaded.columns:
                        df_loaded[col] = np.nan if col != "Mes" else ""
                df_alvo = df_loaded[cols_b].copy()
            else:
                df_alvo = PRESETS_BARRAS["TA — Média e Desvio Padrão (Agosto e Dezembro)"]["df"].copy()
        else:
            if registros:
                df_loaded = pd.DataFrame(registros)
                colunas_salvas = proj_dict.get("colunas")
                if colunas_salvas and all(c in df_loaded.columns for c in colunas_salvas):
                    df_alvo = df_loaded[colunas_salvas].copy()
                elif {"Manha", "Tarde", "Noite"}.intersection(set(df_loaded.columns)):
                    cols_l = ["Pontos", "Manha", "Tarde", "Noite"]
                    for col in cols_l:
                        if col not in df_loaded.columns:
                            df_loaded[col] = np.nan if col != "Pontos" else ""
                    df_alvo = df_loaded[cols_l].copy()
                else:
                    df_alvo = df_loaded.copy()
            else:
                df_alvo = PRESETS_LINHAS["Dia 14 de Agosto"]["df"].copy()

        cfg = DEFAULT_CONFIG.copy()
        cfg.update(proj_dict.get("config", {}))

        self.sidebar.carregar_config(cfg, tipo)
        self.plot_widget.carregar_estado_series(cfg)
        self.table_widget.carregar_dados_e_meta(tipo, df_alvo, titulo_dia, titulo_grafico, min_y, max_y, cfg)
        self._ao_carregar_projeto()
        self.atualizar_grafico()

    def _on_sidebar_config_changed(self):
        side_passo = self.sidebar.spn_intervalo_ticks_y.value()
        if abs(self.table_widget.spn_intervalo_ticks_y.value() - side_passo) > 1e-4:
            self.table_widget.spn_intervalo_ticks_y.blockSignals(True)
            self.table_widget.spn_intervalo_ticks_y.setValue(side_passo)
            self.table_widget.spn_intervalo_ticks_y.blockSignals(False)

        side_passo_x = self.sidebar.spn_intervalo_ticks_x.value()
        if abs(self.table_widget.spn_intervalo_ticks_x.value() - side_passo_x) > 1e-4:
            self.table_widget.spn_intervalo_ticks_x.blockSignals(True)
            self.table_widget.spn_intervalo_ticks_x.setValue(side_passo_x)
            self.table_widget.spn_intervalo_ticks_x.blockSignals(False)

        if self.sidebar.txt_rotulo_x.text() != self.table_widget.txt_rotulo_x.text():
            self.table_widget.txt_rotulo_x.blockSignals(True)
            self.table_widget.txt_rotulo_x.setText(self.sidebar.txt_rotulo_x.text())
            self.table_widget.txt_rotulo_x.blockSignals(False)

        if self.sidebar.txt_rotulo_y.text() != self.table_widget.txt_rotulo_y.text():
            self.table_widget.txt_rotulo_y.blockSignals(True)
            self.table_widget.txt_rotulo_y.setText(self.sidebar.txt_rotulo_y.text())
            self.table_widget.txt_rotulo_y.blockSignals(False)

        side_sub = self.sidebar.spn_espaco_subgrupos.value()
        if abs(self.table_widget.spn_espaco_subgrupos.value() - side_sub) > 1e-4:
            self.table_widget.spn_espaco_subgrupos.blockSignals(True)
            self.table_widget.spn_espaco_subgrupos.setValue(side_sub)
            self.table_widget.spn_espaco_subgrupos.blockSignals(False)

        self.atualizar_grafico()

    def _on_table_meta_changed(self):
        meta_passo = self.table_widget.spn_intervalo_ticks_y.value()
        if abs(self.sidebar.spn_intervalo_ticks_y.value() - meta_passo) > 1e-4:
            self.sidebar.spn_intervalo_ticks_y.blockSignals(True)
            self.sidebar.spn_intervalo_ticks_y.setValue(meta_passo)
            self.sidebar.spn_intervalo_ticks_y.blockSignals(False)

        meta_passo_x = self.table_widget.spn_intervalo_ticks_x.value()
        if abs(self.sidebar.spn_intervalo_ticks_x.value() - meta_passo_x) > 1e-4:
            self.sidebar.spn_intervalo_ticks_x.blockSignals(True)
            self.sidebar.spn_intervalo_ticks_x.setValue(meta_passo_x)
            self.sidebar.spn_intervalo_ticks_x.blockSignals(False)

        if self.table_widget.txt_rotulo_x.text() != self.sidebar.txt_rotulo_x.text():
            self.sidebar.txt_rotulo_x.blockSignals(True)
            self.sidebar.txt_rotulo_x.setText(self.table_widget.txt_rotulo_x.text())
            self.sidebar.txt_rotulo_x.blockSignals(False)

        if self.table_widget.txt_rotulo_y.text() != self.sidebar.txt_rotulo_y.text():
            self.sidebar.txt_rotulo_y.blockSignals(True)
            self.sidebar.txt_rotulo_y.setText(self.table_widget.txt_rotulo_y.text())
            self.sidebar.txt_rotulo_y.blockSignals(False)

        meta_sub = self.table_widget.spn_espaco_subgrupos.value()
        if abs(self.sidebar.spn_espaco_subgrupos.value() - meta_sub) > 1e-4:
            self.sidebar.spn_espaco_subgrupos.blockSignals(True)
            self.sidebar.spn_espaco_subgrupos.setValue(meta_sub)
            self.sidebar.spn_espaco_subgrupos.blockSignals(False)

        self.atualizar_grafico()

    def atualizar_grafico(self):
        if hasattr(self, "_debounce_timer"):
            self._debounce_timer.start(75)
        else:
            self._executar_atualizacao_grafico()

    def _executar_atualizacao_grafico(self):
        df = self.table_widget.obter_dataframe_atual()
        meta = self.table_widget.obter_metadados()
        cfg = self.sidebar.obter_config()

        rotulos_barras = {
            "Bosque": meta["rotulo_s1"],
            "Desvio_Bosque": meta["rotulo_s2"],
            "Estacionamento": meta["rotulo_s3"],
            "Desvio_Estacionamento": meta["rotulo_s4"],
        }

        self.plot_widget.configurar_modo(self.tipo_grafico_atual, rotulos_barras)
        self.plot_widget.definir_nome_base_exportacao(meta["titulo_dia"] or self.txt_nome_projeto.text())

        bordas_config = {
            "topo": cfg["borda_top"],
            "baixo": cfg["borda_bottom"],
            "esquerda": cfg["borda_left"],
            "direita": cfg["borda_right"],
            "cor": cfg["cor_moldura"],
            "espessura": cfg["esp_moldura"],
        }
        ticks_config = {
            "topo": cfg["ticks_topo"],
            "direita": cfg["ticks_dir"],
            "baixo": cfg["ticks_baixo"],
            "esquerda": cfg["ticks_esq"],
            "direcao": "in" if "dentro" in cfg["direcao_ticks"] else "out",
            "minor_ticks": cfg["minor_ticks"],
            "intervalo_y": float(cfg.get("intervalo_ticks_y", 0.0)),
            "intervalo_x": float(cfg.get("intervalo_ticks_x", 0.0)),
        }
        legenda_config = {
            "exibir": cfg["exibir_legenda"],
            "pos_x": cfg["leg_x"],
            "pos_y": cfg["leg_y"],
            "loc": self.sidebar.obter_loc_ancora_legenda(),
            "orientacao": cfg["orientacao_leg"].split(" ")[0],
            "moldura": cfg["moldura_legenda"],
        }

        if self.tipo_grafico_atual == "linhas":
            col_id = df.columns[0] if len(df.columns) > 0 else "Pontos"
            colunas_series = [c for c in df.columns if c != col_id]
            self.plot_widget.atualizar_series_dinamicas(colunas_series)
            series_ativas = self.plot_widget.obter_series_linhas_ativas()
            if not series_ativas:
                series_ativas = colunas_series

            modo_linhas = cfg.get("modo_estilo_linhas", "Opção 1: Linha + Símbolo (Line + Symbol)")
            descritivo = cfg.get("rotulos_descritivos_legenda", True)
            tamanho_marcador = float(cfg.get("tamanho_marcador", 6.0))

            is_legado = (colunas_series == ["Manha", "Tarde", "Noite"])

            if is_legado:
                if "Opção 1" in modo_linhas or (cfg.get("com_marcadores") and not cfg.get("com_linhas_distintas")):
                    estilos_linhas = {"Manha": "-", "Tarde": "-", "Noite": "-"}
                    com_marcadores = True
                    marcadores_map = {"Manha": "o", "Tarde": "s", "Noite": "^"}
                    rotulos_legenda = (
                        {"Manha": "Manhã (Bolinha)", "Tarde": "Tarde (Quadrado)", "Noite": "Noite (Triângulo)"}
                        if descritivo
                        else {"Manha": "Manhã", "Tarde": "Tarde", "Noite": "Noite"}
                    )
                elif "Opção 2" in modo_linhas or (cfg.get("com_linhas_distintas") and not cfg.get("com_marcadores")):
                    estilos_linhas = {"Manha": "--", "Tarde": "-", "Noite": ":"}
                    com_marcadores = False
                    marcadores_map = None
                    rotulos_legenda = (
                        {"Manha": "Manhã (Tracejada)", "Tarde": "Tarde (Contínua)", "Noite": "Noite (Pontilhada)"}
                        if descritivo
                        else {"Manha": "Manhã", "Tarde": "Tarde", "Noite": "Noite"}
                    )
                elif "Personalizado" in modo_linhas:
                    estilos_linhas = {
                        "Manha": cfg.get("traco_manha", "-"),
                        "Tarde": cfg.get("traco_tarde", "-"),
                        "Noite": cfg.get("traco_noite", "-"),
                    }
                    marcadores_map = {
                        "Manha": cfg.get("marcador_manha", "o"),
                        "Tarde": cfg.get("marcador_tarde", "s"),
                        "Noite": cfg.get("marcador_noite", "^"),
                    }
                    com_marcadores = any(v not in (None, "", "None") for v in marcadores_map.values())
                    rotulos_legenda = {"Manha": "Manhã", "Tarde": "Tarde", "Noite": "Noite"}
                else:
                    estilos_linhas = {"Manha": "-", "Tarde": "-", "Noite": "-"}
                    com_marcadores = False
                    marcadores_map = None
                    rotulos_legenda = {"Manha": "Manhã", "Tarde": "Tarde", "Noite": "Noite"}
            else:
                LISTA_MARCADORES = ["o", "s", "^", "D", "v", "<", ">", "p", "*"]
                LISTA_LINHAS = ["-", "--", "-.", ":"]
                if "Opção 2" in modo_linhas:
                    com_marcadores = False
                    estilos_linhas = {c: LISTA_LINHAS[i % len(LISTA_LINHAS)] for i, c in enumerate(colunas_series)}
                    marcadores_map = None
                else:
                    com_marcadores = True
                    estilos_linhas = {c: "-" for c in colunas_series}
                    marcadores_map = {c: LISTA_MARCADORES[i % len(LISTA_MARCADORES)] for i, c in enumerate(colunas_series)}
                rotulos_legenda = {c: c for c in colunas_series}

            renderizar_grafico_linhas(
                df=df,
                titulo_grafico=meta["titulo_grafico"],
                rotulo_x=meta["rotulo_x"],
                rotulo_y=meta["rotulo_y"],
                min_y=meta["min_y"],
                max_y=meta["max_y"],
                series_ativas=series_ativas,
                cores_periodos=self.sidebar.obter_cores_linhas_ativas(),
                estilos_linhas=estilos_linhas,
                fonte_nome=cfg["opcao_fonte"],
                tamanho_fonte=cfg["tamanho_fonte"],
                espessura_linha=cfg["espessura_linha"],
                com_marcadores=com_marcadores,
                bordas_config=bordas_config,
                ticks_config=ticks_config,
                legenda_config=legenda_config,
                exibir_grade=cfg["exibir_grade"],
                fig=self.plot_widget.fig,
                marcadores_map=marcadores_map,
                rotulos_legenda=rotulos_legenda,
                tamanho_marcador=tamanho_marcador,
                marcadores_vazados="Monocromático" in cfg.get("opcao_paleta", ""),
            )
        elif self.tipo_grafico_atual == "dispersao":
            cores_disp = self.sidebar.obter_cores_dispersao_ativas()
            series_ativas = self.plot_widget.obter_series_dispersao_ativas()
            renderizar_grafico_dispersao(
                df=df,
                titulo_grafico=meta["titulo_grafico"],
                rotulo_x=meta["rotulo_x"],
                rotulo_y=meta["rotulo_y"],
                min_x=meta.get("min_x", 0.0),
                max_x=meta.get("max_x", 0.0),
                min_y=meta["min_y"],
                max_y=meta["max_y"],
                fonte_nome=cfg["opcao_fonte"],
                tamanho_fonte=cfg["tamanho_fonte"],
                cor_pontos=cores_disp.get("pontos", "#5b9bd5"),
                cor_borda_pontos=cores_disp.get("borda_pontos", "#41719c"),
                marcador_pontos=cfg.get("marcador_pontos_dispersao", "o"),
                tamanho_pontos=float(cfg.get("tamanho_pontos_dispersao", 7.0)),
                exibir_pontos=series_ativas.get("pontos", True),
                exibir_reta=series_ativas.get("reta", True) and cfg.get("exibir_reta_dispersao", True),
                cor_reta=cores_disp.get("reta", "#3b82f6"),
                estilo_reta=cfg.get("estilo_reta_dispersao", ":"),
                espessura_reta=float(cfg.get("espessura_reta_dispersao", 1.8)),
                exibir_r2=series_ativas.get("r2", True) and cfg.get("exibir_r2_dispersao", True),
                exibir_equacao=cfg.get("exibir_equacao_dispersao", False),
                exibir_banda=cfg.get("exibir_banda_dispersao", False),
                exibir_rotulos_pontos=cfg.get("exibir_rotulos_pontos_dispersao", False),
                posicao_r2=cfg.get("posicao_r2_dispersao", "Junto à Reta (Superior)"),
                bordas_config=bordas_config,
                ticks_config=ticks_config,
                legenda_config=legenda_config,
                exibir_grade=cfg["exibir_grade"],
                fig=self.plot_widget.fig,
                intervalo_ticks_x=float(cfg.get("intervalo_ticks_x", 0.0)),
                intervalo_ticks_y=float(cfg.get("intervalo_ticks_y", 0.0)),
            )
        elif self.tipo_grafico_atual == "boxplot":
            renderizar_grafico_boxplot(
                df=df,
                titulo_grafico=meta["titulo_grafico"],
                rotulo_x=meta["rotulo_x"],
                rotulo_y=meta["rotulo_y"],
                min_y=meta["min_y"],
                max_y=meta["max_y"],
                series_ativas=self.plot_widget.obter_series_boxplot_ativas(),
                cores_series={"Bosque": "#2ca02c", "Estacionamento": "#d95f02", "Ambiente A": "#3b82f6", "Ambiente B": "#f59e0b"},
                fonte_nome=cfg["opcao_fonte"],
                tamanho_fonte=cfg["tamanho_fonte"],
                bordas_config=bordas_config,
                ticks_config=ticks_config,
                legenda_config=legenda_config,
                exibir_grade=cfg["exibir_grade"],
                largura_box=cfg.get("largura_box", 0.5),
                mostrar_medias=cfg.get("mostrar_medias", True),
                mostrar_outliers=cfg.get("mostrar_outliers", True),
                mostrar_pontos=cfg.get("mostrar_pontos_jitter", False),
                intervalo_ticks_y=float(cfg.get("intervalo_ticks_y", 0.0)),
                fig=self.plot_widget.fig,
                series_controladas=["Bosque", "Estacionamento"],
            )
        else:
            renderizar_grafico_barras(
                df=df,
                titulo_grafico=meta["titulo_grafico"],
                rotulo_x=meta["rotulo_x"],
                rotulo_y=meta["rotulo_y"],
                min_y=meta["min_y"],
                max_y=meta["max_y"],
                series_barras_ativas=self.plot_widget.obter_series_barras_ativas(),
                cores_barras=self.sidebar.obter_cores_barras_ativas(),
                rotulos_legenda=rotulos_barras,
                fonte_nome=cfg["opcao_fonte"],
                tamanho_fonte=cfg["tamanho_fonte"],
                exibir_valores=cfg["exibir_valores_barras"],
                formato_decimais=cfg["formato_decimais_barras"],
                negrito_valores=cfg["negrito_valores_barras"],
                largura_grupo=cfg["largura_grupo_barras"],
                bordas_config=bordas_config,
                ticks_config=ticks_config,
                legenda_config=legenda_config,
                exibir_grade=cfg["exibir_grade"],
                fig=self.plot_widget.fig,
                hachuras_barras=self.sidebar.obter_hachuras_barras_ativas(),
                espaco_subgrupos=float(cfg.get("espaco_subgrupos_barras", 0.35)),
                espaco_barras=float(cfg.get("espaco_barras", 0.0)),
                modo_desvio=cfg.get("modo_desvio_barras", MODO_DESVIO_ERRO),
            )

        self.plot_widget.atualizar_canvas()

    def _construir_payload_atual(self) -> dict:
        meta = self.table_widget.obter_metadados()
        cfg = self.sidebar.obter_config()
        cfg.update(self.plot_widget.obter_estado_series())
        cfg.update({
            "rotulo_x": meta["rotulo_x"],
            "rotulo_y": meta["rotulo_y"],
            "rotulo_s1": meta["rotulo_s1"],
            "rotulo_s2": meta["rotulo_s2"],
            "rotulo_s3": meta["rotulo_s3"],
            "rotulo_s4": meta["rotulo_s4"],
        })
        nome = (self.txt_nome_projeto.text().strip() or meta["titulo_dia"].strip() or "Meu Projeto")
        return self.project_manager.construir_payload(
            nome_projeto=nome,
            tipo_grafico=self.tipo_grafico_atual,
            df=self.table_widget.obter_dataframe_atual(),
            titulo_dia=meta["titulo_dia"],
            titulo_grafico=meta["titulo_grafico"],
            min_y=meta["min_y"],
            max_y=meta["max_y"],
            cfg=cfg,
        )

    def _atualizar_combo_projetos(self):
        menu = self.menu_projetos_salvos
        menu.clear()
        projetos = self.banco_projetos.get("projetos", {})
        menu.setTitle(f"Projetos salvos ({len(projetos)})")
        if not projetos:
            act_vazio = QAction("(Nenhum projeto salvo)", self)
            act_vazio.setEnabled(False)
            menu.addAction(act_vazio)
            return
        nomes_tipo = {"linhas": "Linhas", "barras": "Barras", "dispersao": "Dispersão", "boxplot": "Boxplot"}
        for nome, p in projetos.items():
            tipo_str = nomes_tipo.get(p.get("tipo_grafico"), "Linhas")
            data_str = p.get("atualizado_em", "")
            act = QAction(f"{nome}  —  {tipo_str}" + (f"  ({data_str})" if data_str else ""), self)
            act.triggered.connect(lambda _=False, n=nome: self._carregar_projeto_salvo(n))
            menu.addAction(act)

    # -----------------------------------------------------------------------
    # Gerenciamento de Projetos (.vespera / .json) e Modelos
    # -----------------------------------------------------------------------
    def _novo_projeto_em_branco(self):
        """Inicializa a interface com um projeto limpo e matriz de dados vazia."""
        self.caminho_arquivo_atual = None
        self.tipo_grafico_atual = "linhas"
        self.nome_projeto_atual = "Novo Experimento"
        self.txt_nome_projeto.setText("Novo Experimento")
        self.table_widget.iniciar_em_branco()
        self._ao_carregar_projeto()
        self._atualizar_titulo_janela()
        self.atualizar_grafico()
        self.status_bar.showMessage("Novo projeto em branco pronto.")

    def _abrir_galeria_modelos(self):
        """Abre a Galeria de Modelos Prontos e Presets Acadêmicos."""
        from ui.templates_dialog import TemplatesGalleryDialog
        dlg = TemplatesGalleryDialog(self)
        dlg.templateSelected.connect(self._carregar_preset)
        dlg.exec()

    def _salvar_projeto(self):
        """Salva no arquivo .vespera já associado ou solicita Salvar Como se for novo."""
        if self.caminho_arquivo_atual:
            payload = self._construir_payload_atual()
            sucesso = self.project_manager.salvar_arquivo_projeto(self.caminho_arquivo_atual, payload)
            if sucesso:
                nome_final = payload["nome_projeto"]
                self.banco_projetos.setdefault("projetos", {})[nome_final] = payload
                self.banco_projetos["ultimo_projeto_ativo"] = nome_final
                self.project_manager.gravar_banco(self.banco_projetos)
                self._adicionar_projeto_recente(self.caminho_arquivo_atual)
                self._atualizar_combo_projetos()
                self._atualizar_titulo_janela()
                self.status_bar.showMessage(f"Projeto salvo com sucesso em: {self.caminho_arquivo_atual}")
            else:
                QMessageBox.critical(self, "Erro ao Salvar", f"Não foi possível salvar em {self.caminho_arquivo_atual}")
        else:
            self._salvar_projeto_como()

    def _salvar_projeto_como(self):
        """Salva o projeto em um novo arquivo individual (.json por padrão, ou .vespera)."""
        payload = self._construir_payload_atual()
        nome_sugestao = payload["nome_projeto"].replace(" ", "_").lower()
        if not nome_sugestao.endswith(".json") and not nome_sugestao.endswith(".vespera"):
            nome_sugestao += ".json"

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Projeto Como",
            nome_sugestao,
            "Projeto Vespera Sci (*.json);;Arquivo Vespera (*.vespera);;Todos os Arquivos (*.*)",
        )
        if caminho:
            sucesso = self.project_manager.salvar_arquivo_projeto(caminho, payload)
            if sucesso:
                self.caminho_arquivo_atual = caminho
                nome_final = payload["nome_projeto"]
                self.nome_projeto_atual = nome_final
                self.txt_nome_projeto.setText(nome_final)
                self.banco_projetos.setdefault("projetos", {})[nome_final] = payload
                self.banco_projetos["ultimo_projeto_ativo"] = nome_final
                self.project_manager.gravar_banco(self.banco_projetos)
                self._adicionar_projeto_recente(caminho)
                self._atualizar_combo_projetos()
                self._atualizar_titulo_janela()
                self.status_bar.showMessage(f"Projeto salvo em: {caminho}")
            else:
                QMessageBox.critical(self, "Erro ao Salvar", f"Não foi possível salvar o arquivo {caminho}")

    def _abrir_arquivo_projeto(self):
        """Abre diálogo de seleção para arquivos de projeto (.json / .vespera)."""
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir Arquivo de Projeto (.json / .vespera)",
            "",
            "Projetos Vespera Sci (*.json *.vespera);;Todos os Arquivos (*.*)",
        )
        if caminho:
            self._abrir_caminho_projeto(caminho)

    def _abrir_caminho_projeto(self, caminho: str):
        if not os.path.exists(caminho):
            QMessageBox.warning(self, "Arquivo Não Encontrado", f"O arquivo não foi localizado:\n{caminho}")
            return
        proj = self.project_manager.carregar_arquivo_projeto(caminho)
        if not proj:
            try:
                with open(caminho, "r", encoding="utf-8") as f:
                    proj = json.load(f)
            except (OSError, ValueError):
                logger.exception("Arquivo de projeto inválido: %s", caminho)
                proj = {}
        if isinstance(proj, dict) and "dados" in proj:
            self.caminho_arquivo_atual = caminho
            self._aplicar_projeto_dict(proj)
            nome_imp = self.nome_projeto_atual
            self.banco_projetos.setdefault("projetos", {})[nome_imp] = proj
            self.banco_projetos["ultimo_projeto_ativo"] = nome_imp
            self.project_manager.gravar_banco(self.banco_projetos)
            self._adicionar_projeto_recente(caminho)
            self._atualizar_combo_projetos()
            self._atualizar_titulo_janela()
            self.status_bar.showMessage(f"Projeto carregado: {os.path.basename(caminho)}")
        else:
            QMessageBox.warning(self, "Formato Inválido", "O arquivo selecionado não contém um projeto válido.")

    def _obter_projetos_recentes(self) -> list:
        raw = self.settings.value("recent_projects", [])
        if isinstance(raw, list):
            return [str(p) for p in raw if os.path.exists(str(p))]
        return []

    def _adicionar_projeto_recente(self, caminho: str):
        if not caminho:
            return
        caminho_abs = os.path.abspath(caminho)
        recentes = self._obter_projetos_recentes()
        if caminho_abs in recentes:
            recentes.remove(caminho_abs)
        recentes.insert(0, caminho_abs)
        recentes = recentes[:8]
        self.settings.setValue("recent_projects", recentes)
        self._atualizar_menu_recentes()

    def _atualizar_menu_recentes(self):
        if not hasattr(self, "menu_recentes"):
            return
        self.menu_recentes.clear()
        recentes = self._obter_projetos_recentes()
        if not recentes:
            act_vazio = QAction("(Nenhum projeto recente)", self)
            act_vazio.setEnabled(False)
            self.menu_recentes.addAction(act_vazio)
            return

        for p in recentes:
            nome_exib = f"{os.path.basename(p)}  ({p})"
            act = QAction(nome_exib, self)
            act.setIcon(get_icon("file-text", size=14))
            act.triggered.connect(lambda _, c=p: self._abrir_caminho_projeto(c))
            self.menu_recentes.addAction(act)

        self.menu_recentes.addSeparator()
        act_limpar = QAction("Limpar Histórico Recente", self)
        act_limpar.triggered.connect(self._limpar_projetos_recentes)
        self.menu_recentes.addAction(act_limpar)

    def _limpar_projetos_recentes(self):
        self.settings.setValue("recent_projects", [])
        self._atualizar_menu_recentes()

    def _atualizar_titulo_janela(self):
        if self.caminho_arquivo_atual:
            nome = os.path.basename(self.caminho_arquivo_atual)
            self.setWindowTitle(f"{nome} — Vespera Sci {self._rotulo_versao()}")
        else:
            nome = self.nome_projeto_atual or "Sem Título"
            self.setWindowTitle(f"{nome} [Não salvo] — Vespera Sci {self._rotulo_versao()}")

    def _salvar_projeto_atual(self):
        self._salvar_projeto()

    def _carregar_projeto_salvo(self, nome: str):
        projetos = self.banco_projetos.get("projetos", {})
        if nome in projetos:
            self._aplicar_projeto_dict(projetos[nome])
            self.banco_projetos["ultimo_projeto_ativo"] = nome
            self.project_manager.gravar_banco(self.banco_projetos)
            self.status_bar.showMessage(f"Projeto '{nome}' carregado com sucesso.")

    def _excluir_projeto_atual(self):
        alvo = self.txt_nome_projeto.text().strip() or self.nome_projeto_atual
        projetos = self.banco_projetos.get("projetos", {})
        if alvo not in projetos:
            QMessageBox.information(self, "Excluir Projeto", f"O projeto '{alvo}' não está na lista de salvos.")
            return
        resp = QMessageBox.question(
            self,
            "Confirmar Exclusão",
            f"Deseja remover o projeto '{alvo}' da lista de projetos salvos?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resp == QMessageBox.Yes:
            del projetos[alvo]
            if self.banco_projetos.get("ultimo_projeto_ativo") == alvo:
                restantes = list(projetos.keys())
                self.banco_projetos["ultimo_projeto_ativo"] = restantes[-1] if restantes else None
            self.project_manager.gravar_banco(self.banco_projetos)
            self._atualizar_combo_projetos()
            self.status_bar.showMessage(f"Projeto '{alvo}' excluído.")

    def _exportar_projeto_json(self):
        payload = self._construir_payload_atual()
        nome_arq = f"{payload['nome_projeto'].replace(' ', '_').lower()}_vespera.json"
        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Arquivo de Projeto (.json)",
            nome_arq,
            "Projeto Vespera Sci (*.json *.vespera)",
        )
        if caminho:
            try:
                with open(caminho, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False, indent=2)
                self.status_bar.showMessage(f"Backup do projeto salvo em: {caminho}")
            except Exception as e:
                logger.exception("Erro ao exportar projeto")
                QMessageBox.critical(self, "Erro ao Exportar Projeto", str(e))

    def _importar_arquivo_projeto(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Arquivo de Projeto (.json / .vespera)",
            "",
            "Projeto Vespera Sci (*.json *.vespera)",
        )
        if caminho:
            try:
                with open(caminho, "r", encoding="utf-8") as f:
                    proj = json.load(f)
                if isinstance(proj, dict) and "dados" in proj:
                    self._aplicar_projeto_dict(proj)
                    nome_imp = self.nome_projeto_atual
                    self.banco_projetos.setdefault("projetos", {})[nome_imp] = proj
                    self.banco_projetos["ultimo_projeto_ativo"] = nome_imp
                    self.project_manager.gravar_banco(self.banco_projetos)
                    self._atualizar_combo_projetos()
                    self.status_bar.showMessage(f"Projeto '{nome_imp}' importado e salvo!")
                else:
                    QMessageBox.warning(self, "Formato Inválido", "O arquivo selecionado não é um projeto válido.")
            except Exception as e:
                logger.exception("Erro ao importar projeto")
                QMessageBox.critical(self, "Erro ao Importar Projeto", str(e))

    def _importar_planilha(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Planilha (.xlsx ou .csv)",
            "",
            "Planilhas (*.xlsx *.csv)",
        )
        if not caminho:
            return
        try:
            df_up = pd.read_csv(caminho) if caminho.lower().endswith(".csv") else pd.read_excel(caminho)
            col_map = {}
            for c in df_up.columns:
                c_clean = str(c).strip().lower()
                if "ponto" in c_clean:
                    col_map[c] = "Pontos"
                elif "manh" in c_clean or "manha" in c_clean:
                    col_map[c] = "Manha"
                elif "tarde" in c_clean:
                    col_map[c] = "Tarde"
                elif "noite" in c_clean:
                    col_map[c] = "Noite"

            df_mapped = df_up.rename(columns=col_map)
            cols_req = ["Pontos", "Manha", "Tarde", "Noite"]
            nome_base = os.path.splitext(os.path.basename(caminho))[0]
            cfg = self.sidebar.obter_config()

            if all(c in df_mapped.columns for c in cols_req):
                self.tipo_grafico_atual = "linhas"
                self.nome_projeto_atual = nome_base
                self.txt_nome_projeto.setText(nome_base)
                self.table_widget.carregar_dados_e_meta(
                    "linhas",
                    df_mapped[cols_req].copy(),
                    nome_base,
                    f"{nome_base.upper()} - BOSQUE",
                    24.0,
                    33.0,
                    cfg,
                )
                self._ao_carregar_projeto()
                self.atualizar_grafico()
                self.status_bar.showMessage(f"Planilha '{os.path.basename(caminho)}' importada com sucesso (Linhas).")
            elif len(df_up.columns) in (2, 3):
                # Importar como dispersão X vs Y
                if len(df_up.columns) == 2:
                    df_disp = pd.DataFrame({
                        "Ponto": [f"P{i+1}" for i in range(len(df_up))],
                        "X": pd.to_numeric(df_up.iloc[:, 0].astype(str).str.replace(",", "."), errors="coerce"),
                        "Y": pd.to_numeric(df_up.iloc[:, 1].astype(str).str.replace(",", "."), errors="coerce"),
                    })
                    col_x_name = str(df_up.columns[0])
                    col_y_name = str(df_up.columns[1])
                else:
                    df_disp = pd.DataFrame({
                        "Ponto": df_up.iloc[:, 0].astype(str),
                        "X": pd.to_numeric(df_up.iloc[:, 1].astype(str).str.replace(",", "."), errors="coerce"),
                        "Y": pd.to_numeric(df_up.iloc[:, 2].astype(str).str.replace(",", "."), errors="coerce"),
                    })
                    col_x_name = str(df_up.columns[1])
                    col_y_name = str(df_up.columns[2])

                self.tipo_grafico_atual = "dispersao"
                self.nome_projeto_atual = nome_base
                self.txt_nome_projeto.setText(nome_base)
                cfg["rotulo_x"] = col_x_name
                cfg["rotulo_y"] = col_y_name
                min_x = float(np.nanfloor(df_disp["X"].min())) if not df_disp["X"].isna().all() else 0.0
                max_x = float(np.nanceil(df_disp["X"].max())) if not df_disp["X"].isna().all() else 10.0
                min_y = float(np.nanfloor(df_disp["Y"].min())) if not df_disp["Y"].isna().all() else 0.0
                max_y = float(np.nanceil(df_disp["Y"].max())) if not df_disp["Y"].isna().all() else 10.0
                self.sidebar.carregar_config(cfg, "dispersao")
                self.table_widget.carregar_dados_e_meta(
                    "dispersao",
                    df_disp,
                    nome_base,
                    f"{col_x_name} x {col_y_name}",
                    min_y,
                    max_y,
                    cfg,
                    min_x=min_x,
                    max_x=max_x,
                )
                self._ao_carregar_projeto()
                self.atualizar_grafico()
                self.status_bar.showMessage(f"Planilha '{os.path.basename(caminho)}' importada com sucesso (Dispersão X vs Y).")
            else:
                QMessageBox.warning(
                    self,
                    "Colunas Não Reconhecidas",
                    "A planilha deve conter 4 colunas para Linhas (Pontos, Manha, Tarde, Noite) "
                    "ou 2 a 3 colunas para Dispersão (Ponto, X, Y).",
                )
        except Exception as e:
            logger.exception("Erro ao ler planilha")
            QMessageBox.critical(self, "Erro ao Ler Planilha", str(e))

    def _exportar_planilha_excel(self, caminho: str):
        # Import tardio: o openpyxl só é carregado quando o usuário exporta para Excel
        from core.excel_exporter import (
            gerar_excel_barras_bytes,
            gerar_excel_dispersao_bytes,
            gerar_excel_linhas_bytes,
        )

        try:
            df = self.table_widget.obter_dataframe_atual()
            meta = self.table_widget.obter_metadados()
            if self.tipo_grafico_atual == "linhas":
                excel_bytes = gerar_excel_linhas_bytes(
                    df=df,
                    titulo_dia=meta["titulo_dia"],
                    titulo_grafico=meta["titulo_grafico"],
                    min_y=meta["min_y"],
                    max_y=meta["max_y"],
                )
            elif self.tipo_grafico_atual == "dispersao":
                excel_bytes = gerar_excel_dispersao_bytes(
                    df=df,
                    titulo_tabela=meta["titulo_dia"],
                    titulo_grafico=meta["titulo_grafico"],
                    rotulo_x=meta["rotulo_x"],
                    rotulo_y=meta["rotulo_y"],
                    min_x=meta.get("min_x", 0.0),
                    max_x=meta.get("max_x", 0.0),
                    min_y=meta["min_y"],
                    max_y=meta["max_y"],
                )
            else:
                rotulos_legenda = {
                    "Bosque": meta["rotulo_s1"],
                    "Desvio_Bosque": meta["rotulo_s2"],
                    "Estacionamento": meta["rotulo_s3"],
                    "Desvio_Estacionamento": meta["rotulo_s4"],
                }
                excel_bytes = gerar_excel_barras_bytes(
                    df=df,
                    titulo_tabela=meta["titulo_dia"],
                    titulo_grafico=meta["titulo_grafico"],
                    rotulo_x=meta["rotulo_x"],
                    rotulo_y=meta["rotulo_y"],
                    min_y=meta["min_y"],
                    max_y=meta["max_y"],
                    rotulos_legenda=rotulos_legenda,
                )
            with open(caminho, "wb") as f:
                f.write(excel_bytes)
            QMessageBox.information(
                self, "Planilha Exportada", f"Planilha Excel com gráfico nativo salva em:\n{caminho}"
            )
        except Exception as e:
            logger.exception("Erro ao exportar planilha Excel")
            QMessageBox.critical(self, "Erro ao Exportar Planilha Excel", str(e))

    def _acionar_verificacao_atualizacao(self):
        try:
            from ui.update_dialog import UpdateDialog
            dlg = UpdateDialog(self)
            dlg.exec()
        except ImportError:
            QMessageBox.information(
                self,
                "Atualizador GitHub",
                "O cliente de atualização automática via GitHub (Igorhls/vespera-sci) "
                "será conectado na Etapa 3.",
            )

    def _mostrar_sobre(self):
        QMessageBox.about(
            self,
            "Sobre o Vespera Sci",
            f"<h3>Vespera Sci — Versão {self._rotulo_versao()}</h3>"
            "<p><b>Estúdio Científico de Análise de Dados e Gráficos</b></p>"
            "<p>Plataforma desktop científica para análise de dados experimentais, "
            "estatística descritiva e produção de figuras no padrão OriginLab Pro / ABNT.</p>"
            "<p>Repositório: <a href='https://github.com/Igorhls/vespera-sci'>"
            "github.com/Igorhls/vespera-sci</a></p>",
        )
