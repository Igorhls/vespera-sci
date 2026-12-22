"""
Design System e Folhas de Estilos QSS para o Vespera Sci Desktop.

Visual da nova interface: fundo cinza-claro neutro, cartões brancos, um único azul de destaque
e a fonte do próprio sistema (SF no macOS, Segoe UI no Windows, a padrão no Linux), que fica
nativa e não acrescenta peso ao pacote. A fonte é definida em app.py; tamanhos, espaços e cantos vêm de design.py.
"""

import os

from vespera.core.paths import diretorio_recursos
from vespera.gui.design import Esp, Fonte, Raio, Tam

# Azul de destaque usado também nos ícones (ui/icons.py) e nos botões de cor padrão
ACCENT = "#1d4ed8"
ACCENT_DARK = "#3b6ae8"
# Cinza dos ícones neutros: legível tanto no tema claro quanto no escuro
ICONE_NEUTRO = "#64748b"

THEME_LIGHT = {
    "name": "light",
    "bg_window": "#f4f5f7",
    "bg_card": "#ffffff",
    "bg_card_alt": "#f4f5f7",
    "bg_input": "#ffffff",
    "bg_hover": "#eef0f3",
    "border": "#d5dae1",
    "border_subtle": "#e2e5ea",
    "border_focus": ACCENT,
    "text_primary": "#0f172a",
    "text_secondary": "#475569",
    "text_muted": "#5b6577",
    "accent": ACCENT,
    "accent_hover": "#1e40af",
    "accent_soft": "#eef3ff",
    "accent_text": "#ffffff",
    "success": "#15803d",
    "success_hover": "#166534",
    "warning": "#b45309",
    "danger": "#b91c1c",
    "danger_hover": "#991b1b",
    "table_alt_row": "#fafbfc",
    "table_selection": "#dce6fd",
    "table_selection_text": "#1e3a8a",
    "tab_active_bg": "#ffffff",
    "tab_inactive_bg": "#ffffff",
    "tab_active_text": "#0f172a",
    "tab_inactive_text": "#5b6577",
}

THEME_DARK = {
    "name": "dark",
    "bg_window": "#0f1115",
    "bg_card": "#171a21",
    "bg_card_alt": "#1f232c",
    "bg_input": "#12151b",
    "bg_hover": "#262b35",
    "border": "#353b48",
    "border_subtle": "#262b35",
    "border_focus": "#6b8ef5",
    "text_primary": "#e8ebf0",
    "text_secondary": "#a3acba",
    "text_muted": "#8a93a3",
    "accent": ACCENT_DARK,
    "accent_hover": "#2f5bd6",
    "accent_soft": "#1c2540",
    "accent_text": "#ffffff",
    "success": "#22c55e",
    "success_hover": "#16a34a",
    "warning": "#fbbf24",
    "danger": "#f87171",
    "danger_hover": "#ef4444",
    "table_alt_row": "#1a1e26",
    "table_selection": "#1e3a8a",
    "table_selection_text": "#eff6ff",
    "tab_active_bg": "#171a21",
    "tab_inactive_bg": "#171a21",
    "tab_active_text": "#e8ebf0",
    "tab_inactive_text": "#8a93a3",
}


def build_palette(theme: dict):
    """Paleta Qt do tema. Sem ela o app herda a do sistema (ex.: macOS em modo escuro com o app
    no tema claro) e os ícones da barra do matplotlib e as setas dos campos ficam invisíveis."""
    from PySide6.QtGui import QColor, QPalette

    pal = QPalette()
    cores = {
        QPalette.Window: theme["bg_window"],
        QPalette.WindowText: theme["text_primary"],
        QPalette.Base: theme["bg_input"],
        QPalette.AlternateBase: theme["table_alt_row"],
        QPalette.Text: theme["text_primary"],
        QPalette.PlaceholderText: theme["text_muted"],
        QPalette.Button: theme["bg_card"],
        QPalette.ButtonText: theme["text_primary"],
        QPalette.ToolTipBase: theme["text_primary"],
        QPalette.ToolTipText: theme["bg_card"],
        QPalette.Highlight: theme["accent"],
        QPalette.HighlightedText: theme["accent_text"],
        QPalette.Link: theme["accent"],
        QPalette.Mid: theme["border"],
        QPalette.Midlight: theme["border_subtle"],
    }
    for papel, cor in cores.items():
        pal.setColor(papel, QColor(cor))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(theme["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(theme["text_muted"]))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(theme["text_muted"]))
    return pal


def build_qss(theme: dict) -> str:
    """Gera a folha de estilos QSS com base no dicionário do tema."""
    # Caminho absoluto: no app instalado o diretório atual não é a pasta do projeto
    check_svg = os.path.join(diretorio_recursos(), "assets", "icons", "check-white.svg").replace("\\", "/")
    return f"""
    * {{
        font-size: {Fonte.CORPO}px;
        color: {theme['text_primary']};
    }}

    QMainWindow, QDialog, QWidget#centralWidget {{
        background-color: {theme['bg_window']};
        color: {theme['text_primary']};
    }}

    QToolTip {{
        background-color: {theme['text_primary']};
        color: {theme['bg_card']};
        border: none;
        border-radius: {Raio.PEQUENO}px;
        padding: {Esp.XS}px {Esp.S}px;
    }}

    QMenuBar {{
        background-color: {theme['bg_card']};
        color: {theme['text_primary']};
        border-bottom: 1px solid {theme['border_subtle']};
        padding: {Esp.XXS}px {Esp.S}px;
    }}
    QMenuBar::item {{
        background: transparent;
        padding: {Esp.XS}px {Esp.M}px;
        border-radius: {Raio.CONTROLE}px;
    }}
    QMenuBar::item:selected {{
        background-color: {theme['bg_hover']};
    }}

    QMenu {{
        background-color: {theme['bg_card']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
        padding: {Esp.XS}px;
    }}
    QMenu::item {{
        padding: {Esp.S}px {Esp.XL}px {Esp.S}px {Esp.M}px;
        border-radius: {Raio.CONTROLE}px;
    }}
    QMenu::item:selected {{
        background-color: {theme['accent_soft']};
        color: {theme['accent']};
    }}
    QMenu::item:disabled {{
        color: {theme['text_muted']};
    }}
    QMenu::separator {{
        height: 1px;
        background: {theme['border_subtle']};
        margin: {Esp.XS}px {Esp.S}px;
    }}

    /* Painéis e cartões: brancos, borda fina, cantos suaves */
    QFrame#cardPanel, QFrame#projBar {{
        background-color: {theme['bg_card']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
    }}
    /* Barra superior: faixa branca de ponta a ponta */
    QFrame#headerBar {{
        background-color: {theme['bg_card']};
        border: none;
        border-bottom: 1px solid {theme['border_subtle']};
        border-radius: 0px;
    }}
    QLabel#textoSuave {{
        color: {theme['text_muted']};
        font-size: {Fonte.LEGENDA}px;
    }}
    QLineEdit#campoProjeto {{
        background: transparent;
        border: 1px solid transparent;
        font-size: {Fonte.CORPO}px;
        color: {theme['text_secondary']};
        padding: {Esp.XS}px {Esp.S}px;
    }}
    QLineEdit#campoProjeto:hover {{
        border-color: {theme['border_subtle']};
    }}
    QLineEdit#campoProjeto:focus {{
        background: {theme['bg_input']};
        border-color: {theme['border_focus']};
        color: {theme['text_primary']};
    }}

    /* Marca na barra superior (leva à tela inicial) */
    QPushButton#btnMarca {{
        background: transparent;
        border: none;
        font-size: {Fonte.SUBTITULO}px;
        font-weight: 700;
        padding: {Esp.XS}px {Esp.XXS}px;
        color: {theme['text_primary']};
    }}
    QPushButton#btnMarca:hover {{
        color: {theme['accent']};
    }}
    QLabel#textoPagina {{
        font-size: {Fonte.CORPO}px;
        color: {theme['text_secondary']};
    }}

    /* Tela inicial */
    QScrollArea#telaInicial, QWidget#conteudoInicial {{
        background-color: {theme['bg_window']};
    }}
    QLabel#tituloInicial {{
        font-size: {Fonte.TITULO}px;
        font-weight: 700;
    }}
    QLabel#rotuloSecao {{
        font-size: {Fonte.ROTULO}px;
        font-weight: 600;
        letter-spacing: 1px;
        color: {theme['text_muted']};
    }}
    QPushButton#cartaoTipo {{
        background-color: {theme['bg_card']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.DESTAQUE}px;
        text-align: left;
        padding: 0px;
    }}
    QPushButton#cartaoTipo:hover {{
        border-color: {theme['accent']};
        background-color: {theme['bg_card']};
    }}
    QLabel#seloTipo {{
        background-color: {theme['accent_soft']};
        border-radius: {Raio.CARTAO}px;
    }}
    QLabel#tituloCartao {{
        font-size: {Fonte.SUBTITULO}px;
        font-weight: 600;
    }}
    /* Cartão de sugestão (arquivo solto na janela) */
    QPushButton#cartaoAcao, QPushButton#cartaoAcaoRecomendada {{
        background-color: {theme['bg_card']};
        border: 1px solid {theme['border']};
        border-radius: {Raio.CARTAO}px;
        text-align: left;
        padding: 0px;
    }}
    QPushButton#cartaoAcaoRecomendada {{
        background-color: {theme['accent_soft']};
        border: 1px solid {theme['accent']};
    }}
    QPushButton#cartaoAcao:hover, QPushButton#cartaoAcaoRecomendada:hover {{
        border-color: {theme['accent']};
    }}
    QPushButton#cartaoAcao:focus, QPushButton#cartaoAcaoRecomendada:focus {{
        border: 2px solid {theme['border_focus']};
    }}
    QLabel#seloRecomendado {{
        background-color: {theme['accent']};
        color: {theme['accent_text']};
        border-radius: {Raio.PEQUENO}px;
        padding: {Esp.XXS}px {Esp.S}px;
        font-size: {Fonte.ROTULO}px;
        font-weight: 600;
    }}
    QFrame#listaRecentes {{
        background-color: {theme['bg_card']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.DESTAQUE}px;
    }}
    QPushButton#itemRecente {{
        background: transparent;
        border: none;
        border-bottom: 1px solid {theme['border_subtle']};
        border-radius: 0px;
        text-align: left;
        padding: 0px;
    }}
    QPushButton#itemRecente:hover {{
        background-color: {theme['bg_hover']};
    }}
    QLabel#tituloRecente {{
        font-size: {Fonte.CORPO}px;
        font-weight: 600;
    }}
    QFrame#avisoAtualizacao {{
        background-color: {theme['accent_soft']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
    }}
    QLabel#textoAviso {{
        color: {theme['text_primary']};
    }}
    QPushButton#btnLink {{
        background: transparent;
        border: none;
        color: {theme['accent']};
        font-weight: 600;
        padding: {Esp.XS}px {Esp.S}px;
    }}
    QPushButton#btnLink:hover {{
        text-decoration: underline;
    }}

    /* Três áreas: painéis laterais brancos, figura sobre o fundo da janela */
    QWidget#painelEsquerdo {{
        background-color: {theme['bg_card']};
    }}
    QWidget#molduraEsquerda {{
        background-color: {theme['bg_card']};
    }}
    /* Barra de atividades: coluna de ícones à esquerda do editor */
    QFrame#barraAtividades {{
        background-color: {theme['bg_card']};
        border: none;
        border-right: 1px solid {theme['border_subtle']};
    }}
    QPushButton#btnAtividade {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: {Raio.CONTROLE}px;
        padding: 0px;
    }}
    QPushButton#btnAtividade:hover {{
        background-color: {theme['bg_hover']};
    }}
    QPushButton#btnAtividade:checked {{
        background-color: {theme['accent_soft']};
    }}
    QScrollArea#painelDireito {{
        background-color: {theme['bg_card']};
    }}
    QWidget#painelEsquerdo QTabWidget::pane, QScrollArea#painelDireito QTabWidget::pane {{
        border: none;
        border-top: 1px solid {theme['border_subtle']};
        border-radius: 0px;
    }}
    QFrame#areaFigura, QFrame#barraSeries, QFrame#secaoPainel {{
        background: transparent;
        border: none;
    }}

    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    /* Grupos: título simples, sem moldura colorida */
    QGroupBox {{
        font-weight: 600;
        font-size: {Fonte.LEGENDA}px;
        color: {theme['text_primary']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
        margin-top: 22px;
        padding: {Esp.M}px;
        background-color: {theme['bg_card']};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: {Esp.XS}px;
        top: {Esp.XXS}px;
        padding: 0 {Esp.XS}px;
        color: {theme['text_secondary']};
        background: transparent;
    }}

    /* Abas: texto com sublinhado na aba ativa */
    QTabWidget::pane {{
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
        background-color: {theme['bg_card']};
        top: -1px;
    }}
    QTabBar {{
        qproperty-drawBase: 0;
        background: transparent;
    }}
    QTabBar::tab {{
        background: transparent;
        color: {theme['tab_inactive_text']};
        font-weight: 600;
        font-size: {Fonte.LEGENDA}px;
        padding: {Esp.S}px {Esp.M}px;
        margin-right: {Esp.XXS}px;
        border: none;
        border-bottom: 2px solid transparent;
    }}
    QTabBar::tab:selected {{
        color: {theme['tab_active_text']};
        border-bottom: 2px solid {theme['accent']};
    }}
    QTabBar::tab:hover:!selected {{
        color: {theme['text_primary']};
    }}

    /* Botões: sem min-height aqui, porque no QSS ele passa por cima do setMinimumHeight dos
       cartões da tela inicial; a altura de 32 px vem do preenchimento */
    QPushButton {{
        background-color: {theme['bg_card']};
        color: {theme['text_primary']};
        border: 1px solid {theme['border']};
        border-radius: {Raio.CONTROLE}px;
        padding: {Tam.PREENCHIMENTO_CONTROLE}px {Esp.M}px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {theme['bg_hover']};
    }}
    QPushButton:pressed {{
        background-color: {theme['border_subtle']};
    }}
    QPushButton:focus {{
        border-color: {theme['border_focus']};
    }}
    QPushButton:disabled {{
        color: {theme['text_muted']};
        background-color: {theme['bg_card_alt']};
    }}

    QPushButton#btnPrimary {{
        background-color: {theme['accent']};
        color: {theme['accent_text']};
        border: 1px solid {theme['accent']};
        font-weight: 600;
    }}
    QPushButton#btnPrimary:hover {{
        background-color: {theme['accent_hover']};
        border-color: {theme['accent_hover']};
    }}

    QPushButton#btnSuccess {{
        background-color: {theme['success']};
        color: #ffffff;
        border: 1px solid {theme['success']};
        font-weight: 600;
    }}
    QPushButton#btnSuccess:hover {{
        background-color: {theme['success_hover']};
        border-color: {theme['success_hover']};
    }}

    QPushButton#btnDanger {{
        background-color: transparent;
        color: {theme['danger']};
        border: 1px solid {theme['danger']};
    }}
    QPushButton#btnDanger:hover {{
        background-color: {theme['danger']};
        color: #ffffff;
    }}

    /* Seletor segmentado (tipo de gráfico): trilho cinza, opção ativa em branco */
    QFrame#segmentTrack {{
        background-color: {theme['bg_hover']};
        border: none;
        border-radius: {Raio.TRILHO}px;
    }}
    QPushButton#btnSegment {{
        background-color: transparent;
        color: {theme['text_secondary']};
        border: 1px solid transparent;
        border-radius: {Raio.CONTROLE}px;
        padding: {Esp.XS}px {Esp.M}px;
        font-weight: 500;
    }}
    QPushButton#btnSegment:hover {{
        color: {theme['text_primary']};
    }}
    QPushButton#btnSegmentActive {{
        background-color: {theme['bg_card']};
        color: {theme['text_primary']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CONTROLE}px;
        padding: {Esp.XS}px {Esp.M}px;
        font-weight: 600;
    }}

    /* Botões somente com ícone */
    QPushButton#btnIcon {{
        background-color: transparent;
        border: 1px solid transparent;
        padding: {Esp.XS}px;
        min-width: {Tam.BOTAO_ICONE - 2 * Esp.XS - 2}px;
        min-height: {Tam.BOTAO_ICONE - 2 * Esp.XS - 2}px;
    }}
    QPushButton#btnIcon:hover {{
        background-color: {theme['bg_hover']};
    }}
    QPushButton#btnIcon:checked {{
        background-color: {theme['accent_soft']};
        border: 1px solid transparent;
    }}
    QPushButton#btnIcon:disabled {{
        background-color: transparent;
    }}
    /* Ícones compactos da barra de ferramentas da tabela */
    QPushButton#btnFerramenta {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: {Raio.CONTROLE}px;
        padding: {Esp.XS}px;
    }}
    QPushButton#btnFerramenta:hover {{
        background-color: {theme['bg_hover']};
    }}
    QPushButton#btnIconMenu {{
        background-color: transparent;
        border: 1px solid transparent;
        padding: {Esp.XS}px {Esp.S}px;
    }}
    QPushButton#btnIconMenu:hover {{
        background-color: {theme['bg_hover']};
    }}
    /* O indicador padrão de menu aparece como um ponto com a folha de estilos; usamos "▾" no texto */
    QPushButton#btnIconMenu::menu-indicator, QPushButton#btnPrimary::menu-indicator {{
        image: none;
        width: 0px;
    }}
    QPushButton#btnMenu {{
        padding-right: 26px;
    }}
    QPushButton#btnMenu::menu-indicator {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        right: {Esp.S}px;
    }}
    QFrame#separadorBarra {{
        background-color: {theme['border_subtle']};
        border: none;
    }}

    /* Campos */
    QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QPlainTextEdit, QTextBrowser, QTextEdit {{
        background-color: {theme['bg_input']};
        color: {theme['text_primary']};
        border: 1px solid {theme['border']};
        border-radius: {Raio.CONTROLE}px;
        padding: {Tam.PREENCHIMENTO_CONTROLE}px {Esp.S}px;
        selection-background-color: {theme['accent']};
        selection-color: {theme['accent_text']};
    }}
    QLineEdit:hover, QComboBox:hover, QDoubleSpinBox:hover, QSpinBox:hover {{
        border-color: {theme['text_muted']};
    }}
    QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus,
    QPlainTextEdit:focus, QTextBrowser:focus, QTextEdit:focus {{
        border: 1px solid {theme['border_focus']};
    }}
    QLineEdit:disabled, QComboBox:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled {{
        color: {theme['text_muted']};
        background-color: {theme['bg_card_alt']};
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: {Esp.XL}px;
        border: none;
    }}
    QComboBox QAbstractItemView {{
        background-color: {theme['bg_card']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
        padding: {Esp.XS}px;
        selection-background-color: {theme['accent_soft']};
        selection-color: {theme['accent']};
    }}

    /* Tabela de dados */
    QTableWidget, QTableView {{
        background-color: {theme['bg_card']};
        gridline-color: {theme['border_subtle']};
        border: 1px solid {theme['border_subtle']};
        border-radius: {Raio.CARTAO}px;
        selection-background-color: {theme['table_selection']};
        selection-color: {theme['table_selection_text']};
    }}
    QTableWidget::item {{
        padding: {Esp.XS}px {Esp.S}px;
    }}
    QTableWidget::item:alternate {{
        background-color: {theme['table_alt_row']};
    }}
    QHeaderView {{
        background-color: {theme['bg_card_alt']};
    }}
    QHeaderView::section {{
        background-color: {theme['bg_card_alt']};
        color: {theme['text_secondary']};
        font-weight: 600;
        font-size: {Fonte.LEGENDA}px;
        padding: {Esp.XS}px {Esp.S}px;
        border: none;
        border-right: 1px solid {theme['border_subtle']};
        border-bottom: 1px solid {theme['border_subtle']};
    }}
    QTableCornerButton::section {{
        background-color: {theme['bg_card_alt']};
        border: none;
        border-right: 1px solid {theme['border_subtle']};
        border-bottom: 1px solid {theme['border_subtle']};
    }}

    /* Barra de ferramentas do Matplotlib */
    QToolBar {{
        /* Cor real, não transparent: o matplotlib lê este fundo para decidir se pinta os ícones
           de preto ou branco, e "transparent" vira preto (#000) → ícones brancos no tema claro */
        background-color: {theme['bg_card']};
        border: none;
        spacing: {Esp.XS}px;
        padding: {Esp.XS}px;
    }}
    QToolButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: {Raio.CONTROLE}px;
        padding: {Esp.XS}px {Esp.XS}px;
    }}
    QToolButton:hover {{
        background-color: {theme['bg_hover']};
    }}
    QToolButton:checked {{
        background-color: {theme['accent_soft']};
    }}

    /* Barras de rolagem discretas */
    QScrollBar:vertical {{
        background: transparent;
        width: {Tam.BARRA_ROLAGEM}px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {theme['border']};
        border-radius: {Raio.PEQUENO}px;
        min-height: {Esp.XL}px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {theme['text_muted']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: {Tam.BARRA_ROLAGEM}px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: {theme['border']};
        border-radius: {Raio.PEQUENO}px;
        min-width: {Esp.XL}px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {theme['text_muted']};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* Barra de progresso */
    QProgressBar {{
        background-color: {theme['bg_hover']};
        border: none;
        border-radius: {Raio.CONTROLE}px;
        text-align: center;
        font-size: {Fonte.ROTULO}px;
        font-weight: 600;
        color: {theme['text_primary']};
        min-height: 12px;
        max-height: 14px;
    }}
    QProgressBar::chunk {{
        background-color: {theme['accent']};
        border-radius: {Raio.CONTROLE}px;
    }}

    /* Divisores */
    QSplitter::handle {{
        background-color: {theme['border_subtle']};
    }}
    QSplitter::handle:hover {{
        background-color: {theme['accent']};
    }}

    /* Barra de status */
    QStatusBar {{
        background-color: {theme['bg_card']};
        color: {theme['text_secondary']};
        border-top: 1px solid {theme['border_subtle']};
        font-size: {Fonte.LEGENDA}px;
        padding: {Esp.XXS}px {Esp.M}px;
    }}
    QStatusBar QLabel {{
        color: {theme['text_secondary']};
    }}

    /* Caixas de seleção */
    QCheckBox, QRadioButton {{
        spacing: {Esp.S}px;
        font-size: {Fonte.CORPO}px;
        color: {theme['text_primary']};
    }}
    QCheckBox::indicator, QRadioButton::indicator {{
        width: {Tam.ICONE}px;
        height: {Tam.ICONE}px;
        border: 1.5px solid {theme['border']};
        border-radius: {Raio.PEQUENO}px;
        background-color: {theme['bg_input']};
    }}
    QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
        border-color: {theme['accent']};
    }}
    QCheckBox::indicator:checked {{
        background-color: {theme['accent']};
        border-color: {theme['accent']};
        image: url("{check_svg}");
    }}
    QRadioButton::indicator {{
        border-radius: {Tam.ICONE // 2 + 1}px;
    }}
    QRadioButton::indicator:checked {{
        background-color: {theme['accent']};
        border: 4px solid {theme['bg_card']};
    }}
    """
