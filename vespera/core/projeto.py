"""
Projeto do Vespera Sci: dados, títulos, limites e configuração visual de um gráfico.

Formato em disco: JSON (.vespera ou .json), o mesmo gravado pela janela ("Salvar como" / "Backup").

Uso em scripts:

    from vespera.core import Projeto

    proj = Projeto.abrir("campanha_agosto.vespera")
    proj.exportar("figura.pdf")
    proj.exportar("figura.tif")            # TIFF 600 DPI LZW

    novo = Projeto(tipo="barras", dados=df, titulo_grafico="TA")
    novo.salvar("barras.vespera")
"""

import json
import os

import numpy as np
import pandas as pd

from vespera.config.presets import PRESETS_BARRAS, PRESETS_BOXPLOT, PRESETS_DISPERSAO, PRESETS_LINHAS
from vespera.core.paths import gravar_json_atomico
from vespera.core.project_manager import ProjectManager
from vespera.core.renderizacao import TIPOS_GRAFICO, config_completa, exportar_figura, renderizar

EXTENSOES_PROJETO = (".vespera", ".json")

# Colunas fixas dos modos com estrutura definida (linhas aceita qualquer quantidade de séries)
COLUNAS_POR_TIPO = {
    "dispersao": ["Ponto", "X", "Y"],
    "barras": ["Mes", "Bosque", "Desvio_Bosque", "Estacionamento", "Desvio_Estacionamento"],
}
COLUNAS_LINHAS_PADRAO = ["Pontos", "Manha", "Tarde", "Noite"]

# Valores usados quando o arquivo não os define (os mesmos que a janela aplica ao abrir um projeto)
PADROES_POR_TIPO = {
    "dispersao": {"titulo_dia": "BOSQUE URA x Ta", "titulo_grafico": "BOSQUE URA x Ta", "min_y": 34.5, "max_y": 38.0},
    "barras": {"titulo_dia": "TA", "titulo_grafico": "", "min_y": 0.0, "max_y": 35.0},
    "linhas": {"titulo_dia": "Dia 14 de agosto", "titulo_grafico": "DIA 14 DE AGOSTO - BOSQUE", "min_y": 24.0, "max_y": 33.0},
    "drx": {"titulo_dia": "Difratogramas", "titulo_grafico": "", "min_y": 0.0, "max_y": 0.0},
}
ROTULOS_PADRAO_DRX = {"rotulo_x": "2θ (graus)", "rotulo_y": "Intensidade (u.a.)"}


def _dados_exemplo(tipo: str) -> pd.DataFrame:
    if tipo == "drx":
        from vespera.core.drx import projeto_exemplo_dict

        return projeto_exemplo_dict()["df"]
    if tipo == "dispersao":
        return PRESETS_DISPERSAO["BOSQUE — URA x Ta (Regressão R² = 0,334)"]["df"].copy()
    if tipo == "barras":
        return PRESETS_BARRAS["TA — Média e Desvio Padrão (Agosto e Dezembro)"]["df"].copy()
    if tipo == "boxplot":
        return next(iter(PRESETS_BOXPLOT.values()))["df"].copy()
    return PRESETS_LINHAS["Dia 14 de Agosto"]["df"].copy()


def dataframe_do_projeto(proj: dict) -> pd.DataFrame:
    """Monta a tabela do projeto, completando colunas ausentes. Sem dados, usa o exemplo do tipo."""
    tipo = proj.get("tipo_grafico", "linhas")
    registros = proj.get("dados") or []
    if not registros:
        return _dados_exemplo(tipo)

    df = pd.DataFrame(registros)
    colunas = COLUNAS_POR_TIPO.get(tipo)
    if colunas is None:  # linhas e boxplot: colunas livres, na ordem gravada
        colunas_salvas = proj.get("colunas")
        if colunas_salvas and all(c in df.columns for c in colunas_salvas):
            return df[colunas_salvas].copy()
        if tipo == "linhas" and {"Manha", "Tarde", "Noite"}.intersection(df.columns):
            colunas = COLUNAS_LINHAS_PADRAO
        else:
            return df.copy()
    for i, col in enumerate(colunas):
        if col not in df.columns:
            df[col] = "" if i == 0 else np.nan
    return df[colunas].copy()


def _rotulo_x_padrao(tipo: str) -> str:
    return {"linhas": "Pontos", "barras": "TA", "boxplot": "Ambientes"}.get(tipo, "URA (%)")


class Projeto:
    """Um gráfico do Vespera Sci: tipo, tabela de dados, títulos, limites e configuração visual."""

    def __init__(
        self,
        tipo: str = "linhas",
        dados: pd.DataFrame = None,
        nome: str = "",
        titulo_dia: str = None,
        titulo_grafico: str = None,
        min_y: float = None,
        max_y: float = None,
        config: dict = None,
    ):
        if tipo not in TIPOS_GRAFICO:
            raise ValueError(f"Tipo de gráfico desconhecido: {tipo!r}. Use um de: {', '.join(TIPOS_GRAFICO)}.")
        padroes = PADROES_POR_TIPO.get(tipo, PADROES_POR_TIPO["linhas"])
        self.tipo = tipo
        self.dados = dados.copy() if dados is not None else _dados_exemplo(tipo)
        self.titulo_dia = padroes["titulo_dia"] if titulo_dia is None else titulo_dia
        self.titulo_grafico = padroes["titulo_grafico"] if titulo_grafico is None else titulo_grafico
        self.min_y = float(padroes["min_y"] if min_y is None else min_y)
        self.max_y = float(padroes["max_y"] if max_y is None else max_y)
        self.config = dict(config or {})
        if dados is None and tipo == "drx" and "drx_fases" not in self.config:
            from vespera.core.drx import projeto_exemplo_dict

            self.config.update(projeto_exemplo_dict()["config"])  # exemplo vem com a fase CeO2 marcada
        self.nome = nome or self.titulo_dia or "Meu Projeto"
        self.caminho = None

    # ---------- leitura e gravação ----------
    @classmethod
    def de_dict(cls, proj: dict) -> "Projeto":
        if not isinstance(proj, dict) or "dados" not in proj:
            raise ValueError("Arquivo de projeto inválido: falta o campo 'dados'.")
        tipo = proj.get("tipo_grafico", "linhas")
        projeto = cls(
            tipo=tipo,
            dados=dataframe_do_projeto(proj),
            nome=proj.get("nome_projeto", proj.get("titulo_dia", "")),
            titulo_dia=proj.get("titulo_dia"),
            titulo_grafico=proj.get("titulo_grafico"),
            min_y=proj.get("min_y"),
            max_y=proj.get("max_y"),
            config=proj.get("config", {}),
        )
        return projeto

    @classmethod
    def abrir(cls, caminho: str) -> "Projeto":
        with open(caminho, "r", encoding="utf-8") as f:
            try:
                dados = json.load(f)
            except ValueError as e:
                raise ValueError(f"{caminho} não é um projeto do Vespera Sci (JSON inválido: {e}).") from e
        projeto = cls.de_dict(dados)
        projeto.caminho = os.path.abspath(caminho)
        return projeto

    def para_dict(self) -> dict:
        return ProjectManager.construir_payload(
            nome_projeto=self.nome,
            tipo_grafico=self.tipo,
            df=self.dados,
            titulo_dia=self.titulo_dia,
            titulo_grafico=self.titulo_grafico,
            min_y=self.min_y,
            max_y=self.max_y,
            cfg=self.config,
        )

    def salvar(self, caminho: str = None) -> str:
        caminho = caminho or self.caminho
        if not caminho:
            raise ValueError("Informe o caminho do arquivo (.vespera ou .json).")
        gravar_json_atomico(caminho, self.para_dict())
        self.caminho = os.path.abspath(caminho)
        return self.caminho

    # ---------- renderização ----------
    def config_completa(self) -> dict:
        return config_completa(self.config)

    def metadados(self) -> dict:
        """Títulos, rótulos e limites dos eixos, como a janela os mostra ao abrir o projeto."""
        cfg = self.config_completa()
        if self.tipo == "drx":
            return self._metadados_drx(cfg)
        meta = {
            "titulo_grafico": self.titulo_grafico,
            "rotulo_x": str(cfg.get("rotulo_x", _rotulo_x_padrao(self.tipo))),
            "rotulo_y": str(cfg.get("rotulo_y", "Temperatura do ar (°C)")),
            "min_y": round(self.min_y, 1),
            "max_y": round(self.max_y, 1),
            "rotulo_s1": str(cfg.get("rotulo_s1") or "Bosque"),
            "rotulo_s2": str(cfg.get("rotulo_s2") or "Desvio/p"),
            "rotulo_s3": str(cfg.get("rotulo_s3") or "Estacionamento"),
            "rotulo_s4": str(cfg.get("rotulo_s4") or "Desvio/p"),
        }
        x = None
        if self.tipo == "dispersao" and "X" in self.dados.columns:
            x = pd.to_numeric(self.dados["X"], errors="coerce").dropna()
        for chave, func, padrao in (("min_x", "min", 34.0), ("max_x", "max", 37.0)):
            valor = cfg.get(chave)
            if valor is None:
                valor = getattr(x, func)() if x is not None and len(x) else padrao
            meta[chave] = round(float(valor), 1)
        return meta

    def _metadados_drx(self, cfg: dict) -> dict:
        meta = {"titulo_grafico": self.titulo_grafico, "min_y": 0.0, "max_y": 0.0}
        for chave, padrao in ROTULOS_PADRAO_DRX.items():
            meta[chave] = str(self.config.get(chave) or padrao)
        x = pd.to_numeric(self.dados.iloc[:, 0], errors="coerce").dropna() if len(self.dados.columns) else []
        for chave, func, padrao in (("min_x", "min", 10.0), ("max_x", "max", 80.0)):
            valor = self.config.get(chave)
            if valor is None:
                valor = getattr(x, func)() if len(x) else padrao
            meta[chave] = round(float(valor), 2)
        return meta

    def renderizar(self, fig=None):
        """Desenha o gráfico e devolve a matplotlib.figure.Figure."""
        return renderizar(self.tipo, self.dados, self.config_completa(), self.metadados(), fig=fig)

    def exportar(self, caminho: str, dpi: float = None) -> str:
        """Exporta a figura (.png 300 DPI, .tif 600 DPI, .pdf ou .svg, pela extensão)."""
        return exportar_figura(self.renderizar(), caminho, dpi=dpi)

    def resumo(self) -> dict:
        """Informações para listagem (linha de comando, plugins)."""
        col_id = self.dados.columns[0] if len(self.dados.columns) else ""
        return {
            "nome": self.nome,
            "tipo": self.tipo,
            "titulo_grafico": self.titulo_grafico,
            "linhas": int(len(self.dados)),
            "identificador": col_id,
            "series": [c for c in self.dados.columns if c != col_id],
            "limites_y": [self.min_y, self.max_y],
        }

    def __repr__(self):
        return f"Projeto(tipo={self.tipo!r}, nome={self.nome!r}, linhas={len(self.dados)})"


def abrir(caminho: str) -> Projeto:
    """Atalho para Projeto.abrir."""
    return Projeto.abrir(caminho)
