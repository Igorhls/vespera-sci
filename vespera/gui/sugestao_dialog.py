"""
Cartão de sugestão: aparece quando o usuário solta (ou abre) um arquivo. Diz o que o arquivo parece
ser e oferece as ações possíveis, com a recomendada em destaque. A análise vem de
vespera.core.sugestao (sem Qt).
"""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from vespera.core.sugestao import Analise
from vespera.gui.design import Esp, Tam
from vespera.gui.icons import get_icon
from vespera.gui.styles import ACCENT, ICONE_NEUTRO

ICONES_ACAO = {
    "barras": "chart-bar",
    "linhas": "chart-line",
    "dispersao": "chart-scatter",
    "boxplot": "box-plot",
    "drx_grafico": "chart-drx",
    "drx_maud": "download",
    "abrir": "folder",
}
ICONES_TIPO = {"drx": "chart-drx", "cif": "chart-drx", "planilha": "table"}


class SugestaoDialog(QDialog):
    """Mostra a análise e devolve a ação escolhida em `acao_escolhida` (ou None)."""

    def __init__(self, analise: Analise, parent=None):
        super().__init__(parent)
        self.analise = analise
        self.acao_escolhida = None
        self.setWindowTitle("O que fazer com este arquivo?")
        self.setMinimumWidth(460)
        self.setModal(True)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(Esp.XL, Esp.XL, Esp.XL, Esp.L)
        raiz.setSpacing(Esp.L)

        # Cabeçalho: ícone, nome do arquivo e o que ele parece ser
        topo = QHBoxLayout()
        topo.setSpacing(Esp.M)
        selo = QLabel()
        selo.setObjectName("seloTipo")
        selo.setFixedSize(44, 44)
        selo.setAlignment(Qt.AlignCenter)
        selo.setPixmap(get_icon(ICONES_TIPO.get(analise.tipo, "file-text"), color=ACCENT, size=22).pixmap(22, 22))
        topo.addWidget(selo, 0, Qt.AlignTop)
        textos = QVBoxLayout()
        textos.setSpacing(Esp.XXS)
        nomes = [os.path.basename(c) for c in analise.caminhos]
        lbl_nome = QLabel(nomes[0] if len(nomes) == 1 else f"{nomes[0]} e mais {len(nomes) - 1}")
        lbl_nome.setObjectName("tituloCartao")
        lbl_nome.setToolTip("\n".join(nomes))
        lbl_desc = QLabel(analise.descricao)
        lbl_desc.setObjectName("textoSuave")
        lbl_desc.setWordWrap(True)
        textos.addWidget(lbl_nome)
        textos.addWidget(lbl_desc)
        topo.addLayout(textos, 1)
        raiz.addLayout(topo)

        if analise.acoes:
            rotulo = QLabel("O QUE FAZER")
            rotulo.setObjectName("rotuloSecao")
            raiz.addWidget(rotulo)
            for i, acao in enumerate(analise.acoes):
                raiz.addWidget(self._cartao_acao(acao, recomendada=(i == 0)))

        if analise.erro:
            aviso = QLabel(("Não deu para usar este arquivo: " if not analise.acoes else "Avisos: ") + analise.erro)
            aviso.setObjectName("textoSuave")
            aviso.setWordWrap(True)
            aviso.setTextInteractionFlags(Qt.TextSelectableByMouse)
            raiz.addWidget(aviso)

        rodape = QHBoxLayout()
        rodape.addStretch()
        btn_cancelar = QPushButton("Cancelar" if analise.acoes else "Fechar")
        btn_cancelar.clicked.connect(self.reject)
        rodape.addWidget(btn_cancelar)
        raiz.addLayout(rodape)

    def _cartao_acao(self, acao, recomendada: bool) -> QPushButton:
        botao = QPushButton()
        botao.setObjectName("cartaoAcaoRecomendada" if recomendada else "cartaoAcao")
        botao.setCursor(Qt.PointingHandCursor)
        botao.setAccessibleName(acao.titulo)
        botao.setMinimumHeight(Tam.CONTROLE * 2)
        linha = QHBoxLayout(botao)
        linha.setContentsMargins(Esp.M, Esp.S, Esp.M, Esp.S)
        linha.setSpacing(Esp.M)
        icone = QLabel()
        cor = ACCENT if recomendada else ICONE_NEUTRO
        icone.setPixmap(get_icon(ICONES_ACAO.get(acao.id, "chart-line"), color=cor, size=20).pixmap(20, 20))
        linha.addWidget(icone)
        textos = QVBoxLayout()
        textos.setSpacing(Esp.XXS)
        titulo = QLabel(acao.titulo)
        titulo.setObjectName("tituloRecente")
        textos.addWidget(titulo)
        if acao.detalhe:
            detalhe = QLabel(acao.detalhe)
            detalhe.setObjectName("textoSuave")
            detalhe.setWordWrap(True)
            textos.addWidget(detalhe)
        linha.addLayout(textos, 1)
        if recomendada:
            selo = QLabel("Recomendado")
            selo.setObjectName("seloRecomendado")
            linha.addWidget(selo, 0, Qt.AlignTop)
        for filho in botao.findChildren(QLabel):
            filho.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        botao.clicked.connect(lambda _=False, a=acao.id: self._escolher(a))
        return botao

    def _escolher(self, acao_id: str):
        self.acao_escolhida = acao_id
        self.accept()

