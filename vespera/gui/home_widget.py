"""
Tela inicial do Vespera Sci: começar um gráfico novo, continuar um projeto recente ou abrir um modelo.
Também mostra, de forma discreta, o aviso de nova versão encontrado em segundo plano.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from vespera.gui.design import Esp
from vespera.gui.icons import get_icon
from vespera.gui.styles import ACCENT

TIPOS_GRAFICO = (
    ("barras", "Barras", "chart-bar", "Médias com desvio padrão, valores e hachuras"),
    ("linhas", "Linhas", "chart-line", "Séries ao longo de pontos ou do tempo"),
    ("dispersao", "Dispersão", "chart-scatter", "Regressão linear, R² e intervalo de confiança"),
    ("boxplot", "Boxplot", "box-plot", "Quartis, outliers e média por grupo"),
    ("drx", "Difração (DRX)", "chart-drx", "Difratogramas, fases do CIF com hkl e arquivo para o MAUD"),
)


class CartaoTipo(QPushButton):
    """Cartão clicável de um tipo de gráfico (ícone, nome e descrição)."""

    def __init__(self, nome: str, icone: str, descricao: str, parent=None):
        super().__init__(parent)
        self.setObjectName("cartaoTipo")
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(f"Novo gráfico de {nome}")
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(Esp.L, Esp.L, Esp.L, Esp.L)
        layout.setSpacing(Esp.L)

        selo = QLabel()
        selo.setObjectName("seloTipo")
        selo.setFixedSize(56, 56)
        selo.setAlignment(Qt.AlignCenter)
        selo.setPixmap(get_icon(icone, color=ACCENT, size=28).pixmap(28, 28))
        layout.addWidget(selo)

        textos = QVBoxLayout()
        textos.setSpacing(Esp.XXS)
        lbl_nome = QLabel(nome)
        lbl_nome.setObjectName("tituloCartao")
        lbl_desc = QLabel(descricao)
        lbl_desc.setObjectName("textoSuave")
        lbl_desc.setWordWrap(True)
        for lbl in (lbl_nome, lbl_desc):
            lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            textos.addWidget(lbl)
        layout.addLayout(textos, 1)
        selo.setAttribute(Qt.WA_TransparentForMouseEvents, True)


class TelaInicial(QScrollArea):
    """Página inicial mostrada ao abrir o app e ao clicar na marca Vespera Sci."""

    novoGrafico = Signal(str)  # "linhas", "barras", "dispersao", "boxplot" ou "drx"
    abrirProjetoSalvo = Signal(str)  # nome do projeto salvo
    continuarEdicao = Signal()
    abrirArquivo = Signal()
    abrirModelos = Signal()
    importarPlanilha = Signal()
    verNovidades = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("telaInicial")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        conteudo = QWidget()
        conteudo.setObjectName("conteudoInicial")
        self.setWidget(conteudo)

        externo = QHBoxLayout(conteudo)
        externo.setContentsMargins(Esp.XL, Esp.XXL, Esp.XL, Esp.XXL)
        externo.addStretch(1)

        coluna = QWidget()
        coluna.setMaximumWidth(1100)
        coluna.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        externo.addWidget(coluna, 20)
        externo.addStretch(1)

        principal = QHBoxLayout(coluna)
        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(Esp.XXL)

        # ---------------- Coluna principal: aviso de versão + novo gráfico ----------------
        esquerda = QVBoxLayout()
        esquerda.setSpacing(Esp.M)

        self.aviso_atualizacao = QFrame()
        self.aviso_atualizacao.setObjectName("avisoAtualizacao")
        aviso_layout = QHBoxLayout(self.aviso_atualizacao)
        aviso_layout.setContentsMargins(Esp.L, Esp.M, Esp.M, Esp.M)
        aviso_layout.setSpacing(Esp.M)
        icone_aviso = QLabel()
        icone_aviso.setPixmap(get_icon("download", color=ACCENT, size=16).pixmap(16, 16))
        aviso_layout.addWidget(icone_aviso)
        self.lbl_aviso = QLabel()
        self.lbl_aviso.setObjectName("textoAviso")
        self.lbl_aviso.setWordWrap(True)
        aviso_layout.addWidget(self.lbl_aviso, 1)
        btn_novidades = QPushButton("Ver novidades")
        btn_novidades.setObjectName("btnLink")
        btn_novidades.setCursor(Qt.PointingHandCursor)
        btn_novidades.clicked.connect(self.verNovidades.emit)
        aviso_layout.addWidget(btn_novidades)
        self.aviso_atualizacao.hide()
        esquerda.addWidget(self.aviso_atualizacao)
        esquerda.addSpacing(8)

        titulo = QLabel("Novo gráfico")
        titulo.setObjectName("tituloInicial")
        esquerda.addWidget(titulo)
        subtitulo = QLabel(
            "Escolha o tipo e cole os dados na tabela, ou arraste uma planilha ou um difratograma "
            "para esta janela: o Vespera diz o que dá para fazer com ele."
        )
        subtitulo.setObjectName("textoSuave")
        subtitulo.setWordWrap(True)
        esquerda.addWidget(subtitulo)
        esquerda.addSpacing(10)

        grade = QGridLayout()
        grade.setSpacing(Esp.M)
        self.cartoes = {}
        for i, (tipo, nome, icone, descricao) in enumerate(TIPOS_GRAFICO):
            cartao = CartaoTipo(nome, icone, descricao)
            cartao.clicked.connect(lambda _=False, t=tipo: self.novoGrafico.emit(t))
            grade.addWidget(cartao, i // 2, i % 2)
            self.cartoes[tipo] = cartao
        esquerda.addLayout(grade)

        esquerda.addSpacing(16)
        atalhos = QHBoxLayout()
        atalhos.setSpacing(Esp.S)
        for texto, icone, sinal in (
            ("Modelos com dados de exemplo", "wand", self.abrirModelos),
            ("Abrir arquivo...", "folder", self.abrirArquivo),
            ("Importar planilha...", "file-spreadsheet", self.importarPlanilha),
        ):
            btn = QPushButton(texto)
            btn.setIcon(get_icon(icone, color="#64748b", size=15))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(sinal.emit)
            atalhos.addWidget(btn)
        atalhos.addStretch()
        esquerda.addLayout(atalhos)
        esquerda.addStretch()
        principal.addLayout(esquerda, 3)

        # ---------------- Coluna lateral: continuar e recentes ----------------
        direita = QVBoxLayout()
        direita.setSpacing(Esp.M)

        self.btn_continuar = QPushButton()
        self.btn_continuar.setObjectName("btnPrimary")
        self.btn_continuar.setIcon(get_icon("chart-line", color="#ffffff", size=16))
        self.btn_continuar.setCursor(Qt.PointingHandCursor)
        self.btn_continuar.setMinimumHeight(40)
        self.btn_continuar.clicked.connect(self.continuarEdicao.emit)
        direita.addWidget(self.btn_continuar)
        direita.addSpacing(10)

        lbl_recentes = QLabel("RECENTES")
        lbl_recentes.setObjectName("rotuloSecao")
        direita.addWidget(lbl_recentes)

        self.lista_recentes = QFrame()
        self.lista_recentes.setObjectName("listaRecentes")
        self._layout_recentes = QVBoxLayout(self.lista_recentes)
        self._layout_recentes.setContentsMargins(0, 0, 0, 0)
        self._layout_recentes.setSpacing(0)
        direita.addWidget(self.lista_recentes)
        direita.addStretch()
        principal.addLayout(direita, 2)

    # ------------------------------------------------------------------
    def definir_continuar(self, nome_projeto: str):
        self.btn_continuar.setText(f"Continuar: {nome_projeto}" if nome_projeto else "Continuar editando")
        self.btn_continuar.setToolTip("Voltar ao projeto aberto")

    def definir_recentes(self, recentes):
        """recentes: lista de (nome, detalhe), do mais recente para o mais antigo."""
        while self._layout_recentes.count():
            item = self._layout_recentes.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not recentes:
            vazio = QLabel("Os projetos que você salvar aparecem aqui.")
            vazio.setObjectName("textoSuave")
            vazio.setWordWrap(True)
            vazio.setContentsMargins(Esp.L, Esp.M, Esp.L, Esp.M)
            self._layout_recentes.addWidget(vazio)
            return
        for nome, detalhe in recentes:
            botao = QPushButton()
            botao.setObjectName("itemRecente")
            botao.setCursor(Qt.PointingHandCursor)
            botao.setAccessibleName(f"Abrir {nome}")
            linhas = QVBoxLayout(botao)
            linhas.setContentsMargins(Esp.L, Esp.M, Esp.L, Esp.M)
            linhas.setSpacing(Esp.XXS)
            lbl_nome = QLabel(nome)
            lbl_nome.setObjectName("tituloRecente")
            lbl_det = QLabel(detalhe)
            lbl_det.setObjectName("textoSuave")
            for lbl in (lbl_nome, lbl_det):
                lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
                linhas.addWidget(lbl)
            botao.setMinimumHeight(54)
            botao.clicked.connect(lambda _=False, n=nome: self.abrirProjetoSalvo.emit(n))
            self._layout_recentes.addWidget(botao)

    def mostrar_aviso_atualizacao(self, texto: str):
        self.lbl_aviso.setText(texto)
        self.aviso_atualizacao.show()
