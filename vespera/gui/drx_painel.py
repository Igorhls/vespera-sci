"""
Painel de dados do modo DRX (difração de raios X), no lugar da tabela:
- importar difratogramas (arrastar e soltar ou botão): Shimadzu .RAW/.txt, .xrdml, .xy, .csv...
- fases cristalinas a partir de arquivos CIF (marcas e índices hkl no gráfico)
- exportar as amostras no formato do MAUD (só 2θ e intensidade, ponto decimal)
"""

import os

import numpy as np
import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from vespera.core.drx import (
    COLUNA_2THETA,
    COMPRIMENTOS_ONDA,
    EXTENSOES_DIFRATOGRAMA,
    Fase,
    dataframe_de_difratogramas,
    difratogramas_do_dataframe,
    exportar_para_maud,
    ler_difratograma,
)
from vespera.core.drx_grafico import CORES_FASES
from vespera.gui.design import Esp, Tam
from vespera.gui.icons import get_icon

FILTRO_DIFRATOGRAMAS = (
    "Difratogramas (" + " ".join(f"*{e}" for e in EXTENSOES_DIFRATOGRAMA) + ");;Todos os arquivos (*)"
)
ROTULO_AUTOMATICO = "Automático"


def _icone_cor(cor: str):
    from PySide6.QtGui import QIcon, QPixmap

    pix = QPixmap(12, 12)
    pix.fill(QColor(cor))
    return QIcon(pix)


class DrxPainel(QWidget):
    """Amostras, fases e opções do difratograma. Emite `alterado` a cada mudança."""

    alterado = Signal()
    hideRequested = Signal()
    importarSolicitado = Signal(list)  # a janela decide: somar ao projeto ou trocar o exemplo

    def __init__(self, parent=None):
        super().__init__(parent)
        self._atualizando = False
        self.df = pd.DataFrame({COLUNA_2THETA: []})
        self.fases = []  # [{"nome", "cif", "cor", "visivel"}]
        self.titulo_dia = "Difratogramas"
        self.setAcceptDrops(True)
        self._construir()

    # ------------------------------------------------------------------ interface
    def _construir(self):
        externo = QVBoxLayout(self)
        externo.setContentsMargins(Esp.S, Esp.S, Esp.S, Esp.S)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.NoFrame)
        externo.addWidget(rolagem)
        conteudo = QWidget()
        rolagem.setWidget(conteudo)
        raiz = QVBoxLayout(conteudo)
        raiz.setContentsMargins(Esp.XS, Esp.XS, Esp.XS, Esp.XS)
        raiz.setSpacing(Esp.M)

        dica = QLabel("Arraste aqui os arquivos do difratômetro (.RAW, .txt, .xrdml, .xy, .csv) "
                      "e os arquivos .cif das fases.")
        dica.setObjectName("textoSuave")
        dica.setWordWrap(True)
        raiz.addWidget(dica)

        # ---------- amostras ----------
        card_am = self._card(raiz, "Amostras")
        self.lista_amostras = QListWidget()
        self.lista_amostras.setMinimumHeight(70)
        self.lista_amostras.setMaximumHeight(150)
        self.lista_amostras.setToolTip("Desmarque para esconder a amostra no gráfico. Clique duas vezes para renomear.")
        self.lista_amostras.itemChanged.connect(self._amostra_editada)
        card_am.addWidget(self.lista_amostras)
        linha = QHBoxLayout()
        self.btn_importar = self._botao("Importar...", "folder", self.importar_dialogo, linha)
        self.btn_importar.setObjectName("btnPrimary")
        self.btn_importar.setIcon(get_icon("folder", color="#ffffff", size=15))
        linha.addStretch()
        self._botao("", "chevron-down", lambda: self._mover_amostra(-1), linha, girar=True, dica="Subir a amostra")
        self._botao("", "chevron-down", lambda: self._mover_amostra(1), linha, dica="Descer a amostra")
        self._botao("", "trash", self._remover_amostra, linha, dica="Remover a amostra selecionada")
        card_am.addLayout(linha)
        self.btn_maud = QPushButton("Exportar para o MAUD...")
        self.btn_maud.setIcon(get_icon("download", size=15))
        self.btn_maud.setToolTip("Grava cada amostra só com 2θ e intensidade (ponto decimal, sem cabeçalho), "
                                 "pronta para abrir no MAUD")
        self.btn_maud.clicked.connect(self.exportar_maud_dialogo)
        card_am.addWidget(self.btn_maud)

        # ---------- fases ----------
        card_fa = self._card(raiz, "Fases cristalinas (CIF)")
        self.lista_fases = QListWidget()
        self.lista_fases.setMinimumHeight(50)
        self.lista_fases.setMaximumHeight(110)
        self.lista_fases.setToolTip("Desmarque para esconder as marcas da fase. Clique duas vezes para trocar a cor.")
        self.lista_fases.itemChanged.connect(self._fase_editada)
        self.lista_fases.itemDoubleClicked.connect(self._trocar_cor_fase)
        card_fa.addWidget(self.lista_fases)
        linha = QHBoxLayout()
        self._botao("Adicionar CIF...", "plus", self.adicionar_cif_dialogo, linha)
        linha.addStretch()
        self._botao("", "trash", self._remover_fase, linha, dica="Remover a fase selecionada")
        card_fa.addLayout(linha)
        self.lbl_fase_info = QLabel("")
        self.lbl_fase_info.setObjectName("textoSuave")
        self.lbl_fase_info.setWordWrap(True)
        card_fa.addWidget(self.lbl_fase_info)
        self.lista_fases.currentRowChanged.connect(self._mostrar_info_fase)

        # ---------- gráfico ----------
        card_gr = self._card(raiz, "Gráfico")
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.txt_titulo = QLineEdit()
        self.txt_titulo.setPlaceholderText("Opcional (vazio = sem título)")
        self.txt_rotulo_x = QLineEdit("2θ (graus)")
        self.txt_rotulo_y = QLineEdit("Intensidade (u.a.)")
        for campo in (self.txt_titulo, self.txt_rotulo_x, self.txt_rotulo_y):
            campo.textChanged.connect(self._emitir)
        form.addRow("Título", self.txt_titulo)
        form.addRow("Eixo X", self.txt_rotulo_x)
        form.addRow("Eixo Y", self.txt_rotulo_y)

        faixa = QHBoxLayout()
        self.spn_min_x = self._spin(0, 180, 10, " °", 1)
        self.spn_max_x = self._spin(0, 180, 80, " °", 1)
        faixa.addWidget(self.spn_min_x)
        faixa.addWidget(QLabel("a"))
        faixa.addWidget(self.spn_max_x)
        btn_faixa = QPushButton()
        btn_faixa.setIcon(get_icon("refresh", size=14))
        btn_faixa.setToolTip("Faixa completa das amostras")
        btn_faixa.clicked.connect(self._faixa_completa)
        faixa.addWidget(btn_faixa)
        form.addRow("Faixa 2θ", faixa)

        self.cmb_lambda = QComboBox()
        for alvo, lam in COMPRIMENTOS_ONDA.items():
            self.cmb_lambda.addItem(f"{alvo} Kα1 — {lam:.5f} Å", lam)
        self.cmb_lambda.setToolTip("Radiação do tubo: define a posição calculada dos picos das fases")
        self.cmb_lambda.currentIndexChanged.connect(self._emitir)
        form.addRow("Radiação", self.cmb_lambda)
        card_gr.addLayout(form)

        grade = QGridLayout()
        self.chk_empilhar = QCheckBox("Empilhar amostras")
        self.chk_normalizar = QCheckBox("Normalizar (u.a.)")
        self.chk_hkl = QCheckBox("Índices (hkl)")
        self.chk_rotulo_lado = QCheckBox("Nome ao lado da curva")
        self.chk_rotulo_lado.setToolTip("Em vez da legenda, escreve o nome de cada amostra sobre a curva")
        for i, chk in enumerate((self.chk_empilhar, self.chk_normalizar, self.chk_hkl, self.chk_rotulo_lado)):
            chk.toggled.connect(self._emitir)
            grade.addWidget(chk, i // 2, i % 2)
        card_gr.addLayout(grade)

        form2 = QFormLayout()
        form2.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.spn_espacamento = self._spin(0, 200, 15, " %", 0)
        self.spn_espacamento.setToolTip("Folga entre as amostras empilhadas")
        form2.addRow("Espaço entre curvas", self.spn_espacamento)
        self.spn_hkl_min = self._spin(0, 100, 8, " %", 0)
        self.spn_hkl_min.setToolTip("Só escreve o hkl das reflexões com intensidade relativa acima deste valor")
        form2.addRow("hkl a partir de", self.spn_hkl_min)
        self.cmb_hkl_amostra = QComboBox()
        self.cmb_hkl_amostra.setToolTip("Amostra que recebe os índices. Automático: a que mais combina com a fase")
        self.cmb_hkl_amostra.currentIndexChanged.connect(self._emitir)
        form2.addRow("hkl sobre", self.cmb_hkl_amostra)
        self.spn_espessura = self._spin(0.2, 5, 1.0, " pt", 1)
        self.spn_espessura.setSingleStep(0.1)
        form2.addRow("Espessura da linha", self.spn_espessura)
        card_gr.addLayout(form2)
        raiz.addStretch()

    def _card(self, raiz, titulo):
        card = QFrame()
        card.setObjectName("cardPanel")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(Esp.M, Esp.S, Esp.M, Esp.M)
        lay.setSpacing(Esp.S)
        rotulo = QLabel(titulo)
        rotulo.setStyleSheet("font-weight: 600;")
        lay.addWidget(rotulo)
        raiz.addWidget(card)
        return lay

    def _botao(self, texto, icone, acao, layout, girar=False, dica=""):
        btn = QPushButton(texto)
        if dica:
            btn.setToolTip(dica)
        if not texto:
            btn.setFixedWidth(Tam.BOTAO_ICONE)
        icon = get_icon(icone, size=14)
        if girar:
            from PySide6.QtGui import QTransform

            icon = icon.pixmap(14, 14).transformed(QTransform().rotate(180))
        btn.setIcon(icon)
        btn.clicked.connect(acao)
        layout.addWidget(btn)
        return btn

    def _spin(self, minimo, maximo, valor, sufixo, decimais):
        spn = QDoubleSpinBox()
        spn.setRange(minimo, maximo)
        spn.setDecimals(decimais)
        spn.setSuffix(sufixo)
        spn.setValue(valor)
        spn.valueChanged.connect(self._emitir)
        return spn

    def _emitir(self, *_):
        if not self._atualizando:
            self.alterado.emit()

    # ------------------------------------------------------------------ estado
    def carregar(self, df: pd.DataFrame, cfg: dict, titulo_dia: str = "", titulo_grafico: str = ""):
        self._atualizando = True
        try:
            self.df = df.copy() if df is not None and len(df.columns) else pd.DataFrame({COLUNA_2THETA: []})
            for col in self.df.columns:
                self.df[col] = pd.to_numeric(self.df[col], errors="coerce")
            self.titulo_dia = titulo_dia or "Difratogramas"
            self.fases = [dict(f) for f in (cfg.get("drx_fases") or [])]
            self.txt_titulo.setText(titulo_grafico or "")
            self.txt_rotulo_x.setText(cfg.get("rotulo_x") if cfg.get("rotulo_x") not in (None, "", "Pontos") else "2θ (graus)")
            rot_y = cfg.get("rotulo_y")
            self.txt_rotulo_y.setText(rot_y if rot_y and "Temperatura" not in rot_y else "Intensidade (u.a.)")
            lam = float(cfg.get("drx_comprimento_onda") or COMPRIMENTOS_ONDA["Cu"])
            idx = min(range(self.cmb_lambda.count()), key=lambda i: abs(self.cmb_lambda.itemData(i) - lam))
            self.cmb_lambda.setCurrentIndex(idx)
            self.chk_empilhar.setChecked(bool(cfg.get("drx_empilhar", True)))
            self.chk_normalizar.setChecked(bool(cfg.get("drx_normalizar", True)))
            self.chk_hkl.setChecked(bool(cfg.get("drx_mostrar_hkl", True)))
            self.chk_rotulo_lado.setChecked(str(cfg.get("drx_rotulo_amostras", "Legenda")).startswith("Ao lado"))
            self.spn_espacamento.setValue(float(cfg.get("drx_espacamento", 15.0)))
            self.spn_hkl_min.setValue(float(cfg.get("drx_hkl_minimo", 8.0)))
            self.spn_espessura.setValue(float(cfg.get("drx_espessura", 1.0)))
            self._ocultas = set(cfg.get("drx_amostras_ocultas") or [])
            self._preencher_listas(cfg.get("drx_hkl_amostra", ROTULO_AUTOMATICO))
            mn, mx = cfg.get("min_x"), cfg.get("max_x")
            if mn is not None and mx is not None and float(mx) > float(mn):
                self.spn_min_x.setValue(float(mn))
                self.spn_max_x.setValue(float(mx))
            else:
                self._faixa_completa(emitir=False)
        finally:
            self._atualizando = False

    def _preencher_listas(self, hkl_amostra=None):
        estava = self._atualizando
        self._atualizando = True
        hkl_amostra = hkl_amostra or self.cmb_hkl_amostra.currentText() or ROTULO_AUTOMATICO
        self.lista_amostras.clear()
        for col in self.df.columns[1:]:
            item = QListWidgetItem(str(col))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            item.setCheckState(Qt.Unchecked if col in getattr(self, "_ocultas", set()) else Qt.Checked)
            item.setData(Qt.UserRole, str(col))
            self.lista_amostras.addItem(item)
        self.lista_fases.clear()
        for i, f in enumerate(self.fases):
            f.setdefault("cor", CORES_FASES[i % len(CORES_FASES)])
            item = QListWidgetItem(_icone_cor(f["cor"]), f.get("nome") or "Fase")
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if f.get("visivel", True) else Qt.Unchecked)
            self.lista_fases.addItem(item)
        self.cmb_hkl_amostra.clear()
        self.cmb_hkl_amostra.addItem(ROTULO_AUTOMATICO)
        self.cmb_hkl_amostra.addItems([str(c) for c in self.df.columns[1:]])
        i = self.cmb_hkl_amostra.findText(hkl_amostra)
        self.cmb_hkl_amostra.setCurrentIndex(max(i, 0))
        self.btn_maud.setEnabled(len(self.df.columns) > 1)
        self._atualizando = estava

    def obter_dataframe_atual(self) -> pd.DataFrame:
        return self.df.copy()

    def obter_config(self) -> dict:
        ocultas = [self.lista_amostras.item(i).text() for i in range(self.lista_amostras.count())
                   if self.lista_amostras.item(i).checkState() != Qt.Checked]
        return {
            "drx_fases": [dict(f) for f in self.fases],
            "drx_amostras_ocultas": ocultas,
            "drx_comprimento_onda": float(self.cmb_lambda.currentData()),
            "drx_normalizar": self.chk_normalizar.isChecked(),
            "drx_empilhar": self.chk_empilhar.isChecked(),
            "drx_espacamento": self.spn_espacamento.value(),
            "drx_mostrar_hkl": self.chk_hkl.isChecked(),
            "drx_hkl_minimo": self.spn_hkl_min.value(),
            "drx_hkl_amostra": self.cmb_hkl_amostra.currentText() or ROTULO_AUTOMATICO,
            "drx_espessura": self.spn_espessura.value(),
            "drx_rotulo_amostras": "Ao lado da curva" if self.chk_rotulo_lado.isChecked() else "Legenda",
        }

    def obter_metadados(self) -> dict:
        return {
            "titulo_dia": self.titulo_dia,
            "titulo_grafico": self.txt_titulo.text(),
            "rotulo_x": self.txt_rotulo_x.text(),
            "rotulo_y": self.txt_rotulo_y.text(),
            "min_x": self.spn_min_x.value(),
            "max_x": self.spn_max_x.value(),
            "min_y": 0.0,
            "max_y": 0.0,
            "rotulo_s1": "", "rotulo_s2": "", "rotulo_s3": "", "rotulo_s4": "",
        }

    def _faixa_completa(self, *_, emitir=True):
        x = pd.to_numeric(self.df.iloc[:, 0], errors="coerce").dropna() if len(self.df) else pd.Series(dtype=float)
        estava = self._atualizando
        self._atualizando = True
        self.spn_min_x.setValue(float(np.floor(x.min() * 10) / 10) if len(x) else 10.0)
        self.spn_max_x.setValue(float(np.ceil(x.max() * 10) / 10) if len(x) else 80.0)
        self._atualizando = estava
        if emitir:
            self._emitir()

    # ------------------------------------------------------------------ amostras
    def importar_dialogo(self):
        caminhos, _ = QFileDialog.getOpenFileNames(self, "Importar difratogramas", "", FILTRO_DIFRATOGRAMAS)
        if caminhos:
            self.importarSolicitado.emit(caminhos)

    def importar_arquivos(self, caminhos: list) -> int:
        """Importa difratogramas e CIFs (separados pela extensão). Devolve quantos arquivos entraram."""
        cifs = [c for c in caminhos if c.lower().endswith(".cif")]
        outros = [c for c in caminhos if not c.lower().endswith(".cif")]
        novos, erros = [], []
        for c in outros:
            try:
                novos.append(ler_difratograma(c))
            except Exception as e:  # arquivo ruim não impede os demais
                erros.append(f"{os.path.basename(c)}: {e}")
        if novos:
            existentes = difratogramas_do_dataframe(self.df)
            lam = novos[0].comprimento_onda
            primeira_vez = len(existentes) == 0
            self.df = dataframe_de_difratogramas(existentes + novos)
            if primeira_vez:
                idx = min(range(self.cmb_lambda.count()), key=lambda i: abs(self.cmb_lambda.itemData(i) - lam))
                self._atualizando = True
                self.cmb_lambda.setCurrentIndex(idx)
                self._atualizando = False
            self._preencher_listas()
            self._faixa_completa(emitir=False)
        n_fases = sum(self._adicionar_cif(c, erros) for c in cifs)
        if erros:
            QMessageBox.warning(self, "Alguns arquivos não foram importados", "\n\n".join(erros))
        if novos or n_fases:
            self._emitir()
        return len(novos) + n_fases

    def _amostra_editada(self, item):
        if self._atualizando:
            return
        antigo, novo = item.data(Qt.UserRole), item.text().strip()
        if novo and novo != antigo:
            if novo in self.df.columns:
                self._atualizando = True
                item.setText(antigo)
                self._atualizando = False
                return
            self.df = self.df.rename(columns={antigo: novo})
            item.setData(Qt.UserRole, novo)
            self._preencher_listas()
        self._emitir()

    def _mover_amostra(self, passo):
        linha = self.lista_amostras.currentRow()
        cols = list(self.df.columns[1:])
        alvo = linha + passo
        if linha < 0 or not 0 <= alvo < len(cols):
            return
        cols[linha], cols[alvo] = cols[alvo], cols[linha]
        self._ocultas = set(self.obter_config()["drx_amostras_ocultas"])
        self.df = self.df[[self.df.columns[0], *cols]]
        self._preencher_listas()
        self.lista_amostras.setCurrentRow(alvo)
        self._emitir()

    def _remover_amostra(self):
        item = self.lista_amostras.currentItem()
        if item is None:
            return
        self._ocultas = set(self.obter_config()["drx_amostras_ocultas"])
        self.df = self.df.drop(columns=[item.data(Qt.UserRole)])
        if len(self.df.columns) > 1:
            self.df = self.df.dropna(how="all", subset=list(self.df.columns[1:])).reset_index(drop=True)
        self._preencher_listas()
        self._emitir()

    def exportar_maud_dialogo(self):
        pasta = QFileDialog.getExistingDirectory(self, "Pasta para os arquivos do MAUD")
        if not pasta:
            return
        gravados = []
        for dif in difratogramas_do_dataframe(self.df):
            nome = "".join(ch if ch.isalnum() or ch in "-_. " else "_" for ch in dif.nome).strip() or "amostra"
            gravados.append(exportar_para_maud(dif, os.path.join(pasta, f"{nome}_maud.txt")))
        QMessageBox.information(
            self, "Arquivos para o MAUD",
            f"{len(gravados)} arquivo(s) gravado(s) em:\n{pasta}\n\n"
            "No MAUD: Datasets → Import → escolha o arquivo (2θ e intensidade).",
        )

    # ------------------------------------------------------------------ fases
    def adicionar_cif_dialogo(self):
        caminhos, _ = QFileDialog.getOpenFileNames(self, "Adicionar fases (CIF)", "", "CIF (*.cif);;Todos (*)")
        erros = []
        n = sum(self._adicionar_cif(c, erros) for c in caminhos)
        if erros:
            QMessageBox.warning(self, "CIF não importado", "\n\n".join(erros))
        if n:
            self._emitir()

    def _adicionar_cif(self, caminho, erros) -> int:
        try:
            fase = Fase.abrir(caminho)
        except Exception as e:
            erros.append(f"{os.path.basename(caminho)}: {e}")
            return 0
        cor = CORES_FASES[len(self.fases) % len(CORES_FASES)]
        self.fases.append(fase.para_dict(cor=cor))
        self._preencher_listas()
        self.lista_fases.setCurrentRow(len(self.fases) - 1)
        return 1

    def _fase_editada(self, item):
        if self._atualizando:
            return
        i = self.lista_fases.row(item)
        if 0 <= i < len(self.fases):
            self.fases[i]["visivel"] = item.checkState() == Qt.Checked
            self._emitir()

    def _trocar_cor_fase(self, item):
        i = self.lista_fases.row(item)
        cor = QColorDialog.getColor(QColor(self.fases[i].get("cor") or "#b91c1c"), self, "Cor da fase")
        if cor.isValid():
            self.fases[i]["cor"] = cor.name()
            self._preencher_listas()
            self._emitir()

    def _remover_fase(self):
        i = self.lista_fases.currentRow()
        if 0 <= i < len(self.fases):
            del self.fases[i]
            self._preencher_listas()
            self._emitir()

    def _mostrar_info_fase(self, i):
        if not 0 <= i < len(self.fases):
            self.lbl_fase_info.setText("")
            return
        try:
            f = Fase.de_cif(self.fases[i]["cif"], self.fases[i].get("nome"))
        except ValueError as e:
            self.lbl_fase_info.setText(str(e))
            return
        a, b, c, al, be, ga = f.celula
        texto = f"{f.grupo_espacial or 'grupo espacial ?'} · a={a:g} b={b:g} c={c:g} Å · α={al:g} β={be:g} γ={ga:g}°"
        if f.avisos:
            texto += "\n⚠ " + "; ".join(f.avisos[:2])
        self.lbl_fase_info.setText(texto)

    # ------------------------------------------------------------------ arrastar e soltar
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        caminhos = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if caminhos:
            self.importarSolicitado.emit(caminhos)
            event.acceptProposedAction()
