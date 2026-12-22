"""
Sugestão automática: o usuário solta um arquivo e o Vespera diz o que ele parece ser e o que dá
para fazer com ele.

Sem Qt (a janela, a linha de comando e os plugins usam o mesmo código):

    from vespera.core.sugestao import analisar_arquivos, montar_projeto

    analise = analisar_arquivos(["medidas.xlsx"])
    print(analise.descricao)                 # "Planilha com 3 colunas de números e 12 linhas"
    for acao in analise.acoes:
        print(acao.id, acao.titulo)          # a primeira é a recomendada
    proj = montar_projeto(analise, analise.acoes[0].id)
    proj.exportar("figura.pdf")

Formatos: difratogramas (os de vespera.core.drx), CIF, projetos do Vespera e tabelas
(.xlsx, .xls, .csv, .tsv, .txt, com vírgula ou ponto decimal).
"""

import io
import math
import os
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from vespera.core.projeto import EXTENSOES_PROJETO, Projeto

EXTENSOES_PLANILHA = (".xlsx", ".xls", ".csv", ".tsv", ".txt")
# Só podem ser difratogramas (formatos de equipamento)
_EXT_SO_DRX = (".raw", ".xrdml", ".ras", ".uxd")
# Texto em colunas: pode ser difratograma ou tabela comum; decide-se pelo conteúdo
_EXT_COLUNAS = (".xy", ".xye", ".dat", ".asc", ".csv", ".tsv", ".txt")
_NOME_DESVIO = re.compile(r"desv|\bdp\b|\bsd\b|std|erro|\berr\b|±|\bsem\b|incerteza", re.IGNORECASE)


@dataclass
class Acao:
    id: str
    titulo: str
    detalhe: str


@dataclass
class Analise:
    caminhos: list
    tipo: str                 # "drx", "cif", "planilha", "projeto" ou "desconhecido"
    descricao: str            # frase curta para o usuário: o que o arquivo parece ser
    acoes: list = field(default_factory=list)   # a primeira é a recomendada
    tabela: pd.DataFrame = None
    erro: str = ""

    @property
    def nome(self) -> str:
        base = os.path.splitext(os.path.basename(self.caminhos[0]))[0] if self.caminhos else "Dados"
        return base if len(self.caminhos) == 1 else f"{base} e mais {len(self.caminhos) - 1}"


# ---------------------------------------------------------------------------
# Leitura de tabelas
# ---------------------------------------------------------------------------
def _ler_texto(caminho: str) -> str:
    with open(caminho, "rb") as f:
        bruto = f.read()
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return bruto.decode(cod)
        except UnicodeDecodeError:
            continue
    return bruto.decode("latin-1", errors="replace")


def _parece_numero(texto: str) -> bool:
    return bool(re.fullmatch(r"\s*[-+]?(\d+([.,]\d*)?|[.,]\d+)([eE][-+]?\d+)?\s*", str(texto)))


def _para_numero(serie: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(serie):
        return pd.to_numeric(serie, errors="coerce")
    texto = serie.astype(str).str.strip()
    # "1.234,5" (milhar com ponto) e "27,3" (vírgula decimal) → ponto decimal
    milhar = texto.str.fullmatch(r"[-+]?\d{1,3}(\.\d{3})+,\d+")
    texto = texto.where(~milhar, texto.str.replace(".", "", regex=False))
    return pd.to_numeric(texto.str.replace(",", ".", regex=False), errors="coerce")


def ler_tabela(caminho: str) -> pd.DataFrame:
    """Lê uma planilha ou texto em colunas. Detecta separador, vírgula decimal e se há cabeçalho.
    As colunas de números voltam como float."""
    ext = os.path.splitext(caminho)[1].lower()
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(caminho)
        if len(df.columns) and all(_parece_numero(c) for c in df.columns):
            df = pd.read_excel(caminho, header=None)
            df.columns = [f"Coluna {i + 1}" for i in range(len(df.columns))]
    else:
        linhas = [ln for ln in _ler_texto(caminho).splitlines() if ln.strip() and ln.strip()[0] not in "#*!"]
        if not linhas:
            raise ValueError("o arquivo está vazio.")
        amostra = linhas[:50]
        contagem = {sep: sum(ln.count(sep) for ln in amostra) for sep in (";", "\t", ",")}
        sep = max(contagem, key=contagem.get)
        if contagem[sep] == 0:
            sep = r"\s+"
        elif sep == ",":
            # vírgula pode ser decimal: "27,3 28,1" separado por espaço
            campos = [len(ln.split(",")) for ln in amostra]
            if len(set(campos)) > 1 and all(" " in ln.strip() for ln in amostra):
                sep = r"\s+"
        cabecalho = not all(_parece_numero(p) for p in re.split(sep, linhas[0].strip()) if p != "")
        df = pd.read_csv(io.StringIO("\n".join(linhas)), sep=sep, engine="python",
                         header=0 if cabecalho else None, dtype=str, skipinitialspace=True)
        if not cabecalho:
            df.columns = [f"Coluna {i + 1}" for i in range(len(df.columns))]
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    for col in df.columns:
        convertida = _para_numero(df[col])
        preenchidos = df[col].notna() & (df[col].astype(str).str.strip() != "")
        if preenchidos.sum() and convertida[preenchidos].notna().mean() >= 0.8:
            df[col] = convertida
    if df.empty or not len(df.columns):
        raise ValueError("não encontrei uma tabela no arquivo.")
    return df


def _colunas_numericas(df: pd.DataFrame) -> list:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and df[c].notna().any()]


def _parece_difratograma(df: pd.DataFrame) -> bool:
    """Duas colunas de números, a primeira crescente entre 2° e 160°, passo regular e muitos pontos."""
    nums = _colunas_numericas(df)
    if len(nums) < 2 or len(df) < 200:
        return False
    x = df[nums[0]].dropna().to_numpy(float)
    passos = np.diff(x)
    if len(passos) < 100 or (passos <= 0).any() or x[0] < 1 or x[-1] > 170:
        return False
    return float(np.std(passos)) < 0.05 * float(np.mean(passos)) + 1e-9


# ---------------------------------------------------------------------------
# Análise
# ---------------------------------------------------------------------------
def _acoes_drx(n: int) -> list:
    plural = "s" if n > 1 else ""
    return [
        Acao("drx_grafico", "Fazer difratograma", f"Empilha a{plural} amostra{plural} e marca as fases dos CIF."),
        Acao("drx_maud", "Converter para o MAUD", "Grava só 2θ e intensidade, no formato que o MAUD abre."),
    ]


def _analisar_planilha(caminho: str, df: pd.DataFrame) -> Analise:
    nums = _colunas_numericas(df)
    desvios = [c for c in nums if _NOME_DESVIO.search(c)]
    medidas = [c for c in nums if c not in desvios]
    textos = [c for c in df.columns if c not in nums]
    n = len(df)
    descricao = f"Planilha com {len(nums)} coluna{'s' if len(nums) != 1 else ''} de números e {n} linha{'s' if n != 1 else ''}"
    if not nums:
        return Analise([caminho], "planilha", descricao, [], df, "a planilha não tem colunas de números.")

    candidatas = []  # (prioridade, Acao): menor = mais recomendada
    if desvios and medidas and n <= 20:
        candidatas.append((0, Acao("barras", "Barras com média e desvio",
                                   f"{', '.join(medidas[:2])} com barras de erro de {', '.join(desvios[:2])}.")))
    elif textos and medidas and n <= 12:
        candidatas.append((2 if n <= 6 else 4, Acao("barras", "Barras por grupo", f"Uma barra por linha de “{textos[0]}”.")))
    if len(medidas) == 2 and n >= 5 and not textos:
        candidatas.append((1, Acao("dispersao", "Dispersão com regressão",
                                   f"{medidas[1]} em função de {medidas[0]}, com reta e R².")))
    elif len(medidas) >= 2 and n >= 5:
        candidatas.append((4, Acao("dispersao", "Dispersão com regressão",
                                   f"{medidas[1]} em função de {medidas[0]}, com reta e R².")))
    series_linhas = medidas[1:] if (not textos and len(medidas) > 1) else medidas
    # Linhas pedem um eixo em ordem: texto (meses, pontos) ou números crescentes, com poucos rótulos
    eixo_ordenado = bool(textos) or (len(medidas) > 1 and df[medidas[0]].dropna().is_monotonic_increasing and n <= 20)
    if series_linhas and n >= 3 and eixo_ordenado:
        eixo = textos[0] if textos else medidas[0]
        candidatas.append((3, Acao("linhas", "Linhas ao longo de " + eixo,
                                   f"{len(series_linhas)} série{'s' if len(series_linhas) > 1 else ''}: "
                                   f"{', '.join(series_linhas[:3])}{'…' if len(series_linhas) > 3 else ''}.")))
    if len(medidas) >= 2 and n >= 8:
        distribuicao = n >= 15 and (textos or len(medidas) > 2)  # com 2 colunas soltas, X x Y vem antes
        candidatas.append((2 if distribuicao else 5, Acao("boxplot", "Boxplot (distribuição)",
                                                    f"Compara a distribuição de {', '.join(medidas[:3])}.")))
    if _parece_difratograma(df):
        x = df[nums[0]].dropna()
        descricao = f"Parece um difratograma em colunas: 2θ de {x.iloc[0]:g}° a {x.iloc[-1]:g}°, {n} pontos"
        candidatas = [(-1, a) for a in _acoes_drx(1)]
    candidatas.sort(key=lambda par: par[0])
    acoes, vistos = [], set()
    for _, acao in candidatas:
        if acao.id not in vistos:
            vistos.add(acao.id)
            acoes.append(acao)
    return Analise([caminho], "drx" if _parece_difratograma(df) else "planilha", descricao, acoes, df)


def analisar_arquivos(caminhos: list) -> Analise:
    """Diz o que os arquivos parecem ser e quais ações fazem sentido (a primeira é a recomendada)."""
    from vespera.core.drx import ler_difratograma

    caminhos = [os.path.abspath(c) for c in caminhos]
    if not caminhos:
        return Analise([], "desconhecido", "Nenhum arquivo", erro="nenhum arquivo recebido.")
    exts = [os.path.splitext(c)[1].lower() for c in caminhos]
    if exts[0] in EXTENSOES_PROJETO:
        return Analise(caminhos[:1], "projeto", "Projeto do Vespera Sci", [Acao("abrir", "Abrir projeto", "")])

    cifs = [c for c, e in zip(caminhos, exts) if e == ".cif"]
    outros = [c for c, e in zip(caminhos, exts) if e != ".cif"]
    if cifs and not outros:
        n = len(cifs)
        return Analise(cifs, "cif", f"{'Fase cristalina' if n == 1 else f'{n} fases cristalinas'} (CIF)",
                       [Acao("drx_grafico", "Marcar no difratograma",
                             "Abre o modo DRX com a fase; depois importe as amostras.")])

    # Difratogramas: formatos de equipamento, ou vários arquivos em colunas que o leitor de DRX aceita
    principal = outros[0]
    ext = os.path.splitext(principal)[1].lower()
    so_drx = all(os.path.splitext(c)[1].lower() in _EXT_SO_DRX for c in outros)
    if so_drx or len(outros) > 1 or ext in (".xy", ".xye"):
        lidos, erros = [], []
        for c in outros:
            try:
                lidos.append(ler_difratograma(c))
            except Exception as e:  # noqa: BLE001 - qualquer falha de leitura vira mensagem ao usuário
                erros.append(f"{os.path.basename(c)}: {e}")
        if lidos and (so_drx or len(lidos) == len(outros)):
            d = lidos[0]
            r = d.resumo()
            faixa = f"{r.get('formato', 'texto')}, 2θ de {r['2theta_inicial']:g}° a {r['2theta_final']:g}°"
            desc = (f"Difratograma ({faixa}, {r['pontos']} pontos)" if len(lidos) == 1
                    else f"{len(lidos)} difratogramas ({faixa} no primeiro)")
            if cifs:
                desc += f" e {len(cifs)} CIF"
            return Analise(outros + cifs, "drx", desc, _acoes_drx(len(lidos)), erro="\n".join(erros))
        if so_drx:
            return Analise(outros, "desconhecido", "Arquivo de difratômetro não reconhecido", erro="\n".join(erros))

    if ext in EXTENSOES_PLANILHA or ext in _EXT_COLUNAS:
        try:
            df = ler_tabela(principal)
        except Exception as e:  # noqa: BLE001
            return Analise([principal], "desconhecido", "Não consegui ler o arquivo", erro=str(e))
        analise = _analisar_planilha(principal, df)
        if analise.tipo == "drx":
            analise.caminhos = outros + cifs
        return analise
    return Analise([principal], "desconhecido", "Formato ainda não suportado",
                   erro=f"o Vespera ainda não abre arquivos {ext or 'sem extensão'}.")


# ---------------------------------------------------------------------------
# Montagem do projeto a partir da ação escolhida
# ---------------------------------------------------------------------------
def _limites(valores, zero: bool = False) -> tuple:
    v = pd.to_numeric(pd.Series(np.ravel(valores)), errors="coerce").dropna()
    if v.empty:
        return 0.0, 10.0
    lo, hi = float(v.min()), float(v.max())
    if zero and lo >= 0:
        lo = 0.0
    folga = (hi - lo) * 0.08 or abs(hi) * 0.1 or 1.0
    passo = 10 ** math.floor(math.log10(folga)) if folga > 0 else 1.0
    lo2 = lo if (zero and lo == 0) else math.floor((lo - folga) / passo) * passo
    hi2 = math.ceil((hi + folga) / passo) * passo
    return round(lo2, 6), round(hi2, 6)


def montar_projeto(analise: Analise, acao: str) -> Projeto:
    """Projeto pronto para abrir na janela ou exportar, a partir da tabela analisada."""
    df = analise.tabela
    if df is None:
        raise ValueError("esta ação não monta um gráfico a partir de tabela.")
    nums = _colunas_numericas(df)
    desvios = [c for c in nums if _NOME_DESVIO.search(c)]
    medidas = [c for c in nums if c not in desvios]
    textos = [c for c in df.columns if c not in nums]
    nome = analise.nome
    cfg = {}

    if acao == "linhas":
        eixo = textos[0] if textos else medidas[0]
        series = [c for c in medidas if c != eixo]
        dados = df[[eixo] + series].copy()
        dados[eixo] = dados[eixo].map(lambda v: f"{v:g}" if isinstance(v, float) else str(v))
        lo, hi = _limites(dados[series].to_numpy())
        cfg.update(rotulo_x=eixo, rotulo_y=series[0] if len(series) == 1 else "Valor")
        return Projeto("linhas", dados, nome, nome, "", lo, hi, cfg)

    if acao == "dispersao":
        x, y = medidas[0], medidas[1]
        rotulos = df[textos[0]].astype(str) if textos else [f"P{i + 1}" for i in range(len(df))]
        dados = pd.DataFrame({"Ponto": list(rotulos), "X": df[x].to_numpy(), "Y": df[y].to_numpy()})
        lo, hi = _limites(dados["Y"])
        lox, hix = _limites(dados["X"])
        cfg.update(rotulo_x=x, rotulo_y=y, min_x=lox, max_x=hix)
        return Projeto("dispersao", dados, nome, nome, f"{y} x {x}", lo, hi, cfg)

    if acao == "boxplot":
        grupos = medidas
        rotulos = df[textos[0]].astype(str) if textos else [f"P{i + 1}" for i in range(len(df))]
        dados = pd.DataFrame({"Ponto": list(rotulos)})
        for g in grupos:
            dados[g] = df[g].to_numpy()
        lo, hi = _limites(df[grupos].to_numpy())
        cfg.update(rotulo_x="", rotulo_y=grupos[0] if len(grupos) == 1 else "Valor")
        return Projeto("boxplot", dados, nome, nome, "", lo, hi, cfg)

    if acao == "barras":
        rotulo = textos[0] if textos else None
        m1 = medidas[0]
        m2 = medidas[1] if len(medidas) > 1 else None

        def _desvio_de(medida):
            if medida is None:
                return None
            pelo_nome = [d for d in desvios if medida.lower() in d.lower()]
            if pelo_nome:
                return pelo_nome[0]
            seguinte = list(df.columns).index(medida) + 1
            if seguinte < len(df.columns) and df.columns[seguinte] in desvios:
                return df.columns[seguinte]
            return None

        d1, d2 = _desvio_de(m1), _desvio_de(m2)
        dados = pd.DataFrame({
            "Mes": df[rotulo].astype(str) if rotulo else [f"Grupo {i + 1}" for i in range(len(df))],
            "Bosque": df[m1].to_numpy(),
            "Desvio_Bosque": df[d1].to_numpy() if d1 else np.nan,
            "Estacionamento": df[m2].to_numpy() if m2 else np.nan,
            "Desvio_Estacionamento": df[d2].to_numpy() if d2 else np.nan,
        })
        topo = dados["Bosque"].fillna(0) + dados["Desvio_Bosque"].fillna(0)
        if m2:
            topo = np.maximum(topo, dados["Estacionamento"].fillna(0) + dados["Desvio_Estacionamento"].fillna(0))
        lo, hi = _limites(np.concatenate([np.ravel(topo), dados["Bosque"].to_numpy()]), zero=True)
        cfg.update(
            rotulo_x=rotulo or "", rotulo_y=m1 if not m2 else "Valor",
            rotulo_s1=m1, rotulo_s2=d1 or "Desvio", rotulo_s3=m2 or "", rotulo_s4=d2 or "Desvio",
            show_desvio_bosque=bool(d1), show_estacionamento=bool(m2), show_desvio_estacionamento=bool(d2),
        )
        return Projeto("barras", dados, nome, nome, "", lo, hi, cfg)

    raise ValueError(f"ação desconhecida: {acao!r}")
