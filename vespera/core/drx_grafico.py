"""
Gráfico de difratograma (DRX): amostras empilhadas, intensidade em unidades arbitrárias e marcas
das fases cristalinas (posições calculadas do CIF) com os índices hkl. Sem Qt.
"""

import re

import numpy as np
from matplotlib import ticker

from vespera.config.themes import DEFAULT_CONFIG
from vespera.core.drx import COMPRIMENTO_ONDA_PADRAO, difratogramas_do_dataframe, fase_do_dict
from vespera.core.plot_engine import (
    _aplicar_bordas,
    _aplicar_ticks,
    _aplicar_titulo_e_rotulos,
    _criar_legenda,
    _formatar_tick_ptbr,
    _preparar_figura,
    configurar_fonte_matplotlib,
)

CORES_AMOSTRAS = ["#111827", "#1d4ed8", "#15803d", "#7c3aed", "#0e7490", "#a16207", "#be185d", "#4b5563"]
CORES_FASES = ["#b91c1c", "#1d4ed8", "#15803d", "#7c3aed", "#c2410c", "#0e7490"]

# Opções do gráfico de DRX: chaves "drx_*" do DEFAULT_CONFIG
CONFIG_DRX_PADRAO = {k: v for k, v in DEFAULT_CONFIG.items() if k.startswith("drx_")}


def formula_quimica(nome: str) -> str:
    """CeO2 -> CeO$_2$ (subscrito no gráfico). Nomes com espaço ou já em mathtext ficam como estão."""
    if "$" in nome or " " in nome.strip() or not re.fullmatch(r"(?:[A-Z][a-z]?\d*(?:\.\d+)?|[()\[\]]\d*)+", nome):
        return nome
    return re.sub(r"(\d+(?:\.\d+)?)", r"$_{\1}$", nome)


def _curva_da_fase(curvas, reflexoes, escolha, largura_faixa):
    """Amostra sobre a qual escrever os índices hkl de uma fase. "Automático": a que tem mais intensidade
    nas posições calculadas da fase (picos que "batem" com as marcas), não a curva mais alta."""
    if escolha and escolha != "Automático":
        for c in curvas:
            if c[0] == escolha:
                return c
    janela = max(largura_faixa * 0.004, 0.15)
    pesos = np.array([r.intensidade for r in reflexoes])

    def encaixe(curva):
        _, x, yd, base, altura = curva
        y = (yd - base) / altura if altura > 0 else yd * 0
        fundo = float(np.nanmedian(y))
        excesso = []
        for r in reflexoes:
            perto = np.abs(x - r.dois_theta) <= janela
            excesso.append(float(np.nanmax(y[perto])) - fundo if perto.any() else 0.0)
        return float(np.dot(pesos, excesso) / pesos.sum())

    return max(curvas, key=encaixe)


def _faixa_x(difs, meta):
    xs = [d.dois_theta for d in difs if len(d)]
    x0 = min(float(x.min()) for x in xs) if xs else 10.0
    x1 = max(float(x.max()) for x in xs) if xs else 80.0
    mn, mx = meta.get("min_x"), meta.get("max_x")
    if mn is not None and mx is not None and float(mx) > float(mn) and (float(mn), float(mx)) != (0.0, 0.0):
        return float(mn), float(mx)
    return x0, x1


def renderizar_difratograma(df, cfg: dict, meta: dict, fig=None, bordas=None, ticks=None, legenda=None):
    cfg = {**CONFIG_DRX_PADRAO, **(cfg or {})}
    bordas = bordas or {}
    ticks = ticks or {}
    legenda = legenda or {}
    tamanho = float(cfg.get("tamanho_fonte", 11.0))
    configurar_fonte_matplotlib(cfg.get("opcao_fonte", "Times New Roman"))
    fig, ax = _preparar_figura(fig, (8.5, 5.3))

    lam = float(cfg.get("drx_comprimento_onda") or COMPRIMENTO_ONDA_PADRAO)
    ocultas = set(cfg.get("drx_amostras_ocultas") or [])
    difs = [d for d in difratogramas_do_dataframe(df, lam) if d.nome not in ocultas and len(d)]
    x0, x1 = _faixa_x(difs, meta)
    normalizar = bool(cfg["drx_normalizar"])
    empilhar = bool(cfg["drx_empilhar"]) and len(difs) > 1
    esp = float(cfg["drx_espessura"])

    # ---------- curvas ----------
    deslocamento = 0.0
    topo = 0.0
    curvas = []  # (x, y deslocado) para posicionar os rótulos hkl acima da curva mais alta
    rotulo_ao_lado = cfg["drx_rotulo_amostras"].startswith("Ao lado")
    # Empilhadas: a primeira amostra fica embaixo (ordem de leitura de cima para baixo = última para primeira)
    for i, d in enumerate(difs):
        visivel = (d.dois_theta >= x0) & (d.dois_theta <= x1)
        x, y = d.dois_theta[visivel], d.intensidade[visivel]
        if len(x) == 0:
            continue
        if normalizar:
            ymin, ymax = float(np.nanmin(y)), float(np.nanmax(y))
            y = (y - ymin) / (ymax - ymin) * 100 if ymax > ymin else y * 0
        altura = float(np.nanmax(y)) if len(y) else 0.0
        yd = y + deslocamento
        cor = CORES_AMOSTRAS[i % len(CORES_AMOSTRAS)]
        ax.plot(x, yd, color=cor, lw=esp, label=None if rotulo_ao_lado else d.nome, zorder=3)
        if rotulo_ao_lado:
            ax.annotate(d.nome, (x[-1], yd[-1]), xytext=(-4, 6), textcoords="offset points", ha="right",
                        va="bottom", fontsize=tamanho - 1.5, color=cor)
        curvas.append((d.nome, x, yd, deslocamento, altura))
        topo = max(topo, float(np.nanmax(yd)))
        if empilhar:
            deslocamento += altura * (1 + float(cfg["drx_espacamento"]) / 100)

    if not difs:
        ax.text(0.5, 0.5, "Importe um difratograma (.RAW, .txt, .xrdml, .xy, .csv)",
                ha="center", va="center", transform=ax.transAxes, fontsize=tamanho)

    # ---------- fases: marcas abaixo das curvas ----------
    fases = []
    for j, dados in enumerate(cfg.get("drx_fases") or []):
        if not dados.get("visivel", True):
            continue
        try:
            fase = fase_do_dict(dados)
        except ValueError:
            continue
        fases.append((fase, dados.get("cor") or CORES_FASES[j % len(CORES_FASES)]))

    altura_ref = topo if topo > 0 else 100.0
    linha_fase = altura_ref * 0.055
    base_fases = -linha_fase * 0.6
    # Largura de um caractere do rótulo em graus de 2θ (para não sobrepor textos vizinhos)
    largura_eixo_pt = fig.get_figwidth() * 72 * 0.86
    graus_por_pt = (x1 - x0) / largura_eixo_pt
    fonte_hkl = tamanho - 2.5
    ocupados = []  # (x_inicio, x_fim, y) dos rótulos já desenhados
    for k, (fase, cor) in enumerate(fases):
        y_alto = base_fases - k * linha_fase
        y_baixo = y_alto - linha_fase * 0.7
        refl = fase.reflexoes(lam, x0, x1)
        if refl:
            ax.vlines([r.dois_theta for r in refl], y_baixo, y_alto, color=cor, lw=1.1, zorder=4)
        ax.plot([], [], color=cor, lw=0, marker="|", markersize=10, markeredgewidth=1.6, label=formula_quimica(fase.nome))
        if not (cfg["drx_mostrar_hkl"] and refl and curvas):
            continue
        curva = _curva_da_fase(curvas, refl, cfg.get("drx_hkl_amostra", "Automático"), x1 - x0)
        _, xc, ycd, _, _ = curva
        janela = max((x1 - x0) * 0.004, 0.15)
        for r in sorted(refl, key=lambda r: -r.intensidade):
            if r.intensidade < float(cfg["drx_hkl_minimo"]):
                continue
            perto = np.abs(xc - r.dois_theta) <= janela
            y_pico = float(np.nanmax(ycd[perto])) if perto.any() else float(np.nanmin(ycd))
            texto = r.rotulo_grafico
            rotacao = 0
            meia = len(r.rotulo) * 0.55 * fonte_hkl * graus_por_pt / 2
            altura_txt = altura_ref * 0.06
            if any(a - meia < r.dois_theta < b + meia and abs(y - y_pico) < altura_txt for a, b, y in ocupados):
                rotacao, meia = 90, 0.6 * fonte_hkl * graus_por_pt
                if any(a - meia < r.dois_theta < b + meia and abs(y - y_pico) < altura_txt * 2.5 for a, b, y in ocupados):
                    continue
            borda = (x1 - x0) * 0.025
            alinhamento = "center"
            if rotacao == 0 and r.dois_theta > x1 - borda:
                alinhamento = "right"
            elif rotacao == 0 and r.dois_theta < x0 + borda:
                alinhamento = "left"
            ax.annotate(texto, (r.dois_theta, y_pico), xytext=(0, 4), textcoords="offset points", ha=alinhamento,
                        va="bottom", fontsize=fonte_hkl, color=cor, rotation=rotacao, zorder=5)
            ocupados.append((r.dois_theta - meia, r.dois_theta + meia, y_pico))

    piso = (base_fases - len(fases) * linha_fase) if fases else -altura_ref * 0.03
    ax.set_xlim(x0, x1)
    ax.set_ylim(piso, altura_ref * (1.16 if fases and cfg["drx_mostrar_hkl"] else 1.08))

    # ---------- eixos ----------
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(_formatar_tick_ptbr))
    passo_x = float(ticks.get("intervalo_x") or 0)
    if passo_x > 0:
        ax.xaxis.set_major_locator(ticker.MultipleLocator(passo_x))
    if normalizar or empilhar:
        ax.set_yticks([])  # unidades arbitrárias: os valores do eixo não têm significado físico
    else:
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(_formatar_tick_ptbr))
    _aplicar_bordas(ax, bordas)
    _aplicar_ticks(
        ax, ticks, bordas, tamanho,
        direcao_padrao="in",
        lados_padrao={"topo": True, "direita": False, "baixo": True, "esquerda": not (normalizar or empilhar)},
        locator_menor_x=ticker.AutoMinorLocator(5),
        locator_menor_y=None if (normalizar or empilhar) else ticker.AutoMinorLocator(2),
    )
    if normalizar or empilhar:
        ax.yaxis.set_minor_locator(ticker.NullLocator())
        ax.tick_params(axis="y", which="both", left=False, right=False)
    _aplicar_titulo_e_rotulos(ax, meta.get("titulo_grafico", ""), meta.get("rotulo_x") or "2θ (graus)",
                              meta.get("rotulo_y") or "Intensidade (u.a.)", tamanho, bordas)
    n_itens = (0 if rotulo_ao_lado else len(difs)) + len(fases)
    _criar_legenda(ax, legenda, n_itens, tamanho)
    fig.tight_layout()
    return fig
