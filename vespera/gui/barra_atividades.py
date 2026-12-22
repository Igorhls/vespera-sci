"""
Barra de atividades: coluna fina de ícones à esquerda do editor (o modelo do VS Code e do QGIS).

Cada ícone abre um painel; clicar de novo no ícone ativo fecha o painel, e o gráfico fica com a
tela. Módulos novos (FRX, tabelas) entram como mais um ícone, sem empurrar o gráfico.
"""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QVBoxLayout

from vespera.gui.design import Esp, Tam
from vespera.gui.icons import get_icon
from vespera.gui.styles import ACCENT, ICONE_NEUTRO

LARGURA_BARRA = Tam.BOTAO_ICONE + 2 * Esp.S  # 48 px


class BarraAtividades(QFrame):
    """Emite `ativado(id)` quando um ícone é clicado; quem usa decide abrir ou fechar o painel."""

    ativado = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("barraAtividades")
        self.setFixedWidth(LARGURA_BARRA)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(Esp.S, Esp.S, Esp.S, Esp.S)
        self._layout.setSpacing(Esp.XS)
        self._fim_do_topo = 0  # posição do espaço elástico que separa os grupos de cima e de baixo
        self._layout.addStretch(1)
        self._botoes = {}

    def adicionar(self, chave: str, icone: str, dica: str, embaixo: bool = False) -> QPushButton:
        botao = QPushButton()
        botao.setObjectName("btnAtividade")
        botao.setCheckable(True)
        botao.setToolTip(dica)
        botao.setAccessibleName(dica)
        botao.setCursor(Qt.PointingHandCursor)
        botao.setFixedSize(Tam.BOTAO_ICONE, Tam.BOTAO_ICONE)
        botao.setIconSize(QSize(18, 18))
        botao.setProperty("icone", icone)
        botao.clicked.connect(lambda _=False, c=chave: self._clicado(c))
        if embaixo:
            self._layout.addWidget(botao, 0, Qt.AlignHCenter)
        else:
            self._layout.insertWidget(self._fim_do_topo, botao, 0, Qt.AlignHCenter)
            self._fim_do_topo += 1
        self._botoes[chave] = botao
        self._pintar(botao)
        return botao

    def _clicado(self, chave: str):
        # O estado marcado é decidido por quem trata o sinal (definir_marcado), não pelo clique
        self._botoes[chave].setChecked(not self._botoes[chave].isChecked())
        self.ativado.emit(chave)

    def definir_marcado(self, chave: str, marcado: bool):
        botao = self._botoes.get(chave)
        if botao is not None:
            botao.setChecked(marcado)
            self._pintar(botao)

    def definir_ativo(self, chaves_grupo: list, ativa: str = None):
        """Marca só `ativa` dentre `chaves_grupo` (None desmarca todas)."""
        for chave in chaves_grupo:
            self.definir_marcado(chave, chave == ativa)

    def mostrar_item(self, chave: str, visivel: bool):
        if chave in self._botoes:
            self._botoes[chave].setVisible(visivel)

    def botao(self, chave: str) -> QPushButton:
        return self._botoes[chave]

    def _pintar(self, botao: QPushButton):
        cor = ACCENT if botao.isChecked() else ICONE_NEUTRO
        botao.setIcon(get_icon(botao.property("icone"), color=cor, size=18))
