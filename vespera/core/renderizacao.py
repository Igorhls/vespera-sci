"""
Renderização de um gráfico do Vespera Sci a partir de dados, metadados e configuração, sem interface.

É o mesmo caminho usado pela janela principal, pela linha de comando (`vespera render`) e por scripts,
de modo que a figura exportada é idêntica em todos eles.

Entradas:
- tipo: "linhas", "barras", "dispersao" ou "boxplot".
- df: tabela de dados (primeira coluna = identificador).
- cfg: configuração completa (DEFAULT_CONFIG + a do projeto), incluindo os estados "show_*" das séries.
- meta: títulos, rótulos e limites dos eixos (ver METADADOS_PADRAO).
"""

from vespera.config.themes import (
    COORDENADAS_LEGENDA_PRESET,
    DEFAULT_CONFIG,
    MAPA_HACHURAS,
    PALETAS_BARRAS,
    PALETAS_BARRAS_HACHURAS,
    PALETAS_DISPERSAO,
    PALETAS_LINHAS,
)
from matplotlib.figure import Figure

from vespera.core.plot_engine import (
    MODO_DESVIO_ERRO,
    renderizar_grafico_barras,
    renderizar_grafico_boxplot,
    renderizar_grafico_dispersao,
    renderizar_grafico_linhas,
)

TIPOS_GRAFICO = ("linhas", "barras", "dispersao", "boxplot", "drx")

# Tamanho da figura exportada (o mesmo da folha mostrada na janela)
LARGURA_FIGURA_POL = 8.5
ALTURA_FIGURA_POL = 5.3

# Configuração de exportação por formato; a janela usa os mesmos valores
FORMATOS_EXPORTACAO = {
    "png": {"format": "png", "dpi": 300},
    "tif": {"format": "tiff", "dpi": 600, "pil_kwargs": {"compression": "tiff_lzw"}},
    "tiff": {"format": "tiff", "dpi": 600, "pil_kwargs": {"compression": "tiff_lzw"}},
    "pdf": {"format": "pdf"},
    "svg": {"format": "svg"},
}

METADADOS_PADRAO = {
    "titulo_grafico": "",
    "rotulo_x": "",
    "rotulo_y": "",
    "min_y": 0.0,
    "max_y": 0.0,
    "min_x": 0.0,
    "max_x": 0.0,
    "rotulo_s1": "Bosque",
    "rotulo_s2": "Desvio/p",
    "rotulo_s3": "Estacionamento",
    "rotulo_s4": "Desvio/p",
}

SERIES_LINHAS_PADRAO = ["Manha", "Tarde", "Noite"]
SERIES_BOXPLOT_CONTROLADAS = ["Bosque", "Estacionamento"]
CORES_BOXPLOT = {"Bosque": "#2ca02c", "Estacionamento": "#d95f02", "Ambiente A": "#3b82f6", "Ambiente B": "#f59e0b"}
LISTA_MARCADORES = ["o", "s", "^", "D", "v", "<", ">", "p", "*"]
LISTA_LINHAS = ["-", "--", "-.", ":"]


def config_completa(cfg: dict = None) -> dict:
    """DEFAULT_CONFIG com a configuração do projeto por cima."""
    completa = dict(DEFAULT_CONFIG)
    completa.update(cfg or {})
    return completa


def _valor_hachura(valor):
    """Aceita o valor do matplotlib ("//") ou o nome mostrado na interface ("Diagonal Direita (//)")."""
    if valor in MAPA_HACHURAS:
        return MAPA_HACHURAS[valor]
    if valor in (None, "", "None"):
        return None
    return valor


def cores_linhas(cfg: dict) -> dict:
    paleta = cfg.get("opcao_paleta", "")
    if paleta in PALETAS_LINHAS:
        return PALETAS_LINHAS[paleta]
    return {
        "Manha": cfg.get("cor_manha", "#222222"),
        "Tarde": cfg.get("cor_tarde", "#e74c3c"),
        "Noite": cfg.get("cor_noite", "#2980b9"),
    }


def cores_barras(cfg: dict) -> dict:
    paleta = cfg.get("opcao_paleta_barras", "")
    if paleta in PALETAS_BARRAS:
        return PALETAS_BARRAS[paleta]
    return {
        "Bosque": cfg.get("cor_bosque", "#2ca02c"),
        "Desvio_Bosque": cfg.get("cor_desvio_bosque", "#98df8a"),
        "Estacionamento": cfg.get("cor_estacionamento", "#d95f02"),
        "Desvio_Estacionamento": cfg.get("cor_desvio_estacionamento", "#fdae6b"),
    }


def hachuras_barras(cfg: dict) -> dict:
    paleta = cfg.get("opcao_paleta_barras", "")
    if "Personalizada" not in paleta and paleta in PALETAS_BARRAS_HACHURAS:
        return PALETAS_BARRAS_HACHURAS[paleta]
    return {
        "Bosque": _valor_hachura(cfg.get("hachura_bosque")),
        "Desvio_Bosque": _valor_hachura(cfg.get("hachura_desvio_bosque")),
        "Estacionamento": _valor_hachura(cfg.get("hachura_estacionamento")),
        "Desvio_Estacionamento": _valor_hachura(cfg.get("hachura_desvio_estacionamento")),
    }


def cores_dispersao(cfg: dict) -> dict:
    paleta = cfg.get("opcao_paleta_dispersao", "")
    if "Personalizada" not in paleta and paleta in PALETAS_DISPERSAO:
        cores = dict(PALETAS_DISPERSAO[paleta])
        cores.setdefault("ic", cores.get("reta", "#3b82f6"))
        return cores
    reta = cfg.get("cor_reta_dispersao", "#3b82f6")
    return {
        "pontos": cfg.get("cor_pontos_dispersao", "#5b9bd5"),
        "borda_pontos": cfg.get("cor_borda_pontos_dispersao", "#41719c"),
        "reta": reta,
        "ic": reta,
    }


def loc_legenda(cfg: dict) -> str:
    preset = cfg.get("posicao_preset", "")
    if preset in COORDENADAS_LEGENDA_PRESET:
        return COORDENADAS_LEGENDA_PRESET[preset][2]
    return "upper right"


def series_barras_ativas(cfg: dict) -> list:
    chaves = (
        ("Bosque", "show_bosque"),
        ("Desvio_Bosque", "show_desvio_bosque"),
        ("Estacionamento", "show_estacionamento"),
        ("Desvio_Estacionamento", "show_desvio_estacionamento"),
    )
    return [serie for serie, chave in chaves if cfg.get(chave, True)]


def series_dispersao_ativas(cfg: dict) -> dict:
    return {
        "pontos": bool(cfg.get("show_pontos_dispersao", True)),
        "reta": bool(cfg.get("show_reta_dispersao", True)),
        "r2": bool(cfg.get("show_r2_dispersao", True)),
    }


def series_linhas_ativas(cfg: dict, colunas_series: list) -> list:
    """Séries Manhã/Tarde/Noite seguem os "show_*" do projeto; tabelas com outras colunas mostram todas."""
    if colunas_series == SERIES_LINHAS_PADRAO:
        chaves = {"Manha": "show_manha", "Tarde": "show_tarde", "Noite": "show_noite"}
        return [c for c in colunas_series if cfg.get(chaves[c], True)]
    return list(colunas_series)


def _estilos_linhas(cfg: dict, colunas_series: list):
    """Traço, marcador e rótulo de legenda de cada série do gráfico de linhas."""
    modo_linhas = cfg.get("modo_estilo_linhas", "Opção 1: Linha + Símbolo (Line + Symbol)")
    descritivo = cfg.get("rotulos_descritivos_legenda", True)
    simples = {"Manha": "Manhã", "Tarde": "Tarde", "Noite": "Noite"}

    if colunas_series == SERIES_LINHAS_PADRAO:
        if "Opção 1" in modo_linhas or (cfg.get("com_marcadores") and not cfg.get("com_linhas_distintas")):
            rotulos = {"Manha": "Manhã (Bolinha)", "Tarde": "Tarde (Quadrado)", "Noite": "Noite (Triângulo)"}
            return {c: "-" for c in colunas_series}, True, {"Manha": "o", "Tarde": "s", "Noite": "^"}, (
                rotulos if descritivo else simples
            )
        if "Opção 2" in modo_linhas or (cfg.get("com_linhas_distintas") and not cfg.get("com_marcadores")):
            rotulos = {"Manha": "Manhã (Tracejada)", "Tarde": "Tarde (Contínua)", "Noite": "Noite (Pontilhada)"}
            return {"Manha": "--", "Tarde": "-", "Noite": ":"}, False, None, (rotulos if descritivo else simples)
        if "Personalizado" in modo_linhas:
            estilos = {
                "Manha": cfg.get("traco_manha", "-"),
                "Tarde": cfg.get("traco_tarde", "-"),
                "Noite": cfg.get("traco_noite", "-"),
            }
            marcadores = {
                "Manha": cfg.get("marcador_manha", "o"),
                "Tarde": cfg.get("marcador_tarde", "s"),
                "Noite": cfg.get("marcador_noite", "^"),
            }
            com_marcadores = any(v not in (None, "", "None") for v in marcadores.values())
            return estilos, com_marcadores, marcadores, simples
        return {c: "-" for c in colunas_series}, False, None, simples

    if "Opção 2" in modo_linhas:
        estilos = {c: LISTA_LINHAS[i % len(LISTA_LINHAS)] for i, c in enumerate(colunas_series)}
        return estilos, False, None, {c: c for c in colunas_series}
    marcadores = {c: LISTA_MARCADORES[i % len(LISTA_MARCADORES)] for i, c in enumerate(colunas_series)}
    return {c: "-" for c in colunas_series}, True, marcadores, {c: c for c in colunas_series}


def _configs_eixos(cfg: dict):
    bordas = {
        "topo": cfg["borda_top"],
        "baixo": cfg["borda_bottom"],
        "esquerda": cfg["borda_left"],
        "direita": cfg["borda_right"],
        "cor": cfg["cor_moldura"],
        "espessura": cfg["esp_moldura"],
    }
    ticks = {
        "topo": cfg["ticks_topo"],
        "direita": cfg["ticks_dir"],
        "baixo": cfg["ticks_baixo"],
        "esquerda": cfg["ticks_esq"],
        "direcao": "in" if "dentro" in cfg["direcao_ticks"] else "out",
        "minor_ticks": cfg["minor_ticks"],
        "intervalo_y": float(cfg.get("intervalo_ticks_y", 0.0)),
        "intervalo_x": float(cfg.get("intervalo_ticks_x", 0.0)),
    }
    legenda = {
        "exibir": cfg["exibir_legenda"],
        "pos_x": cfg["leg_x"],
        "pos_y": cfg["leg_y"],
        "loc": loc_legenda(cfg),
        "orientacao": cfg["orientacao_leg"].split(" ")[0],
        "moldura": cfg["moldura_legenda"],
    }
    return bordas, ticks, legenda


def rotulos_barras(meta: dict) -> dict:
    return {
        "Bosque": meta["rotulo_s1"],
        "Desvio_Bosque": meta["rotulo_s2"],
        "Estacionamento": meta["rotulo_s3"],
        "Desvio_Estacionamento": meta["rotulo_s4"],
    }


def renderizar(tipo: str, df, cfg: dict, meta: dict, fig=None, series_linhas=None, series_boxplot=None):
    """
    Desenha o gráfico em `fig` (ou numa Figure nova, se None) e a devolve.

    series_linhas / series_boxplot: séries visíveis escolhidas na interface. Quando None, valem os "show_*"
    da configuração (linhas Manhã/Tarde/Noite) ou todas as séries.
    """
    if tipo not in TIPOS_GRAFICO:
        raise ValueError(f"Tipo de gráfico desconhecido: {tipo!r}. Use um de: {', '.join(TIPOS_GRAFICO)}.")
    cfg = config_completa(cfg)
    meta = {**METADADOS_PADRAO, **(meta or {})}
    bordas, ticks, legenda = _configs_eixos(cfg)
    if fig is None:
        # Mesmo tamanho da folha da janela: a exportação sai idêntica à da interface
        fig = Figure(figsize=(LARGURA_FIGURA_POL, ALTURA_FIGURA_POL), dpi=100)
    if tipo == "drx":
        # Import tardio: o módulo de DRX (CIF, reflexões) só carrega quando há um difratograma
        from vespera.core.drx_grafico import renderizar_difratograma

        return renderizar_difratograma(df, cfg, meta, fig=fig, bordas=bordas, ticks=ticks, legenda=legenda)
    comuns = {
        "df": df,
        "titulo_grafico": meta["titulo_grafico"],
        "rotulo_x": meta["rotulo_x"],
        "rotulo_y": meta["rotulo_y"],
        "min_y": meta["min_y"],
        "max_y": meta["max_y"],
        "fonte_nome": cfg["opcao_fonte"],
        "tamanho_fonte": cfg["tamanho_fonte"],
        "bordas_config": bordas,
        "ticks_config": ticks,
        "legenda_config": legenda,
        "exibir_grade": cfg["exibir_grade"],
        "fig": fig,
    }

    if tipo == "linhas":
        col_id = df.columns[0] if len(df.columns) > 0 else "Pontos"
        colunas_series = [c for c in df.columns if c != col_id]
        ativas = series_linhas if series_linhas else series_linhas_ativas(cfg, colunas_series)
        if not ativas:
            ativas = colunas_series
        estilos, com_marcadores, marcadores, rotulos = _estilos_linhas(cfg, colunas_series)
        renderizar_grafico_linhas(
            **comuns,
            series_ativas=ativas,
            cores_periodos=cores_linhas(cfg),
            estilos_linhas=estilos,
            espessura_linha=cfg["espessura_linha"],
            com_marcadores=com_marcadores,
            marcadores_map=marcadores,
            rotulos_legenda=rotulos,
            tamanho_marcador=float(cfg.get("tamanho_marcador", 6.0)),
            marcadores_vazados="Monocromático" in cfg.get("opcao_paleta", ""),
        )
    elif tipo == "dispersao":
        cores = cores_dispersao(cfg)
        ativas = series_dispersao_ativas(cfg)
        renderizar_grafico_dispersao(
            **comuns,
            min_x=meta.get("min_x", 0.0),
            max_x=meta.get("max_x", 0.0),
            cor_pontos=cores.get("pontos", "#5b9bd5"),
            cor_borda_pontos=cores.get("borda_pontos", "#41719c"),
            marcador_pontos=cfg.get("marcador_pontos_dispersao", "o"),
            tamanho_pontos=float(cfg.get("tamanho_pontos_dispersao", 7.0)),
            exibir_pontos=ativas["pontos"],
            exibir_reta=ativas["reta"] and cfg.get("exibir_reta_dispersao", True),
            cor_reta=cores.get("reta", "#3b82f6"),
            estilo_reta=cfg.get("estilo_reta_dispersao", ":"),
            espessura_reta=float(cfg.get("espessura_reta_dispersao", 1.8)),
            exibir_r2=ativas["r2"] and cfg.get("exibir_r2_dispersao", True),
            exibir_equacao=cfg.get("exibir_equacao_dispersao", False),
            exibir_banda=cfg.get("exibir_banda_dispersao", False),
            exibir_rotulos_pontos=cfg.get("exibir_rotulos_pontos_dispersao", False),
            posicao_r2=cfg.get("posicao_r2_dispersao", "Junto à Reta (Superior)"),
            intervalo_ticks_x=float(cfg.get("intervalo_ticks_x", 0.0)),
            intervalo_ticks_y=float(cfg.get("intervalo_ticks_y", 0.0)),
        )
    elif tipo == "boxplot":
        renderizar_grafico_boxplot(
            **comuns,
            series_ativas=series_boxplot if series_boxplot is not None else list(SERIES_BOXPLOT_CONTROLADAS),
            cores_series=CORES_BOXPLOT,
            largura_box=cfg.get("largura_box", 0.5),
            mostrar_medias=cfg.get("mostrar_medias", True),
            mostrar_outliers=cfg.get("mostrar_outliers", True),
            mostrar_pontos=cfg.get("mostrar_pontos_jitter", False),
            intervalo_ticks_y=float(cfg.get("intervalo_ticks_y", 0.0)),
            series_controladas=SERIES_BOXPLOT_CONTROLADAS,
        )
    else:
        renderizar_grafico_barras(
            **comuns,
            series_barras_ativas=series_barras_ativas(cfg),
            cores_barras=cores_barras(cfg),
            rotulos_legenda=rotulos_barras(meta),
            exibir_valores=cfg["exibir_valores_barras"],
            formato_decimais=cfg["formato_decimais_barras"],
            negrito_valores=cfg["negrito_valores_barras"],
            largura_grupo=cfg["largura_grupo_barras"],
            hachuras_barras=hachuras_barras(cfg),
            espaco_subgrupos=float(cfg.get("espaco_subgrupos_barras", 0.35)),
            espaco_barras=float(cfg.get("espaco_barras", 0.0)),
            modo_desvio=cfg.get("modo_desvio_barras", MODO_DESVIO_ERRO),
        )
    return fig


def formato_por_extensao(caminho: str) -> str:
    ext = caminho.rsplit(".", 1)[-1].lower() if "." in caminho else ""
    if ext not in FORMATOS_EXPORTACAO:
        raise ValueError(
            f"Formato '{ext or caminho}' não suportado. Use: .png, .tif, .pdf ou .svg."
        )
    return ext


def exportar_figura(fig, caminho: str, dpi: float = None) -> str:
    """Salva a figura no formato indicado pela extensão, com o DPI padrão de publicação (ou o informado)."""
    opcoes = dict(FORMATOS_EXPORTACAO[formato_por_extensao(caminho)])
    if dpi:
        opcoes["dpi"] = float(dpi)
    fig.savefig(caminho, bbox_inches="tight", **opcoes)
    return caminho
