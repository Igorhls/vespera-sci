"""
Widget de edição tabular de dados experimentais com atalhos de produtividade:
- Colagem direta Ctrl+V no grid (estilo Excel/Google Sheets)
- Histórico de Desfazer/Refazer (Ctrl+Z / Ctrl+Y)
- Destaque visual suave em amarelo âmbar para células vazias / NaN
- Suporte completo a Linhas, Barras, Dispersão e Boxplot
"""

import numpy as np
import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from vespera.config.presets import PRESETS_BARRAS, PRESETS_BOXPLOT
from vespera.core.sanitizer import (
    calcular_estatisticas_boxplot,
    calcular_estatisticas_serie,
    calcular_regressao_linear,
    corrigir_escala_valor,
    detectar_escala_suspeita,
    formatar_numero_ptbr,
    sanitizar_dados_barras,
    sanitizar_dados_dispersao,
    sanitizar_dados_tabela,
)
from vespera.gui.design import Esp, Fonte
from vespera.gui.icons import get_icon


def formatar_celula(valor: float, fmt_dec: str) -> str:
    """Formata o valor para a célula sem descartar precisão (27.4 -> '27,4'; 27.35 -> '27,35')."""
    texto = fmt_dec.format(valor)
    if float(texto) != valor:
        texto = f"{valor:.12g}"
    return texto.replace(".", ",")


class VesperaTable(QTableWidget):
    """QTableWidget aprimorado com interceptação de atalhos Ctrl+V, Ctrl+Z e Ctrl+Y."""

    pasteRequested = Signal(str)
    undoRequested = Signal()
    redoRequested = Signal()

    def keyPressEvent(self, event):
        # Atalho de Colar Direto (Ctrl+V ou Shift+Insert)
        if event.matches(QKeySequence.Paste) or (
            event.modifiers() & Qt.ControlModifier and event.key() == Qt.Key_V
        ):
            texto = QApplication.clipboard().text()
            if texto:
                self.pasteRequested.emit(texto)
                return

        # Atalho de Desfazer (Ctrl+Z)
        elif event.matches(QKeySequence.Undo) or (
            event.modifiers() & Qt.ControlModifier
            and event.key() == Qt.Key_Z
            and not (event.modifiers() & Qt.ShiftModifier)
        ):
            self.undoRequested.emit()
            return

        # Atalho de Refazer (Ctrl+Y ou Ctrl+Shift+Z)
        elif (
            event.matches(QKeySequence.Redo)
            or (event.modifiers() & Qt.ControlModifier and event.key() == Qt.Key_Y)
            or (
                event.modifiers() & Qt.ControlModifier
                and event.key() == Qt.Key_Z
                and (event.modifiers() & Qt.ShiftModifier)
            )
        ):
            self.redoRequested.emit()
            return

        super().keyPressEvent(event)


class DataTableWidget(QWidget):
    """Painel central moderno com abas separadas para dados, estatísticas e ferramentas."""

    dataOrMetaChanged = Signal()
    hideRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._updating_ui = False
        self.tipo_grafico = "linhas"
        # Sem largura mínima própria: o painel da esquerda pode ter 300 px, e um mínimo maior aqui
        # fazia a tabela passar da borda e ficar escondida embaixo da área do gráfico.

        # Pilhas de histórico para Desfazer / Refazer
        self._undo_stack = []
        self._redo_stack = []
        self._last_saved_state = None

        self.df_linhas = pd.DataFrame(columns=["Pontos", "Manha", "Tarde", "Noite"])
        self.df_barras = pd.DataFrame(
            columns=["Mes", "Bosque", "Desvio_Bosque", "Estacionamento", "Desvio_Estacionamento"]
        )
        self.df_dispersao = pd.DataFrame(columns=["Ponto", "X", "Y"])
        self.df_boxplot = PRESETS_BOXPLOT["Distribuição Térmica — Bosque vs. Estacionamento"]["df"].copy()

        self._build_ui()

    def _build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(Esp.S, Esp.S, Esp.S, Esp.S)
        root_layout.setSpacing(Esp.S)

        # Sistema de Abas Principal da Área de Dados
        self.tabs = QTabWidget()
        # Ocultar o painel: botão da barra superior ou Ctrl+T

        root_layout.addWidget(self.tabs, stretch=1)

        # ===================================================================
        # ABA 1: Matriz de Dados (Tabela + Metadados Compactos)
        # ===================================================================
        tab_dados = QWidget()
        layout_dados = QVBoxLayout(tab_dados)
        layout_dados.setContentsMargins(Esp.S, Esp.S, Esp.S, Esp.S)
        layout_dados.setSpacing(Esp.S)

        # 1. Card Superior Compacto de Metadados
        meta_card = QFrame()
        meta_card.setObjectName("cardPanel")
        grid_meta = QGridLayout(meta_card)
        grid_meta.setContentsMargins(Esp.M, Esp.S, Esp.M, Esp.S)
        grid_meta.setHorizontalSpacing(Esp.S)
        grid_meta.setVerticalSpacing(Esp.S)
        grid_meta.setColumnStretch(1, 1)
        grid_meta.setColumnStretch(3, 1)

        self.lbl_tit_dia = QLabel("Identificador")
        self.txt_titulo_dia = QLineEdit()
        self.txt_titulo_dia.setPlaceholderText("Ex: Dia 14 de Agosto")
        self.txt_titulo_dia.textChanged.connect(self._on_meta_changed)

        self.lbl_tit_graf = QLabel("Título")
        self.lbl_tit_graf.setToolTip("Título no gráfico (vazio = sem título)")
        self.txt_titulo_grafico = QLineEdit()
        self.txt_titulo_grafico.setPlaceholderText("Opcional (vazio = sem título)")
        self.txt_titulo_grafico.textChanged.connect(self._on_meta_changed)

        grid_meta.addWidget(self.lbl_tit_dia, 0, 0)
        grid_meta.addWidget(self.txt_titulo_dia, 0, 1)
        grid_meta.addWidget(self.lbl_tit_graf, 0, 2)
        grid_meta.addWidget(self.txt_titulo_grafico, 0, 3)

        self.txt_rotulo_x = QLineEdit()
        self.txt_rotulo_x.setPlaceholderText("Texto abaixo do eixo X (ou vazio)")
        self.txt_rotulo_x.textChanged.connect(self._on_meta_changed)
        self.txt_rotulo_y = QLineEdit()
        self.txt_rotulo_y.setPlaceholderText("Texto ao lado do eixo Y (ex: Ta (°C))")
        self.txt_rotulo_y.textChanged.connect(self._on_meta_changed)

        grid_meta.addWidget(QLabel("Eixo X"), 1, 0)
        grid_meta.addWidget(self.txt_rotulo_x, 1, 1)
        grid_meta.addWidget(QLabel("Eixo Y"), 1, 2)
        grid_meta.addWidget(self.txt_rotulo_y, 1, 3)

        self.spn_min_y = QDoubleSpinBox()
        self.spn_min_y.setRange(-1.0e6, 1.0e6)
        self.spn_min_y.setDecimals(1)
        self.spn_min_y.setSingleStep(1.0)
        self.spn_min_y.valueChanged.connect(self._on_meta_changed)

        self.spn_max_y = QDoubleSpinBox()
        self.spn_max_y.setRange(-1.0e6, 1.0e6)
        self.spn_max_y.setDecimals(1)
        self.spn_max_y.setSingleStep(1.0)
        self.spn_max_y.valueChanged.connect(self._on_meta_changed)

        self.spn_intervalo_ticks_y = QDoubleSpinBox()
        self.spn_intervalo_ticks_y.setRange(0.0, 1.0e5)
        self.spn_intervalo_ticks_y.setDecimals(1)
        self.spn_intervalo_ticks_y.setSingleStep(1.0)
        self.spn_intervalo_ticks_y.setValue(0.0)
        self.spn_intervalo_ticks_y.setSpecialValueText("Automático")
        self.spn_intervalo_ticks_y.setToolTip("Espaçamento dos números/ticks no eixo Y (0 = Automático).")
        self.spn_intervalo_ticks_y.valueChanged.connect(self._on_meta_changed)

        grid_meta.addWidget(QLabel("Limites Y"), 2, 0)
        lim_y_layout = QHBoxLayout()
        lim_y_layout.setContentsMargins(0, 0, 0, 0)
        lim_y_layout.setSpacing(Esp.S)
        self.spn_min_y.setToolTip("Mínimo do eixo Y")
        self.spn_max_y.setToolTip("Máximo do eixo Y")
        lim_y_layout.addWidget(self.spn_min_y, 1)
        lim_y_layout.addWidget(QLabel("a"))
        lim_y_layout.addWidget(self.spn_max_y, 1)
        # Limites ocupam a linha inteira: com o painel estreito, min/max dividindo a coluna com o Passo
        # ficavam sem espaço para mostrar o valor ao lado das setas
        grid_meta.addLayout(lim_y_layout, 2, 1, 1, 3)

        rotulo_passo_y = QLabel("Passo Y")
        rotulo_passo_y.setToolTip("Espaçamento dos ticks no eixo Y")
        grid_meta.addWidget(rotulo_passo_y, 3, 0)
        grid_meta.addWidget(self.spn_intervalo_ticks_y, 3, 1)

        # Controles de Limites X e Ticks X (visíveis no Modo Dispersão)
        self.lbl_lim_x = QLabel("Limites X")
        self.spn_min_x = QDoubleSpinBox()
        self.spn_min_x.setRange(-1.0e6, 1.0e6)
        self.spn_min_x.setDecimals(1)
        self.spn_min_x.setSingleStep(1.0)
        self.spn_min_x.valueChanged.connect(self._on_meta_changed)

        self.spn_max_x = QDoubleSpinBox()
        self.spn_max_x.setRange(-1.0e6, 1.0e6)
        self.spn_max_x.setDecimals(1)
        self.spn_max_x.setSingleStep(1.0)
        self.spn_max_x.valueChanged.connect(self._on_meta_changed)

        self.spn_intervalo_ticks_x = QDoubleSpinBox()
        self.spn_intervalo_ticks_x.setRange(0.0, 1.0e5)
        self.spn_intervalo_ticks_x.setDecimals(1)
        self.spn_intervalo_ticks_x.setSingleStep(0.5)
        self.spn_intervalo_ticks_x.setValue(0.0)
        self.spn_intervalo_ticks_x.setSpecialValueText("Automático")
        self.spn_intervalo_ticks_x.setToolTip("Espaçamento dos números/ticks no eixo X (0 = Automático).")
        self.spn_intervalo_ticks_x.valueChanged.connect(self._on_meta_changed)

        self.lbl_ticks_x = QLabel("Passo X")
        self.lbl_ticks_x.setToolTip("Espaçamento dos ticks no eixo X")
        self.widget_lim_x = QWidget()
        lim_x_layout = QHBoxLayout(self.widget_lim_x)
        lim_x_layout.setContentsMargins(0, 0, 0, 0)
        lim_x_layout.setSpacing(Esp.S)
        self.spn_min_x.setToolTip("Mínimo do eixo X")
        self.spn_max_x.setToolTip("Máximo do eixo X")
        lim_x_layout.addWidget(self.spn_min_x, 1)
        lim_x_layout.addWidget(QLabel("a"))
        lim_x_layout.addWidget(self.spn_max_x, 1)

        grid_meta.addWidget(self.lbl_lim_x, 4, 0)
        grid_meta.addWidget(self.widget_lim_x, 4, 1, 1, 3)
        grid_meta.addWidget(self.lbl_ticks_x, 3, 2)
        grid_meta.addWidget(self.spn_intervalo_ticks_x, 3, 3)

        self.lbl_lim_x.setVisible(False)
        self.widget_lim_x.setVisible(False)
        self.lbl_ticks_x.setVisible(False)
        self.spn_intervalo_ticks_x.setVisible(False)

        layout_dados.addWidget(meta_card)

        # 2. Configuração de nomes das séries em Modo Barras
        self.grp_rotulos_barras = QFrame()
        self.grp_rotulos_barras.setObjectName("cardPanel")
        rb_layout = QGridLayout(self.grp_rotulos_barras)
        rb_layout.setContentsMargins(Esp.M, Esp.S, Esp.M, Esp.S)
        rb_layout.setHorizontalSpacing(Esp.S)
        rb_layout.setVerticalSpacing(Esp.S)
        rb_layout.setColumnStretch(1, 1)
        rb_layout.setColumnStretch(3, 1)

        self.txt_rs1 = QLineEdit("Bosque")
        self.txt_rs2 = QLineEdit("Desvio/p")
        self.txt_rs3 = QLineEdit("Estacionamento")
        self.txt_rs4 = QLineEdit("Desvio/p")

        for i, (lbl_t, w_edit) in enumerate(
            [("Série 1", self.txt_rs1), ("Desvio 1", self.txt_rs2), ("Série 2", self.txt_rs3), ("Desvio 2", self.txt_rs4)]
        ):
            rb_layout.addWidget(QLabel(lbl_t), i // 2, (i % 2) * 2)
            rb_layout.addWidget(w_edit, i // 2, (i % 2) * 2 + 1)
            w_edit.textChanged.connect(self._on_rotulos_barras_changed)

        self.spn_espaco_subgrupos = QDoubleSpinBox()
        self.spn_espaco_subgrupos.setRange(0.0, 1.50)
        self.spn_espaco_subgrupos.setSingleStep(0.05)
        self.spn_espaco_subgrupos.setDecimals(2)
        self.spn_espaco_subgrupos.setValue(0.35)
        self.spn_espaco_subgrupos.setToolTip(
            "Espaçamento entre os pares/subgrupos de barras (ex: entre Bosque e Estacionamento)."
        )
        self.spn_espaco_subgrupos.valueChanged.connect(self._on_meta_changed)
        rb_layout.addWidget(QLabel("Entre pares"), 2, 0)
        rb_layout.addWidget(self.spn_espaco_subgrupos, 2, 1)

        self.grp_rotulos_barras.setVisible(False)
        layout_dados.addWidget(self.grp_rotulos_barras)

        # 3. Barra de Ferramentas da Tabela: ícones agrupados (linhas | séries | histórico | ajustes)
        hl_table_btns = QHBoxLayout()
        hl_table_btns.setSpacing(Esp.XS)

        def _ferramenta(icone, dica, slot):
            btn = QPushButton()
            btn.setIcon(get_icon(icone, size=16))
            btn.setObjectName("btnFerramenta")
            btn.setToolTip(dica)
            btn.setAccessibleName(dica)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(slot)
            hl_table_btns.addWidget(btn)
            return btn

        def _separador():
            sep = QFrame()
            sep.setObjectName("separadorBarra")
            sep.setFixedSize(1, 22)
            hl_table_btns.addSpacing(2)
            hl_table_btns.addWidget(sep)
            hl_table_btns.addSpacing(2)

        self.btn_add_row = _ferramenta("rows-plus", "Adicionar linha ao final", self._adicionar_linha)
        self.btn_del_row = _ferramenta("rows-minus", "Remover a linha selecionada", self._remover_linha)
        _separador()
        self.btn_add_col = _ferramenta("columns-plus", "Adicionar série (coluna) — modo Linhas", self._adicionar_coluna)
        self.btn_del_col = _ferramenta("columns-minus", "Remover a série (coluna) selecionada", self._remover_coluna)
        _separador()
        self.btn_undo = _ferramenta("undo", "Desfazer (Ctrl+Z)", self._desfazer)
        self.btn_undo.setEnabled(False)
        self.btn_redo = _ferramenta("redo", "Refazer (Ctrl+Y)", self._refazer)
        self.btn_redo.setEnabled(False)
        _separador()
        self.btn_renum = _ferramenta(
            "list-ordered", "Renumerar identificadores (P1, P2, P3...)", self._renumerar_pontos
        )
        self.btn_padronizar = _ferramenta(
            "decimal", "Uniformizar casas decimais na exibição da tabela", self._padronizar_decimais
        )

        hl_table_btns.addStretch()

        self.btn_ir_colar = QPushButton()
        self.btn_ir_colar.setIcon(get_icon("clipboard", size=16))
        self.btn_ir_colar.setObjectName("btnFerramenta")
        self.btn_ir_colar.setToolTip("Colar do Excel: importador guiado — ou cole direto na tabela com Ctrl+V")
        self.btn_ir_colar.setAccessibleName("Colar do Excel")
        self.btn_ir_colar.setCursor(Qt.PointingHandCursor)
        self.btn_ir_colar.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
        hl_table_btns.addWidget(self.btn_ir_colar)

        layout_dados.addLayout(hl_table_btns)

        # 4. Tabela de Dados Principal com Suporte a Ctrl+V Direto
        self.table = VesperaTable()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.itemChanged.connect(self._on_table_item_changed)
        self.table.pasteRequested.connect(self._colar_direto_tabela)
        self.table.undoRequested.connect(self._desfazer)
        self.table.redoRequested.connect(self._refazer)
        self.table.horizontalHeader().sectionDoubleClicked.connect(self._on_header_double_clicked)
        layout_dados.addWidget(self.table, stretch=1)

        self.tabs.addTab(tab_dados, get_icon("table", size=16), "Dados")

        # ===================================================================
        # ABA 2: Resumo Estatístico Descritivo
        # ===================================================================
        tab_stats = QWidget()
        layout_stats = QVBoxLayout(tab_stats)
        layout_stats.setContentsMargins(Esp.M, Esp.M, Esp.M, Esp.M)
        layout_stats.setSpacing(Esp.M)

        lbl_stats_head = QLabel("<b>Sumário Estatístico Descritivo das Medições</b>")
        lbl_stats_head.setStyleSheet(f"font-size: {Fonte.SUBTITULO}px;")
        layout_stats.addWidget(lbl_stats_head)

        lbl_stats_sub = QLabel(
            "Métricas calculadas em tempo real com base nos valores preenchidos na matriz de dados."
        )
        lbl_stats_sub.setObjectName("textoSuave")
        layout_stats.addWidget(lbl_stats_sub)

        self.card_stats_container = QFrame()
        self.card_stats_container.setObjectName("cardPanel")
        stats_box_layout = QVBoxLayout(self.card_stats_container)
        stats_box_layout.setContentsMargins(Esp.L, Esp.L, Esp.L, Esp.L)

        self.lbl_stats = QLabel("Sem dados numéricos na tabela.")
        self.lbl_stats.setWordWrap(True)
        self.lbl_stats.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_stats.setStyleSheet(f"font-size: {Fonte.CORPO}px; line-height: 1.6;")
        stats_box_layout.addWidget(self.lbl_stats)

        layout_stats.addWidget(self.card_stats_container)

        btn_copiar_stats = QPushButton("Copiar resumo")
        btn_copiar_stats.setIcon(get_icon("clipboard", size=16))
        btn_copiar_stats.setCursor(Qt.PointingHandCursor)
        btn_copiar_stats.clicked.connect(self._copiar_resumo_estatistico)
        layout_stats.addWidget(btn_copiar_stats)

        layout_stats.addStretch()
        self.tabs.addTab(tab_stats, get_icon("activity", size=16), "Estatística")

        # ===================================================================
        # ABA 3: Calculadora Rápida
        # ===================================================================
        tab_calc = QWidget()
        layout_calc = QVBoxLayout(tab_calc)
        layout_calc.setContentsMargins(Esp.M, Esp.M, Esp.M, Esp.M)
        layout_calc.setSpacing(Esp.M)

        lbl_calc_head = QLabel("<b>Calculadora de Média e Desvio Padrão Amostral</b>")
        lbl_calc_head.setStyleSheet(f"font-size: {Fonte.SUBTITULO}px;")
        layout_calc.addWidget(lbl_calc_head)

        lbl_calc_sub = QLabel(
            "Digite ou cole números avulsos separados por espaço, vírgula ou ponto-e-vírgula para obter Média e Desvio Padrão (s)."
        )
        lbl_calc_sub.setWordWrap(True)
        lbl_calc_sub.setObjectName("textoSuave")
        layout_calc.addWidget(lbl_calc_sub)

        self.txt_calc_input = QLineEdit()
        self.txt_calc_input.setPlaceholderText("Ex: 26,2 26,5 26,9 27,2 27,4 27,1")
        self.txt_calc_input.setMinimumHeight(34)
        self.txt_calc_input.textChanged.connect(self._atualizar_calculadora)
        layout_calc.addWidget(self.txt_calc_input)

        calc_result_card = QFrame()
        calc_result_card.setObjectName("cardPanel")
        crc_layout = QVBoxLayout(calc_result_card)
        crc_layout.setContentsMargins(Esp.L, Esp.L, Esp.L, Esp.L)

        self.lbl_calc_result = QLabel("Digite ao menos 2 valores acima para calcular.")
        self.lbl_calc_result.setStyleSheet(f"font-size: {Fonte.CORPO}px; font-weight: 500;")
        self.lbl_calc_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        crc_layout.addWidget(self.lbl_calc_result)
        layout_calc.addWidget(calc_result_card)

        layout_calc.addStretch()
        self.tabs.addTab(tab_calc, get_icon("calculator", size=16), "Calculadora")

        # ===================================================================
        # ABA 4: Importador Direto do Excel
        # ===================================================================
        tab_paste = QWidget()
        layout_paste = QVBoxLayout(tab_paste)
        layout_paste.setContentsMargins(Esp.M, Esp.M, Esp.M, Esp.M)
        layout_paste.setSpacing(Esp.M)

        lbl_paste_head = QLabel("<b>Importar Bloco de Dados do Excel (Ctrl+C ➔ Ctrl+V)</b>")
        lbl_paste_head.setStyleSheet(f"font-size: {Fonte.SUBTITULO}px;")
        layout_paste.addWidget(lbl_paste_head)

        lbl_paste_sub = QLabel(
            "Selecione uma faixa de células no Excel, pressione Ctrl+C e cole abaixo. "
            "Vírgulas decimais brasileiras e números inteiros colados são corrigidos automaticamente."
        )
        lbl_paste_sub.setWordWrap(True)
        lbl_paste_sub.setObjectName("textoSuave")
        layout_paste.addWidget(lbl_paste_sub)

        hl_dest = QHBoxLayout()
        self.lbl_destino = QLabel("<b>Destino das Colunas:</b>")
        self.cmb_destino_colar = QComboBox()
        self.cmb_destino_colar.addItems([
            "Apenas Manhã",
            "Apenas Tarde",
            "Apenas Noite",
            "Manhã, Tarde e Noite (3 colunas)",
            "Tabela Completa (Pontos + 3 colunas)",
        ])
        hl_dest.addWidget(self.lbl_destino)
        hl_dest.addWidget(self.cmb_destino_colar, stretch=1)
        layout_paste.addLayout(hl_dest)

        self.txt_paste = QPlainTextEdit()
        self.txt_paste.setPlaceholderText("Cole aqui os dados copiados do Excel (Ctrl+V)...")
        self.txt_paste.setMinimumHeight(150)
        layout_paste.addWidget(self.txt_paste, stretch=1)

        btn_aplicar_paste = QPushButton("Aplicar na tabela")
        btn_aplicar_paste.setIcon(get_icon("check", color="#ffffff", size=16))
        btn_aplicar_paste.setObjectName("btnSuccess")
        btn_aplicar_paste.setCursor(Qt.PointingHandCursor)
        btn_aplicar_paste.setMinimumHeight(36)
        btn_aplicar_paste.clicked.connect(self._aplicar_colagem_excel)
        layout_paste.addWidget(btn_aplicar_paste)

        self.tabs.addTab(tab_paste, get_icon("clipboard", size=16), "Colar")

        # Rótulos para compatibilidade legada
        self.lbl_secao = QLabel()
        self.btn_toggle_paste = QPushButton()
        self.grp_paste = QWidget()

    # -----------------------------------------------------------------------
    # Sistema de Histórico: Desfazer / Refazer (Undo / Redo)
    # -----------------------------------------------------------------------
    def _push_undo_state(self):
        df_atual = self.obter_dataframe_atual()
        if not self._undo_stack or not self._undo_stack[-1].equals(df_atual):
            self._undo_stack.append(df_atual.copy())
            if len(self._undo_stack) > 60:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
            self._update_undo_redo_buttons()

    def _desfazer(self):
        if not self._undo_stack:
            return
        df_atual = self.obter_dataframe_atual()
        self._redo_stack.append(df_atual.copy())
        df_restaurado = self._undo_stack.pop()
        self._restaurar_dataframe(df_restaurado)
        self._update_undo_redo_buttons()

    def _refazer(self):
        if not self._redo_stack:
            return
        df_atual = self.obter_dataframe_atual()
        self._undo_stack.append(df_atual.copy())
        df_restaurado = self._redo_stack.pop()
        self._restaurar_dataframe(df_restaurado)
        self._update_undo_redo_buttons()

    def _update_undo_redo_buttons(self):
        self.btn_undo.setEnabled(len(self._undo_stack) > 0)
        self.btn_redo.setEnabled(len(self._redo_stack) > 0)

    def _restaurar_dataframe(self, df: pd.DataFrame):
        self._updating_ui = True
        if self.tipo_grafico == "linhas":
            self.df_linhas = df.copy()
        elif self.tipo_grafico == "barras":
            self.df_barras = df.copy()
        elif self.tipo_grafico == "dispersao":
            self.df_dispersao = df.copy()
        else:
            self.df_boxplot = df.copy()
        self._updating_ui = False
        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    # -----------------------------------------------------------------------
    # Colagem Direta no Grid (Ctrl+V)
    # -----------------------------------------------------------------------
    def _colar_direto_tabela(self, texto: str):
        linhas = [l.strip() for l in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n") if l.strip()]
        if not linhas:
            return

        self._push_undo_state()

        r_start = max(0, self.table.currentRow())
        c_start = max(0, self.table.currentColumn())

        # Se houver apenas números e o usuário estiver na coluna 0 (ID), iniciar na coluna 1
        primeira_linha = linhas[0]
        delimitador = "\t" if "\t" in primeira_linha else (";" if ";" in primeira_linha else ",")
        partes_primeira = [p.strip() for p in primeira_linha.split(delimitador)]
        try:
            float(partes_primeira[0].replace(",", "."))
            e_puramente_numerico = True
        except ValueError:
            e_puramente_numerico = False

        if e_puramente_numerico and c_start == 0 and len(partes_primeira) < self.table.columnCount():
            c_start = 1

        total_linhas_necessarias = r_start + len(linhas)
        while self.table.rowCount() < total_linhas_necessarias:
            self._adicionar_linha()

        celulas = []
        for i_row, linha in enumerate(linhas):
            curr_r = r_start + i_row
            delimitador = "\t" if "\t" in linha else (";" if ";" in linha else ",")
            valores = [v.strip() for v in linha.split(delimitador)]
            for i_col, val in enumerate(valores):
                curr_c = c_start + i_col
                if curr_c >= self.table.columnCount():
                    break
                celulas.append((curr_r, curr_c, val))

        corrigir = self._confirmar_correcao_escala([v for _, c, v in celulas if c > 0])

        self._updating_ui = True
        for curr_r, curr_c, val in celulas:
            if curr_c > 0:
                try:
                    v_num = float(val.replace(",", "."))
                    if corrigir:
                        v_num = corrigir_escala_valor(v_num, self._limite_escala())
                    val = f"{v_num:.12g}".replace(".", ",")
                except ValueError:
                    pass
            item = self.table.item(curr_r, curr_c)
            if not item:
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(curr_r, curr_c, item)
            item.setText(val)

        self._updating_ui = False
        self._ler_dataframe_da_tabela()
        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _limite_escala(self) -> float:
        return 100.0 if self.tipo_grafico == "barras" else 60.0

    def _confirmar_correcao_escala(self, textos) -> bool:
        """
        Pergunta ao usuário se deve desfazer a perda da vírgula decimal (274 -> 27,4).
        Só é oferecido quando o bloco colado não tem nenhum separador decimal e há valores na faixa suspeita.
        """
        if self.tipo_grafico == "dispersao":
            return False
        if not detectar_escala_suspeita(textos, self._limite_escala()):
            return False
        resp = QMessageBox.question(
            self,
            "Possível perda da vírgula decimal",
            "Os valores colados não têm separador decimal e alguns parecem estar multiplicados "
            "por 10 ou 100 (ex: 274 em vez de 27,4).\n\n"
            "Deseja dividir esses valores automaticamente?\n"
            "Escolha 'Não' se os números já estão corretos (ex: pressão em hPa, CO₂ em ppm).",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return resp == QMessageBox.Yes

    def _copiar_resumo_estatistico(self):
        txt = self.lbl_stats.text().replace("<br>", "\n").replace("<b>", "").replace("</b>", "").replace("&nbsp;", " ")
        QApplication.clipboard().setText(txt)

    def _toggle_paste_box(self, checked: bool):
        self.tabs.setCurrentIndex(3 if checked else 0)

    def configurar_modo(self, tipo_grafico: str):
        self._updating_ui = True
        self.tipo_grafico = tipo_grafico
        is_linhas = tipo_grafico == "linhas"
        is_barras = tipo_grafico == "barras"
        is_dispersao = tipo_grafico == "dispersao"

        self.grp_rotulos_barras.setVisible(is_barras)
        self.lbl_destino.setVisible(is_linhas)
        self.cmb_destino_colar.setVisible(is_linhas)

        self.lbl_lim_x.setVisible(is_dispersao)
        self.widget_lim_x.setVisible(is_dispersao)
        self.lbl_ticks_x.setVisible(is_dispersao)
        self.spn_intervalo_ticks_x.setVisible(is_dispersao)

        if is_linhas:
            self.lbl_tit_dia.setText("Identificador")
            self._configurar_botao_renumerar("list-ordered", "Renumerar identificadores (P1, P2, P3...)")
            self.txt_paste.setPlaceholderText("Cole aqui os dados copiados do Excel...")
        elif is_barras:
            self.lbl_tit_dia.setText("Variável")
            self._configurar_botao_renumerar("refresh", "Restaurar os dados do modelo TA (substitui a tabela atual)")
            self.txt_paste.setPlaceholderText(
                "Agosto\t27,32\t2,3\t28,5\t4,87\nDezembro\t28,6\t1,42\t29,4\t2,19"
            )
        elif is_dispersao:
            self.lbl_tit_dia.setText("Variáveis")
            self._configurar_botao_renumerar("list-ordered", "Renumerar pontos (P1, P2, P3...)")
            self.txt_paste.setPlaceholderText(
                "Cole dados de 2 colunas (X e Y) ou 3 colunas (Ponto, X, Y):\n34,2\t35,4\n34,7\t36,4\n34,9\t36,4\n..."
            )
        else:
            self.lbl_tit_dia.setText("Identificador")
            self._configurar_botao_renumerar("list-ordered", "Renumerar amostras (P1, P2, P3...)")
            self.txt_paste.setPlaceholderText(
                "Cole colunas de medições contínuas:\nP1\t26,2\t28,5\nP2\t26,5\t29,0\n..."
            )

        self._updating_ui = False
        self._popular_tabela()
        self.atualizar_sumario_estatistico()

    def carregar_dados_e_meta(
        self,
        tipo_grafico: str,
        df: pd.DataFrame,
        titulo_dia: str,
        titulo_grafico: str,
        min_y: float,
        max_y: float,
        cfg: dict,
    ):
        self._updating_ui = True
        self.tipo_grafico = tipo_grafico
        if tipo_grafico == "linhas":
            self.df_linhas = df.copy()
        elif tipo_grafico == "barras":
            self.df_barras = df.copy()
        elif tipo_grafico == "dispersao":
            self.df_dispersao = df.copy()
        else:
            self.df_boxplot = df.copy()

        self.txt_titulo_dia.setText(str(titulo_dia or ""))
        self.txt_titulo_grafico.setText(str(titulo_grafico or ""))
        self.txt_rotulo_x.setText(str(cfg.get("rotulo_x", "Pontos" if tipo_grafico == "linhas" else ("TA" if tipo_grafico == "barras" else ("Ambientes" if tipo_grafico == "boxplot" else "URA (%)")))))
        self.txt_rotulo_y.setText(str(cfg.get("rotulo_y", "Temperatura do ar (°C)")))
        self.spn_min_y.setValue(float(min_y if min_y is not None else (34.5 if tipo_grafico == "dispersao" else 20.0)))
        self.spn_max_y.setValue(float(max_y if max_y is not None else (38.0 if tipo_grafico == "dispersao" else 36.0)))
        self.spn_intervalo_ticks_y.setValue(float(cfg.get("intervalo_ticks_y", 0.0)))

        min_x_val = cfg.get("min_x")
        max_x_val = cfg.get("max_x")
        if min_x_val is not None:
            self.spn_min_x.setValue(float(min_x_val))
        elif tipo_grafico == "dispersao" and "X" in df.columns and len(df["X"].dropna()) > 0:
            self.spn_min_x.setValue(float(df["X"].dropna().min()))
        else:
            self.spn_min_x.setValue(34.0)

        if max_x_val is not None:
            self.spn_max_x.setValue(float(max_x_val))
        elif tipo_grafico == "dispersao" and "X" in df.columns and len(df["X"].dropna()) > 0:
            self.spn_max_x.setValue(float(df["X"].dropna().max()))
        else:
            self.spn_max_x.setValue(37.0)

        self.spn_intervalo_ticks_x.setValue(float(cfg.get("intervalo_ticks_x", 0.0)))

        self.txt_rs1.setText(str(cfg.get("rotulo_s1", "Bosque")))
        self.txt_rs2.setText(str(cfg.get("rotulo_s2", "Desvio/p")))
        self.txt_rs3.setText(str(cfg.get("rotulo_s3", "Estacionamento")))
        self.txt_rs4.setText(str(cfg.get("rotulo_s4", "Desvio/p")))
        self.spn_espaco_subgrupos.setValue(float(cfg.get("espaco_subgrupos_barras", 0.35)))
        self._updating_ui = False

        self.configurar_modo(tipo_grafico)

    def _popular_tabela(self):
        self._updating_ui = True
        self.table.clear()

        if self.tipo_grafico == "linhas":
            df = self.df_linhas
            colunas_internas = list(df.columns)
            if colunas_internas == ["Pontos", "Manha", "Tarde", "Noite"]:
                cabecalhos = ["Pontos", "Manhã (°C)", "Tarde (°C)", "Noite (°C)"]
            else:
                cabecalhos = []
                for idx_c, col in enumerate(colunas_internas):
                    if idx_c == 0:
                        cabecalhos.append(col)
                    elif col in ["Manha", "Tarde", "Noite"]:
                        lbl_m = {"Manha": "Manhã (°C)", "Tarde": "Tarde (°C)", "Noite": "Noite (°C)"}
                        cabecalhos.append(lbl_m[col])
                    else:
                        cabecalhos.append(col)
            fmt_dec = "{:.1f}"
        elif self.tipo_grafico == "barras":
            df = self.df_barras
            colunas_internas = ["Mes", "Bosque", "Desvio_Bosque", "Estacionamento", "Desvio_Estacionamento"]
            cabecalhos = [
                "Mês",
                self.txt_rs1.text() or "Bosque",
                self.txt_rs2.text() or "Desvio/p",
                self.txt_rs3.text() or "Estacionamento",
                self.txt_rs4.text() or "Desvio/p",
            ]
            fmt_dec = "{:.2f}"
        elif self.tipo_grafico == "dispersao":
            df = self.df_dispersao
            colunas_internas = ["Ponto", "X", "Y"]
            nom_x = self.txt_rotulo_x.text().strip() or "X"
            nom_y = self.txt_rotulo_y.text().strip() or "Y"
            cabecalhos = ["Ponto", f"X ({nom_x})", f"Y ({nom_y})"]
            fmt_dec = "{:.2f}"
        else:
            df = self.df_boxplot
            colunas_internas = list(df.columns)
            cabecalhos = [f"{c} (°C)" if c.lower() not in ["ponto", "pontos", "id"] else c for c in colunas_internas]
            fmt_dec = "{:.2f}"

        self.table.setColumnCount(len(colunas_internas))
        self.table.setHorizontalHeaderLabels(cabecalhos)
        self.table.setRowCount(len(df))

        # Cor de destaque suave para valores ausentes / NaN (Amber 100)
        cor_nan = QColor(254, 243, 199, 210)

        for r_idx in range(len(df)):
            for c_idx, col_name in enumerate(colunas_internas):
                val = df.iloc[r_idx].get(col_name, "")
                e_vazio_ou_nan = pd.isna(val) or val == ""
                if c_idx == 0:
                    texto = "" if e_vazio_ou_nan else str(val)
                else:
                    if e_vazio_ou_nan:
                        texto = ""
                    else:
                        try:
                            texto = formatar_celula(float(val), fmt_dec)
                        except (ValueError, TypeError):
                            texto = str(val)
                item = QTableWidgetItem(texto)
                item.setTextAlignment(Qt.AlignCenter)

                # Destaque visual âmbar em células numéricas com NaN / ausentes
                if c_idx > 0 and (e_vazio_ou_nan or texto == ""):
                    item.setBackground(cor_nan)
                    item.setToolTip("Dado ausente (NaN / Vazio)")

                self.table.setItem(r_idx, c_idx, item)

        self._updating_ui = False

    def _ler_dataframe_da_tabela(self) -> pd.DataFrame:
        rows = self.table.rowCount()
        if self.tipo_grafico == "linhas":
            colunas = list(self.df_linhas.columns)
        elif self.tipo_grafico == "barras":
            colunas = ["Mes", "Bosque", "Desvio_Bosque", "Estacionamento", "Desvio_Estacionamento"]
        elif self.tipo_grafico == "dispersao":
            colunas = ["Ponto", "X", "Y"]
        else:
            colunas = list(self.df_boxplot.columns)

        dados = []
        for r in range(rows):
            linha = {}
            for c, col_name in enumerate(colunas):
                item = self.table.item(r, c)
                txt = item.text().strip() if item else ""
                if c == 0:
                    padrao_id = f"P{r+1}" if self.tipo_grafico in ["linhas", "dispersao", "boxplot"] else f"Mês {r+1}"
                    linha[col_name] = txt or padrao_id
                else:
                    if not txt:
                        linha[col_name] = np.nan
                    else:
                        try:
                            linha[col_name] = float(txt.replace(",", "."))
                        except ValueError:
                            linha[col_name] = np.nan
            dados.append(linha)

        df_lido = pd.DataFrame(dados, columns=colunas)
        if self.tipo_grafico == "linhas":
            df_san, _ = sanitizar_dados_tabela(df_lido)
            self.df_linhas = df_san
            return df_san
        elif self.tipo_grafico == "barras":
            df_san, _ = sanitizar_dados_barras(df_lido)
            self.df_barras = df_san
            return df_san
        elif self.tipo_grafico == "dispersao":
            df_san, _ = sanitizar_dados_dispersao(df_lido)
            self.df_dispersao = df_san
            return df_san
        else:
            self.df_boxplot = df_lido
            return df_lido

    def obter_dataframe_atual(self) -> pd.DataFrame:
        if self.tipo_grafico == "linhas":
            return self.df_linhas.copy()
        elif self.tipo_grafico == "barras":
            return self.df_barras.copy()
        elif self.tipo_grafico == "dispersao":
            return self.df_dispersao.copy()
        else:
            return self.df_boxplot.copy()

    def obter_metadados(self) -> dict:
        return {
            "titulo_dia": self.txt_titulo_dia.text(),
            "titulo_grafico": self.txt_titulo_grafico.text(),
            "rotulo_x": self.txt_rotulo_x.text(),
            "rotulo_y": self.txt_rotulo_y.text(),
            "min_y": float(self.spn_min_y.value()),
            "max_y": float(self.spn_max_y.value()),
            "intervalo_ticks_y": float(self.spn_intervalo_ticks_y.value()),
            "min_x": float(self.spn_min_x.value()),
            "max_x": float(self.spn_max_x.value()),
            "intervalo_ticks_x": float(self.spn_intervalo_ticks_x.value()),
            "rotulo_s1": self.txt_rs1.text() or "Bosque",
            "rotulo_s2": self.txt_rs2.text() or "Desvio/p",
            "rotulo_s3": self.txt_rs3.text() or "Estacionamento",
            "rotulo_s4": self.txt_rs4.text() or "Desvio/p",
            "espaco_subgrupos_barras": float(self.spn_espaco_subgrupos.value()),
        }

    def _on_table_item_changed(self, item):
        if self._updating_ui:
            return
        # Salva estado para Desfazer caso tenha havido edição real
        prev_df = self.obter_dataframe_atual()
        df_novo = self._ler_dataframe_da_tabela()
        if not prev_df.equals(df_novo):
            self._undo_stack.append(prev_df.copy())
            if len(self._undo_stack) > 60:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
            self._update_undo_redo_buttons()

        # Atualiza cor da célula caso o usuário tenha preenchido ou esvaziado
        if item and item.column() > 0:
            txt = item.text().strip()
            if not txt:
                item.setBackground(QColor(254, 243, 199, 210))
                item.setToolTip("Dado ausente (NaN / Vazio)")
            else:
                item.setData(Qt.BackgroundRole, None)
                item.setToolTip("")

        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _on_meta_changed(self):
        if not self._updating_ui:
            self.dataOrMetaChanged.emit()

    def _on_rotulos_barras_changed(self):
        if self._updating_ui:
            return
        if self.tipo_grafico == "barras":
            self.table.setHorizontalHeaderLabels([
                "Mês",
                self.txt_rs1.text() or "Bosque",
                self.txt_rs2.text() or "Desvio/p",
                self.txt_rs3.text() or "Estacionamento",
                self.txt_rs4.text() or "Desvio/p",
            ])
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()


    # -----------------------------------------------------------------------
    # Séries Dinâmicas e Início em Branco
    # -----------------------------------------------------------------------
    def _on_header_double_clicked(self, logical_index: int):
        if logical_index == 0:
            return
        if self.tipo_grafico == "linhas":
            cols = list(self.df_linhas.columns)
            if logical_index >= len(cols):
                return
            col_antiga = cols[logical_index]
            novo_nome, ok = QInputDialog.getText(
                self,
                "Renomear Série / Coluna",
                f"Digite o novo nome para a série '{col_antiga}':",
                text=str(col_antiga),
            )
            if ok and novo_nome.strip():
                nome_limpo = novo_nome.strip()
                if nome_limpo != col_antiga:
                    if nome_limpo in self.df_linhas.columns:
                        QMessageBox.warning(self, "Nome Duplicado", f"Já existe uma coluna com o nome '{nome_limpo}'.")
                        return
                    self._push_undo_state()
                    self.df_linhas.rename(columns={col_antiga: nome_limpo}, inplace=True)
                    self._popular_tabela()
                    self.atualizar_sumario_estatistico()
                    self.dataOrMetaChanged.emit()

    def _adicionar_coluna(self):
        if self.tipo_grafico != "linhas":
            QMessageBox.information(
                self,
                "Adicionar Série",
                "A criação de séries dinâmicas personalizadas está habilitada no modo Séries Temporais (Linhas).",
            )
            return
        self._push_undo_state()
        idx = 1
        while f"Série {idx}" in self.df_linhas.columns:
            idx += 1
        nova_col = f"Série {idx}"
        self.df_linhas[nova_col] = np.nan
        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _remover_coluna(self):
        if self.tipo_grafico != "linhas":
            return
        cols = list(self.df_linhas.columns)
        if len(cols) <= 2:
            QMessageBox.information(
                self,
                "Remover Série",
                "A matriz de dados deve conter ao menos uma série de medição além da coluna de identificação.",
            )
            return
        col_atual = self.table.currentColumn()
        if col_atual <= 0 or col_atual >= len(cols):
            col_atual = len(cols) - 1
        col_remover = cols[col_atual]
        resp = QMessageBox.question(
            self,
            "Confirmar Remoção de Série",
            f"Deseja realmente remover a coluna '{col_remover}' e seus dados?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resp == QMessageBox.Yes:
            self._push_undo_state()
            self.df_linhas.drop(columns=[col_remover], inplace=True)
            self._popular_tabela()
            self.atualizar_sumario_estatistico()
            self.dataOrMetaChanged.emit()

    def iniciar_em_branco(self):
        """Inicializa um projeto limpo com 10 pontos e séries vazias prontas para preenchimento."""
        self._updating_ui = True
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._update_undo_redo_buttons()
        self.tipo_grafico = "linhas"
        self.df_linhas = pd.DataFrame({
            "Pontos": [f"P{i+1}" for i in range(10)],
            "Série 1": [np.nan] * 10,
            "Série 2": [np.nan] * 10,
        })
        self.txt_titulo_dia.setText("Novo Experimento")
        self.txt_titulo_grafico.setText("")
        self.txt_rotulo_x.setText("Pontos")
        self.txt_rotulo_y.setText("Medição (unidade)")
        self.spn_min_y.setValue(0.0)
        self.spn_max_y.setValue(100.0)
        self.spn_intervalo_ticks_y.setValue(0.0)
        self._updating_ui = False
        self.configurar_modo("linhas")
        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _adicionar_linha(self):
        self._push_undo_state()
        df = self._ler_dataframe_da_tabela()
        if self.tipo_grafico == "linhas":
            col_id = df.columns[0]
            nova_dict = {col_id: f"P{len(df)+1}"}
            for c in df.columns[1:]:
                if c in ["Manha", "Tarde", "Noite"]:
                    nova_dict[c] = 25.0 if c == "Manha" else (29.0 if c == "Tarde" else 26.0)
                else:
                    nova_dict[c] = np.nan
            novo = pd.DataFrame([nova_dict])
            self.df_linhas = pd.concat([df, novo], ignore_index=True)
        elif self.tipo_grafico == "barras":
            novo = pd.DataFrame([
                {
                    "Mes": f"Mês {len(df)+1}",
                    "Bosque": 27.0,
                    "Desvio_Bosque": 2.0,
                    "Estacionamento": 28.0,
                    "Desvio_Estacionamento": 3.0,
                }
            ])
            self.df_barras = pd.concat([df, novo], ignore_index=True)
        elif self.tipo_grafico == "dispersao":
            novo = pd.DataFrame([{"Ponto": f"P{len(df)+1}", "X": 35.0, "Y": 36.0}])
            self.df_dispersao = pd.concat([df, novo], ignore_index=True)
        else:
            nova_dict = {"Ponto": f"P{len(df)+1}"}
            for c in df.columns:
                if c.lower() not in ["ponto", "pontos", "id"]:
                    nova_dict[c] = 27.5
            novo = pd.DataFrame([nova_dict])
            self.df_boxplot = pd.concat([df, novo], ignore_index=True)

        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _remover_linha(self):
        row = self.table.currentRow()
        df = self._ler_dataframe_da_tabela()
        if len(df) <= 1:
            return
        self._push_undo_state()
        idx_remover = row if row >= 0 else len(df) - 1
        df_novo = df.drop(df.index[idx_remover]).reset_index(drop=True)
        if self.tipo_grafico == "linhas":
            self.df_linhas = df_novo
        elif self.tipo_grafico == "barras":
            self.df_barras = df_novo
        elif self.tipo_grafico == "dispersao":
            self.df_dispersao = df_novo
        else:
            self.df_boxplot = df_novo

        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _configurar_botao_renumerar(self, icone: str, dica: str):
        self.btn_renum.setIcon(get_icon(icone, size=17))
        self.btn_renum.setToolTip(dica)
        self.btn_renum.setAccessibleName(dica)

    def _renumerar_pontos(self):
        if self.tipo_grafico == "barras":
            resp = QMessageBox.question(
                self,
                "Restaurar modelo TA",
                "Substituir os dados da tabela pelos valores do modelo TA?\n"
                "Você pode desfazer depois com Ctrl+Z.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if resp != QMessageBox.Yes:
                return
        self._push_undo_state()
        if self.tipo_grafico == "linhas":
            df = self._ler_dataframe_da_tabela()
            df["Pontos"] = [f"P{i+1}" for i in range(len(df))]
            self.df_linhas = df
        elif self.tipo_grafico == "barras":
            self.df_barras = PRESETS_BARRAS["TA — Média e Desvio Padrão (Agosto e Dezembro)"]["df"].copy()
            self.spn_min_y.setValue(0.0)
            self.spn_max_y.setValue(35.0)
        elif self.tipo_grafico == "dispersao":
            df = self._ler_dataframe_da_tabela()
            col_p = "Ponto" if "Ponto" in df.columns else df.columns[0]
            df[col_p] = [f"P{i+1}" for i in range(len(df))]
            self.df_dispersao = df
        else:
            df = self._ler_dataframe_da_tabela()
            col_p = "Ponto" if "Ponto" in df.columns else df.columns[0]
            df[col_p] = [f"P{i+1}" for i in range(len(df))]
            self.df_boxplot = df

        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _padronizar_decimais(self):
        self._push_undo_state()
        self._ler_dataframe_da_tabela()
        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()

    def _aplicar_colagem_excel(self):
        texto = self.txt_paste.toPlainText().strip()
        if not texto:
            return
        self._push_undo_state()
        linhas_raw = [l.strip() for l in texto.split("\n") if l.strip()]

        if self.tipo_grafico == "linhas":
            destino = self.cmb_destino_colar.currentText()
            df_temp = self.df_linhas.copy()

            if destino in ["Apenas Manhã", "Apenas Tarde", "Apenas Noite"]:
                col_alvo = "Manha" if "Manhã" in destino else ("Tarde" if "Tarde" in destino else "Noite")
                valores = []
                for l in linhas_raw:
                    val_str = l.replace(",", ".").strip()
                    try:
                        valores.append(float(val_str))
                    except ValueError:
                        valores.append(np.nan)

                if len(valores) > len(df_temp):
                    linhas_extras = len(valores) - len(df_temp)
                    novos_pontos = [f"P{len(df_temp) + i + 1}" for i in range(linhas_extras)]
                    df_extra = pd.DataFrame({
                        "Pontos": novos_pontos,
                        "Manha": [np.nan] * linhas_extras,
                        "Tarde": [np.nan] * linhas_extras,
                        "Noite": [np.nan] * linhas_extras,
                    })
                    df_temp = pd.concat([df_temp, df_extra], ignore_index=True)

                for i, v in enumerate(valores):
                    df_temp.at[i, col_alvo] = v

            elif destino == "Manhã, Tarde e Noite (3 colunas)":
                novas_linhas = []
                for l in linhas_raw:
                    partes = [p.strip().replace(",", ".") for p in l.replace(";", "\t").split("\t")]
                    nums = []
                    for p in partes[:3]:
                        try:
                            nums.append(float(p))
                        except ValueError:
                            nums.append(np.nan)
                    while len(nums) < 3:
                        nums.append(np.nan)
                    novas_linhas.append(nums)
                df_temp = pd.DataFrame(novas_linhas, columns=["Manha", "Tarde", "Noite"])
                df_temp.insert(0, "Pontos", [f"P{i+1}" for i in range(len(df_temp))])

            else:
                novas_linhas = []
                for l in linhas_raw:
                    partes = [p.strip().replace(",", ".") for p in l.replace(";", "\t").split("\t")]
                    ponto_nome = partes[0]
                    nums = []
                    for p in partes[1:4]:
                        try:
                            nums.append(float(p))
                        except ValueError:
                            nums.append(np.nan)
                    while len(nums) < 3:
                        nums.append(np.nan)
                    novas_linhas.append([ponto_nome] + nums)
                df_temp = pd.DataFrame(novas_linhas, columns=["Pontos", "Manha", "Tarde", "Noite"])

            corrigir = self._confirmar_correcao_escala(self._tokens_numericos(linhas_raw))
            self.df_linhas, _ = sanitizar_dados_tabela(df_temp, corrigir_escala=corrigir)

        elif self.tipo_grafico == "barras":
            novas_b = []
            for l in linhas_raw:
                partes = [p.strip().replace(",", ".") for p in l.replace(";", "\t").split("\t")]
                if len(partes) >= 5:
                    mes_nome = partes[0]
                    vals_num = partes[1:5]
                elif len(partes) == 4:
                    mes_nome = f"Mês {len(novas_b) + 1}"
                    vals_num = partes[:4]
                else:
                    continue
                nums = []
                for p in vals_num:
                    try:
                        nums.append(float(p))
                    except ValueError:
                        nums.append(np.nan)
                while len(nums) < 4:
                    nums.append(np.nan)
                novas_b.append([mes_nome] + nums)

            if novas_b:
                df_b = pd.DataFrame(
                    novas_b,
                    columns=["Mes", "Bosque", "Desvio_Bosque", "Estacionamento", "Desvio_Estacionamento"],
                )
                corrigir = self._confirmar_correcao_escala(self._tokens_numericos(linhas_raw))
                self.df_barras, _ = sanitizar_dados_barras(df_b, corrigir_escala=corrigir)

        elif self.tipo_grafico == "dispersao":
            novas_disp = []
            for l in linhas_raw:
                partes = [p.strip().replace(",", ".") for p in l.replace(";", "\t").split("\t") if p.strip()]
                if len(partes) >= 3:
                    p_nom = partes[0]
                    try:
                        vx = float(partes[1])
                        vy = float(partes[2])
                        novas_disp.append({"Ponto": p_nom, "X": vx, "Y": vy})
                    except ValueError:
                        pass
                elif len(partes) == 2:
                    try:
                        vx = float(partes[0])
                        vy = float(partes[1])
                        novas_disp.append({"Ponto": f"P{len(novas_disp)+1}", "X": vx, "Y": vy})
                    except ValueError:
                        pass
            if novas_disp:
                df_disp = pd.DataFrame(novas_disp)
                self.df_dispersao, _ = sanitizar_dados_dispersao(df_disp)

        else:
            novas_box = []
            cols_atuais = list(self.df_boxplot.columns)
            for l in linhas_raw:
                partes = [p.strip().replace(",", ".") for p in l.replace(";", "\t").split("\t") if p.strip()]
                p_nom = partes[0]
                linha_dados = [p_nom]
                for p in partes[1:len(cols_atuais)]:
                    try:
                        linha_dados.append(float(p))
                    except ValueError:
                        linha_dados.append(np.nan)
                while len(linha_dados) < len(cols_atuais):
                    linha_dados.append(np.nan)
                novas_box.append(linha_dados)
            if novas_box:
                df_box = pd.DataFrame(novas_box, columns=cols_atuais)
                if self._confirmar_correcao_escala(self._tokens_numericos(linhas_raw)):
                    for col in cols_atuais[1:]:
                        df_box[col] = df_box[col].map(
                            lambda v: v if pd.isna(v) else corrigir_escala_valor(float(v), self._limite_escala())
                        )
                self.df_boxplot = df_box

        self._popular_tabela()
        self.atualizar_sumario_estatistico()
        self.dataOrMetaChanged.emit()
        self.tabs.setCurrentIndex(0)

    @staticmethod
    def _tokens_numericos(linhas_raw) -> list:
        """Valores colados (excluindo a primeira coluna textual de identificação) para checar a escala."""
        tokens = []
        for l in linhas_raw:
            partes = [p.strip() for p in l.replace(";", "\t").split("\t") if p.strip()]
            for p in partes:
                try:
                    float(p.replace(",", "."))
                except ValueError:
                    continue
                tokens.append(p)
        return tokens

    def _atualizar_calculadora(self, texto: str):
        partes = [
            p.strip().replace(",", ".")
            for p in texto.replace(";", " ").replace("\t", " ").split(" ")
            if p.strip()
        ]
        nums = []
        for p in partes:
            try:
                nums.append(float(p))
            except ValueError:
                pass
        if len(nums) >= 2:
            est = calcular_estatisticas_serie(nums)
            self.lbl_calc_result.setText(
                f"<b>Média:</b> {formatar_numero_ptbr(est['media'])} &nbsp;|&nbsp; "
                f"<b>Desvio Padrão (s):</b> {formatar_numero_ptbr(est['desvio'])} &nbsp;|&nbsp; "
                f"<b>Mín:</b> {formatar_numero_ptbr(est['minimo'])} &nbsp;|&nbsp; "
                f"<b>Máx:</b> {formatar_numero_ptbr(est['maximo'])} &nbsp;|&nbsp; "
                f"<b>N:</b> {est['n']} medições"
            )
        else:
            self.lbl_calc_result.setText("Digite ao menos 2 valores acima para calcular Média e Desvio Padrão.")

    def atualizar_sumario_estatistico(self):
        if self.tipo_grafico == "linhas":
            blocos = []
            cols_series = [c for c in self.df_linhas.columns if c != self.df_linhas.columns[0]]
            label_map = {"Manha": "Manhã", "Tarde": "Tarde", "Noite": "Noite"}
            for col_s in cols_series:
                label = label_map.get(col_s, col_s)
                est = calcular_estatisticas_serie(self.df_linhas[col_s])
                if est:
                    blocos.append(
                        f"<b>{label}:</b> Média = <b>{est['media']:.2f}</b> &nbsp;|&nbsp; "
                        f"Desvio (s) = <b>{est['desvio']:.2f}</b> &nbsp;|&nbsp; "
                        f"Mín = <b>{est['minimo']:.1f}</b> &nbsp;|&nbsp; Máx = <b>{est['maximo']:.1f}</b> &nbsp;|&nbsp; "
                        f"Amplitude = <b>{est['amplitude']:.1f}</b> (N={est['n']})"
                    )
            self.lbl_stats.setText("<br><br>".join(blocos) if blocos else "Sem dados numéricos na tabela.")
        elif self.tipo_grafico == "barras":
            linhas_txt = []
            r1 = self.txt_rs1.text() or "Bosque"
            r3 = self.txt_rs3.text() or "Estacionamento"
            for _, row in self.df_barras.iterrows():
                mes = row.get("Mes", "")
                vb = formatar_numero_ptbr(row.get("Bosque"))
                db = formatar_numero_ptbr(row.get("Desvio_Bosque"))
                ve = formatar_numero_ptbr(row.get("Estacionamento"))
                de = formatar_numero_ptbr(row.get("Desvio_Estacionamento"))
                linhas_txt.append(f"<b>{mes}:</b> {r1} = <b>{vb} (±{db})</b> &nbsp;|&nbsp; {r3} = <b>{ve} (±{de})</b>")
            self.lbl_stats.setText("<br><br>".join(linhas_txt) if linhas_txt else "Sem dados na tabela.")
        elif self.tipo_grafico == "dispersao":
            col_x = "X" if "X" in self.df_dispersao.columns else self.df_dispersao.columns[1]
            col_y = "Y" if "Y" in self.df_dispersao.columns else self.df_dispersao.columns[2]
            nom_x = self.txt_rotulo_x.text().strip() or "X"
            nom_y = self.txt_rotulo_y.text().strip() or "Y"
            reg = (
                calcular_regressao_linear(self.df_dispersao[col_x], self.df_dispersao[col_y])
                if len(self.df_dispersao) >= 2
                else {}
            )
            if reg:
                txt = (
                    f"<div style='line-height: 1.6;'>"
                    f"<b style='font-size: 13px; color: #1e293b;'>Regressão Linear & Coeficiente de Determinação (R²):</b><br>"
                    f"• <b>Equação da Reta:</b> <span style='color: #2563eb; font-weight: bold;'>{reg['equacao']}</span><br>"
                    f"• <b>Coeficiente de Determinação (R²):</b> <span style='color: #059669; font-weight: bold;'>{reg['r2_formatado']}</span> "
                    f"({reg['r2']*100:.1f}% da variação de {nom_y} é explicada por {nom_x})<br>"
                    f"• <b>Correlação de Pearson (r):</b> <b>{reg['r_formatado']}</b> &nbsp;|&nbsp; Relação <b>{reg['forca']} {reg['direcao']}</b><br>"
                    f"• <b>Erro Padrão da Estimativa (Se):</b> {reg['se']:.4f} &nbsp;|&nbsp; <b>Pares Válidos (N):</b> {reg['n']}<br><br>"
                    f"<b>Estatísticas das Variáveis:</b><br>"
                    f"• <b>Variável X ({nom_x}):</b> Média = <b>{reg['media_x']:.2f}</b> (±{reg['desvio_x']:.2f}) &nbsp;|&nbsp; [Mín: {reg['min_x']:.2f} | Máx: {reg['max_x']:.2f}]<br>"
                    f"• <b>Variável Y ({nom_y}):</b> Média = <b>{reg['media_y']:.2f}</b> (±{reg['desvio_y']:.2f}) &nbsp;|&nbsp; [Mín: {reg['min_y']:.2f} | Máx: {reg['max_y']:.2f}]<br><br>"
                    f"<div style='background-color: #f1f5f9; border-left: 4px solid #3b82f6; padding: 8px 12px; border-radius: 4px; color: #1e293b;'>"
                    f"<b>Interpretação Científica:</b> {reg['interpretacao']}</div>"
                    f"</div>"
                )
                self.lbl_stats.setText(txt)
            else:
                self.lbl_stats.setText(
                    "Insira ao menos 2 pares de dados numéricos (X e Y) na tabela para calcular a Regressão Linear e o R²."
                )
        else:
            # Boxplot: Quartis, Mediana, IQR, Outliers
            blocos_box = []
            cols_num = [c for c in self.df_boxplot.columns if c.lower() not in ["ponto", "pontos", "id"]]
            for col in cols_num:
                est = calcular_estatisticas_boxplot(self.df_boxplot[col])
                if est:
                    outliers_txt = ", ".join(f"{v:.2f}" for v in est["outliers"]) if est["outliers"] else "Nenhum"
                    blocos_box.append(
                        f"<b>Ambiente / Série: {col}</b><br>"
                        f"• <b>Mediana (Q2):</b> <b>{est['mediana']:.2f} °C</b> &nbsp;|&nbsp; "
                        f"<b>Média:</b> {est['media']:.2f} °C (±{est['desvio']:.2f})<br>"
                        f"• <b>Quartis:</b> Q1 (25%) = <b>{est['q1']:.2f} °C</b> &nbsp;|&nbsp; "
                        f"Q3 (75%) = <b>{est['q3']:.2f} °C</b> &nbsp;|&nbsp; "
                        f"<b>IQR (Interquartil):</b> {est['iqr']:.2f} °C<br>"
                        f"• <b>Whiskers / Limites:</b> Mín = {est['minimo']:.1f} °C &nbsp;|&nbsp; Máx = {est['maximo']:.1f} °C<br>"
                        f"• <b>Outliers Detectados:</b> <span style='color: {'#dc2626' if est['outliers'] else '#16a34a'}; font-weight: bold;'>{outliers_txt}</span> (N={est['n']})"
                    )
            self.lbl_stats.setText("<br><br>".join(blocos_box) if blocos_box else "Sem dados numéricos suficientes para calcular estatísticas de Boxplot.")
