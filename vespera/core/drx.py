"""
Difração de raios X (DRX): leitura de difratogramas, fases cristalinas a partir de CIF e
preparação de arquivos para o MAUD. Sem interface gráfica (não importa o Qt).

    from vespera.core.drx import ler_difratograma, Fase, converter_para_maud

    dif = ler_difratograma("amostra.RAW")        # Shimadzu .RAW/.txt, PANalytical .xrdml, .xy/.csv...
    fase = Fase.abrir("CeO2.cif")
    for r in fase.reflexoes(dif.comprimento_onda, 10, 80):
        print(r.dois_theta, r.hkl, r.intensidade)
    converter_para_maud(["amostra.RAW"], "pasta_maud")  # só 2θ e intensidade, decimal com ponto

As intensidades das reflexões são aproximadas (fator de espalhamento atômico ≈ número atômico,
com fator de Lorentz-polarização): servem para identificar e marcar as fases no gráfico, não
substituem o refinamento de Rietveld.
"""

from __future__ import annotations

import itertools
import math
import os
import re
import struct
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
import pandas as pd

# Comprimentos de onda Kα1 (Å) por alvo do tubo de raios X
COMPRIMENTOS_ONDA = {
    "Cu": 1.54060,
    "Co": 1.78897,
    "Mo": 0.70930,
    "Cr": 2.28970,
    "Fe": 1.93604,
    "Ag": 0.55941,
}
COMPRIMENTO_ONDA_PADRAO = COMPRIMENTOS_ONDA["Cu"]

EXTENSOES_DIFRATOGRAMA = (".raw", ".txt", ".xrdml", ".xy", ".xye", ".dat", ".csv", ".asc", ".ras", ".uxd")
COLUNA_2THETA = "2θ (°)"

_ELEMENTOS = (
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr "
    "Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb "
    "Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf"
).split()
NUMERO_ATOMICO = {el: i + 1 for i, el in enumerate(_ELEMENTOS)}


# ============================================================================
# Difratogramas
# ============================================================================
@dataclass
class Difratograma:
    """Um padrão de difração: 2θ (graus) e intensidade (contagens), com os dados da medida."""

    nome: str
    dois_theta: np.ndarray
    intensidade: np.ndarray
    comprimento_onda: float = COMPRIMENTO_ONDA_PADRAO
    meta: dict = field(default_factory=dict)  # alvo, kV, mA, passo, formato, arquivo...

    def __len__(self):
        return len(self.dois_theta)

    @property
    def passo(self) -> float:
        return float(np.median(np.diff(self.dois_theta))) if len(self) > 1 else 0.0

    def resumo(self) -> dict:
        return {
            "nome": self.nome,
            "pontos": len(self),
            "2theta_inicial": round(float(self.dois_theta[0]), 4) if len(self) else None,
            "2theta_final": round(float(self.dois_theta[-1]), 4) if len(self) else None,
            "passo": round(self.passo, 5),
            "comprimento_onda": self.comprimento_onda,
            "intensidade_maxima": float(np.nanmax(self.intensidade)) if len(self) else None,
            **{k: v for k, v in self.meta.items() if k in ("formato", "alvo", "kV", "mA")},
        }


def _nome_base(caminho: str) -> str:
    return os.path.splitext(os.path.basename(caminho))[0]


def _validar(dois_theta, intensidade, origem: str):
    if len(dois_theta) < 3:
        raise ValueError(f"{origem}: não encontrei dados de 2θ e intensidade.")
    if not np.all(np.isfinite(dois_theta)):
        raise ValueError(f"{origem}: valores de 2θ inválidos.")


def ler_shimadzu_raw(caminho: str) -> Difratograma:
    """Arquivo binário .RAW dos difratômetros Shimadzu (XRD-6000/6100/7000, cabeçalho "Ver 4.5")."""
    with open(caminho, "rb") as f:
        b = f.read()
    if not b.startswith(b"Shimadzu XRD"):
        raise ValueError(f"{caminho}: não é um arquivo .RAW da Shimadzu.")

    def u32(offset):
        return struct.unpack_from("<I", b, offset)[0]

    passo, inicio, fim = u32(600) / 1e4, u32(608) / 1e4, u32(612) / 1e4
    n = u32(624)
    coerente = (
        0 < passo < 5 and 0 <= inicio < fim <= 180 and 3 <= n and 4 * n <= len(b) - 640
        and abs(inicio + (n - 1) * passo - fim) <= passo * 1.01
    )
    if not coerente:
        versao = b[16:32].split(b"\0")[0].decode("latin-1", "replace")
        raise ValueError(
            f"{caminho}: versão do .RAW da Shimadzu não reconhecida ({versao or 'desconhecida'}). "
            "Exporte o arquivo em texto (ASCII) no software do equipamento e importe o .txt."
        )
    contagens = np.array(struct.unpack_from(f"<{n}I", b, len(b) - 4 * n), dtype=float)
    alvo = b[220:224].split(b"\0")[0].decode("latin-1", "replace").strip()
    lam = u32(224) / 1e5
    if not 0.3 < lam < 3.0:
        lam = COMPRIMENTOS_ONDA.get(alvo, COMPRIMENTO_ONDA_PADRAO)
    return Difratograma(
        nome=_nome_base(caminho),
        dois_theta=np.linspace(inicio, fim, n),
        intensidade=contagens,
        comprimento_onda=lam,
        meta={"formato": "Shimadzu RAW", "alvo": alvo or "Cu", "kV": u32(244) / 10, "mA": u32(248) / 10,
              "passo": passo, "arquivo": caminho},
    )


def _ler_texto(caminho: str) -> str:
    with open(caminho, "rb") as f:
        bruto = f.read()
    for codificacao in ("utf-8-sig", "latin-1"):
        try:
            return bruto.decode(codificacao)
        except UnicodeDecodeError:
            continue
    return bruto.decode("latin-1", "replace")


def _ler_shimadzu_ascii(texto: str, caminho: str) -> Difratograma:
    """Exportação "Profile Data Ascii Dump (XRD)" do software Shimadzu: cabeçalho + 2θ e intensidade."""
    meta = {"formato": "Shimadzu ASCII", "arquivo": caminho}
    xs, ys, em_dados = [], [], False
    for linha in texto.splitlines():
        m = re.match(r"\s*(target|voltage|current|sampling pitch)\s*=\s*([^\s(]+)", linha, re.I)
        if m:
            chave = {"target": "alvo", "voltage": "kV", "current": "mA", "sampling pitch": "passo"}[m.group(1).lower()]
            valor = m.group(2)
            meta[chave] = valor if chave == "alvo" else float(valor.replace(",", "."))
            continue
        if "<2Theta>" in linha:
            em_dados = True
            continue
        if em_dados:
            partes = linha.replace(",", ".").split()
            if len(partes) >= 2:
                try:
                    xs.append(float(partes[0]))
                    ys.append(float(partes[1]))
                except ValueError:
                    pass
    _validar(xs, ys, caminho)
    alvo = str(meta.get("alvo", "Cu"))
    return Difratograma(_nome_base(caminho), np.array(xs), np.array(ys),
                        COMPRIMENTOS_ONDA.get(alvo, COMPRIMENTO_ONDA_PADRAO), meta)


def _numero(token: str):
    try:
        return float(token)
    except ValueError:
        return None


def _ler_colunas(texto: str, caminho: str) -> Difratograma:
    """Texto genérico com 2θ na 1ª coluna e intensidade na 2ª (.xy, .dat, .csv, .txt, Rigaku .ras...).
    Ignora cabeçalhos; aceita vírgula decimal, ponto-e-vírgula, tabulação ou espaço como separador."""
    xs, ys = [], []
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha[0] in "#*!;/'\"":
            continue
        if ";" in linha or "\t" in linha:
            partes = re.split(r"[;\t]+", linha)
            partes = [p.strip().replace(",", ".") for p in partes]
        elif re.fullmatch(r"[-+\d.eE]+,[-+\d.eE]+(,[-+\d.eE]+)*", linha.replace(" ", "")):
            partes = linha.replace(" ", "").split(",")  # CSV com ponto decimal
        else:
            partes = [p.replace(",", ".") for p in linha.split()]
        numeros = [_numero(p) for p in partes]
        if len(numeros) >= 2 and numeros[0] is not None and numeros[1] is not None:
            xs.append(numeros[0])
            ys.append(numeros[1])
    _validar(xs, ys, caminho)
    x = np.array(xs)
    if not (0 <= x.min() and x.max() <= 180):
        raise ValueError(f"{caminho}: a primeira coluna não parece ser 2θ em graus ({x.min():g} a {x.max():g}).")
    return Difratograma(_nome_base(caminho), x, np.array(ys), COMPRIMENTO_ONDA_PADRAO,
                        {"formato": "Texto (colunas)", "arquivo": caminho})


def _ler_xrdml(texto: str, caminho: str) -> Difratograma:
    """Arquivo .xrdml (PANalytical/Malvern X'Pert, XML)."""
    raiz = ET.fromstring(texto.encode("utf-8") if isinstance(texto, str) else texto)

    def local(el):
        return el.tag.rsplit("}", 1)[-1]

    lam = None
    for el in raiz.iter():
        if local(el) == "kAlpha1" and el.text:
            lam = float(el.text)
            break
    pontos = next((el for el in raiz.iter() if local(el) == "dataPoints"), None)
    if pontos is None:
        raise ValueError(f"{caminho}: .xrdml sem dataPoints.")
    inicio = fim = None
    lista = None
    for pos in pontos:
        if local(pos) == "positions" and pos.get("axis") == "2Theta":
            for filho in pos:
                if local(filho) == "startPosition":
                    inicio = float(filho.text)
                elif local(filho) == "endPosition":
                    fim = float(filho.text)
                elif local(filho) == "listPositions":
                    lista = np.array(filho.text.split(), dtype=float)
    y = None
    for el in pontos:
        if local(el) in ("counts", "intensities") and el.text:
            y = np.array(el.text.split(), dtype=float)
            break
    if y is None:
        raise ValueError(f"{caminho}: .xrdml sem contagens.")
    x = lista if lista is not None and len(lista) == len(y) else np.linspace(inicio, fim, len(y))
    _validar(x, y, caminho)
    return Difratograma(_nome_base(caminho), x, y, lam or COMPRIMENTO_ONDA_PADRAO,
                        {"formato": "PANalytical XRDML", "arquivo": caminho})


def ler_difratograma(caminho: str) -> Difratograma:
    """Lê um difratograma reconhecendo o formato pelo conteúdo (não só pela extensão)."""
    with open(caminho, "rb") as f:
        inicio = f.read(64)
    if inicio.startswith(b"Shimadzu XRD"):
        return ler_shimadzu_raw(caminho)
    if caminho.lower().endswith(".raw") and b"\0" in inicio:
        raise ValueError(
            f"{caminho}: .RAW binário de um fabricante ainda não suportado (por enquanto só Shimadzu). "
            "Exporte em texto (.txt, .xy ou .csv) no software do equipamento."
        )
    texto = _ler_texto(caminho)
    if "<xrdMeasurements" in texto[:2000] or caminho.lower().endswith(".xrdml"):
        return _ler_xrdml(texto, caminho)
    if "<2Theta>" in texto:
        return _ler_shimadzu_ascii(texto, caminho)
    return _ler_colunas(texto, caminho)


def exportar_para_maud(dif: Difratograma, caminho: str) -> str:
    """Grava só 2θ e intensidade, separados por espaço e com ponto decimal, sem cabeçalho:
    é o formato que o MAUD lê direto (o passo que antes era feito à mão no bloco de notas)."""
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    with open(caminho, "w", encoding="ascii", newline="\n") as f:
        for x, y in zip(dif.dois_theta, dif.intensidade):
            if np.isfinite(x) and np.isfinite(y):
                f.write(f"{x:.4f} {y:.6g}\n")
    return caminho


def converter_para_maud(caminhos: list, pasta: str = None, sufixo: str = "_maud") -> list:
    """Converte vários arquivos de difratômetro para o formato do MAUD.
    Devolve [(origem, destino ou None, erro ou None)]; um arquivo com problema não interrompe os demais."""
    resultados = []
    for caminho in caminhos:
        try:
            dif = ler_difratograma(caminho)
            destino_pasta = pasta or os.path.dirname(os.path.abspath(caminho))
            destino = os.path.join(destino_pasta, f"{dif.nome}{sufixo}.txt")
            if os.path.abspath(destino) == os.path.abspath(caminho):
                destino = os.path.join(destino_pasta, f"{dif.nome}{sufixo}_2.txt")
            resultados.append((caminho, exportar_para_maud(dif, destino), None))
        except (OSError, ValueError, ET.ParseError, struct.error) as e:
            resultados.append((caminho, None, str(e)))
    return resultados


def dataframe_de_difratogramas(difratogramas: list) -> pd.DataFrame:
    """Tabela do projeto: coluna 2θ + uma coluna de intensidade por amostra.
    Mesma grade (caso comum: mesmo equipamento) fica como está; grades diferentes são reamostradas
    numa grade comum (interpolação linear, vazio fora da faixa medida de cada amostra)."""
    if not difratogramas:
        return pd.DataFrame({COLUNA_2THETA: []})
    nomes, usados = [], set()
    for d in difratogramas:
        nome, i = d.nome or "Amostra", 2
        while nome in usados or nome == COLUNA_2THETA:
            nome, i = f"{d.nome} ({i})", i + 1
        usados.add(nome)
        nomes.append(nome)
    base = difratogramas[0].dois_theta
    mesma_grade = all(len(d) == len(base) and np.allclose(d.dois_theta, base, atol=1e-6) for d in difratogramas)
    if mesma_grade:
        x = np.asarray(base, dtype=float)
        colunas = {n: np.asarray(d.intensidade, dtype=float) for n, d in zip(nomes, difratogramas)}
    else:
        passo = min(d.passo for d in difratogramas if len(d) > 1) or 0.02
        x0 = min(float(d.dois_theta.min()) for d in difratogramas)
        x1 = max(float(d.dois_theta.max()) for d in difratogramas)
        x = np.round(np.arange(x0, x1 + passo / 2, passo), 5)
        colunas = {}
        for n, d in zip(nomes, difratogramas):
            ordem = np.argsort(d.dois_theta)
            xs, ys = d.dois_theta[ordem], d.intensidade[ordem]
            colunas[n] = np.where((x >= xs[0]) & (x <= xs[-1]), np.interp(x, xs, ys), np.nan)
    return pd.DataFrame({COLUNA_2THETA: x, **colunas})


def difratogramas_do_dataframe(df: pd.DataFrame, comprimento_onda: float = COMPRIMENTO_ONDA_PADRAO) -> list:
    if df is None or len(df.columns) < 2:
        return []
    x = pd.to_numeric(df.iloc[:, 0], errors="coerce").to_numpy(dtype=float)
    lista = []
    for col in df.columns[1:]:
        y = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
        ok = np.isfinite(x) & np.isfinite(y)
        lista.append(Difratograma(str(col), x[ok], y[ok], comprimento_onda))
    return lista


# ============================================================================
# CIF e fases cristalinas
# ============================================================================
def _tokens_cif(texto: str):
    """Tokens de um CIF 1.1: nomes (_tag), palavras-chave, valores entre aspas e campos de texto ';'."""
    linhas = texto.splitlines()
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        if linha.startswith(";"):
            bloco = [linha[1:]]
            i += 1
            while i < len(linhas) and not linhas[i].startswith(";"):
                bloco.append(linhas[i])
                i += 1
            i += 1
            yield "\n".join(bloco).strip()
            continue
        j, n = 0, len(linha)
        while j < n:
            c = linha[j]
            if c.isspace():
                j += 1
            elif c == "#":
                break
            elif c in "'\"":
                k = j + 1
                while k < n and not (linha[k] == c and (k + 1 == n or linha[k + 1].isspace())):
                    k += 1
                yield linha[j + 1:k]
                j = k + 1
            else:
                k = j
                while k < n and not linha[k].isspace():
                    k += 1
                yield linha[j:k]
                j = k
        i += 1


def ler_cif_dados(texto: str) -> dict:
    """Primeiro bloco de dados de um CIF: {tag: valor} e listas para os loops ({tag: [valores]})."""
    dados, tokens = {}, list(_tokens_cif(texto))
    i, inicio = 0, False
    while i < len(tokens):
        t = tokens[i]
        tl = t.lower()
        if tl.startswith("data_"):
            if inicio:
                break  # só o primeiro bloco
            inicio = True
            dados["_bloco"] = t[5:]
            i += 1
        elif tl == "loop_":
            tags = []
            i += 1
            while i < len(tokens) and tokens[i].startswith("_"):
                tags.append(tokens[i].lower())
                i += 1
            valores = []
            while i < len(tokens) and not tokens[i].startswith("_") and tokens[i].lower() != "loop_" \
                    and not tokens[i].lower().startswith("data_"):
                valores.append(tokens[i])
                i += 1
            if tags:
                for k, tag in enumerate(tags):
                    dados[tag] = valores[k::len(tags)]
        elif t.startswith("_"):
            dados[tl] = tokens[i + 1] if i + 1 < len(tokens) else ""
            i += 2
        else:
            i += 1
    return dados


def _valor_cif(v, padrao=None):
    """'5.4112(10)' -> 5.4112; '?' ou '.' -> padrão."""
    if v is None:
        return padrao
    m = re.match(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", str(v).strip())
    return float(m.group(0)) if m else padrao


def _parse_operacao(texto: str):
    """'-y+1/2, x, z+1/2' -> (matriz 3x3, translação). Sem eval: só x, y, z, números e frações."""
    partes = [p.strip().lower().replace(" ", "") for p in texto.split(",")]
    if len(partes) != 3:
        raise ValueError(f"Operação de simetria inválida: {texto!r}")
    rot = np.zeros((3, 3))
    trans = np.zeros(3)
    for linha, expr in enumerate(partes):
        for sinal, termo in re.findall(r"([+-]?)([^+-]+)", expr):
            s = -1.0 if sinal == "-" else 1.0
            m = re.fullmatch(r"(\d+(?:\.\d+)?(?:/\d+)?)?\*?([xyz])", termo)
            if m:
                coef = float(Fraction(m.group(1))) if m.group(1) else 1.0
                rot[linha, "xyz".index(m.group(2))] += s * coef
            else:
                trans[linha] += s * float(Fraction(termo))
    return rot, trans


@dataclass
class Reflexao:
    dois_theta: float
    d: float
    hkl: tuple
    intensidade: float  # relativa, 0 a 100
    multiplicidade: int = 1

    @property
    def rotulo(self) -> str:
        """(111), (1-10); com índices de dois dígitos, separados por espaço: (10 2 0)."""
        sep = "" if all(abs(v) < 10 for v in self.hkl) else " "
        return "(" + sep.join(str(v) for v in self.hkl) + ")"

    @property
    def rotulo_grafico(self) -> str:
        """Notação cristalográfica com barra sobre os índices negativos (mathtext do Matplotlib)."""
        if all(v >= 0 for v in self.hkl):
            return self.rotulo  # texto comum: mesma fonte do resto da figura
        sep = "" if all(abs(v) < 10 for v in self.hkl) else r"\ "
        return "$(" + sep.join(str(v) if v >= 0 else r"\bar{%d}" % -v for v in self.hkl) + ")$"


@dataclass
class Fase:
    """Fase cristalina: cela unitária, operações de simetria e átomos (lidos de um CIF)."""

    nome: str
    celula: tuple  # a, b, c (Å), alfa, beta, gama (graus)
    operacoes: list  # [(rot 3x3, trans 3)]
    atomos: list  # [(elemento, x, y, z, ocupação, B_iso)]
    grupo_espacial: str = ""
    cif: str = ""
    avisos: list = field(default_factory=list)

    @classmethod
    def de_cif(cls, texto: str, nome: str = None) -> "Fase":
        d = ler_cif_dados(texto)
        try:
            celula = tuple(_valor_cif(d[k]) for k in (
                "_cell_length_a", "_cell_length_b", "_cell_length_c",
                "_cell_angle_alpha", "_cell_angle_beta", "_cell_angle_gamma"))
        except KeyError as e:
            raise ValueError(f"CIF sem o parâmetro de cela {e.args[0]}.") from e
        if any(v is None or v <= 0 for v in celula):
            raise ValueError("CIF com parâmetros de cela inválidos.")
        avisos = []
        textos_op = (d.get("_space_group_symop_operation_xyz") or d.get("_symmetry_equiv_pos_as_xyz") or [])
        if isinstance(textos_op, str):
            textos_op = [textos_op]
        operacoes = []
        for t in textos_op:
            try:
                operacoes.append(_parse_operacao(t))
            except (ValueError, ZeroDivisionError):
                avisos.append(f"operação de simetria ignorada: {t}")
        if not operacoes:
            operacoes = [(np.eye(3), np.zeros(3))]
            avisos.append("CIF sem operações de simetria: as extinções sistemáticas não foram aplicadas.")

        atomos = []
        xs = d.get("_atom_site_fract_x") or []
        if isinstance(xs, str):
            xs = [xs]
        n = len(xs)

        def coluna(tag, padrao=None):
            v = d.get(tag)
            if v is None:
                return [padrao] * n
            return [v] if isinstance(v, str) else v

        tipos = coluna("_atom_site_type_symbol")
        rotulos = coluna("_atom_site_label", "")
        ys, zs = coluna("_atom_site_fract_y"), coluna("_atom_site_fract_z")
        occ = coluna("_atom_site_occupancy", "1")
        biso = coluna("_atom_site_b_iso_or_equiv")
        uiso = coluna("_atom_site_u_iso_or_equiv")
        for k in range(n):
            simbolo = tipos[k] or rotulos[k] or ""
            m = re.match(r"([A-Z][a-z]?)", simbolo)
            el = m.group(1) if m else ""
            if el not in NUMERO_ATOMICO and len(el) == 2 and el[0] in NUMERO_ATOMICO:
                el = el[0]
            if el not in NUMERO_ATOMICO:
                avisos.append(f"átomo ignorado (elemento desconhecido): {simbolo}")
                continue
            b = _valor_cif(biso[k])
            if b is None and _valor_cif(uiso[k]) is not None:
                b = 8 * math.pi ** 2 * _valor_cif(uiso[k])
            atomos.append((el, _valor_cif(xs[k], 0.0), _valor_cif(ys[k], 0.0), _valor_cif(zs[k], 0.0),
                           _valor_cif(occ[k], 1.0), b or 0.0))
        if not atomos:
            avisos.append("CIF sem posições atômicas: só as posições dos picos são confiáveis.")

        formula = d.get("_chemical_formula_structural") or d.get("_chemical_formula_sum") or ""
        nome_mineral = d.get("_chemical_name_mineral") or ""
        if not nome:
            nome = re.sub(r"\s+", "", formula) or nome_mineral or d.get("_bloco", "") or "Fase"
        grupo = (d.get("_space_group_name_h-m_alt") or d.get("_symmetry_space_group_name_h-m") or "").strip()
        return cls(nome, celula, operacoes, atomos, grupo, texto, avisos)

    @classmethod
    def abrir(cls, caminho: str, nome: str = None) -> "Fase":
        return cls.de_cif(_ler_texto(caminho), nome)

    # ---------- geometria ----------
    def _metrica_reciproca(self):
        a, b, c, al, be, ga = self.celula
        al, be, ga = map(math.radians, (al, be, ga))
        g = np.array([
            [a * a, a * b * math.cos(ga), a * c * math.cos(be)],
            [a * b * math.cos(ga), b * b, b * c * math.cos(al)],
            [a * c * math.cos(be), b * c * math.cos(al), c * c],
        ])
        return np.linalg.inv(g)

    def _posicoes(self):
        """Todas as posições equivalentes na cela (aplica as operações de simetria aos átomos)."""
        posicoes = []
        for el, x, y, z, occ, b in self.atomos:
            vistos = set()
            p0 = np.array([x, y, z])
            for rot, trans in self.operacoes:
                p = (rot @ p0 + trans) % 1.0
                chave = tuple(np.round(p, 4) % 1.0)
                if chave not in vistos:
                    vistos.add(chave)
                    posicoes.append((NUMERO_ATOMICO[el] * occ, b, p))
        return posicoes

    def reflexoes(self, comprimento_onda: float = COMPRIMENTO_ONDA_PADRAO, dois_theta_min: float = 5.0,
                  dois_theta_max: float = 90.0, intensidade_minima: float = 0.05) -> list:
        """Reflexões permitidas na faixa de 2θ, com intensidade relativa aproximada (0 a 100)."""
        gi = self._metrica_reciproca()
        s_max = math.sin(math.radians(min(dois_theta_max, 179.0) / 2)) / comprimento_onda  # 1/(2d)
        d_min = 1 / (2 * s_max)
        a_rec = np.sqrt(np.diag(gi))
        hmax = [int(math.ceil(1 / (d_min * v))) + 1 for v in a_rec]
        hkl = np.array(list(itertools.product(*(range(-m, m + 1) for m in hmax))), dtype=float)
        hkl = hkl[np.any(hkl != 0, axis=1)]
        inv_d2 = np.einsum("ij,jk,ik->i", hkl, gi, hkl)
        d = 1 / np.sqrt(inv_d2)
        seno = comprimento_onda / (2 * d)
        ok = seno < 1
        hkl, d, seno = hkl[ok], d[ok], seno[ok]
        tt = 2 * np.degrees(np.arcsin(seno))
        ok = (tt >= dois_theta_min) & (tt <= dois_theta_max)
        hkl, d, tt = hkl[ok], d[ok], tt[ok]
        if len(hkl) == 0:
            return []

        posicoes = self._posicoes()
        s2 = (1 / (2 * d)) ** 2
        if posicoes:
            f = np.array([p[0] for p in posicoes])
            bs = np.array([p[1] for p in posicoes])
            xyz = np.array([p[2] for p in posicoes])
            fator = np.zeros(len(hkl), dtype=complex)
            for ini in range(0, len(hkl), 4000):
                bloco = slice(ini, ini + 4000)
                fase = np.exp(2j * np.pi * (hkl[bloco] @ xyz.T))
                dw = np.exp(-np.outer(s2[bloco], bs))
                fator[bloco] = (fase * dw * f).sum(axis=1)
            f2 = np.abs(fator) ** 2
            limiar = 1e-6 * (f.sum() ** 2)
        else:
            f2 = np.ones(len(hkl))
            limiar = 0
        theta = np.radians(tt / 2)
        lp = (1 + np.cos(2 * theta) ** 2) / (np.sin(theta) ** 2 * np.cos(theta))

        grupos = {}
        for i in np.nonzero(f2 > limiar)[0]:
            chave = round(float(d[i]), 4)
            g = grupos.setdefault(chave, {"tt": float(tt[i]), "d": float(d[i]), "I": 0.0, "hkls": []})
            g["I"] += f2[i] * lp[i]
            g["hkls"].append(tuple(int(v) for v in hkl[i]))
        if not grupos:
            return []
        imax = max(g["I"] for g in grupos.values())
        lista = []
        for g in grupos.values():
            rel = 100 * g["I"] / imax
            if rel < intensidade_minima:
                continue
            rep = max(g["hkls"], key=lambda t: (sum(v >= 0 for v in t), t))
            lista.append(Reflexao(g["tt"], g["d"], rep, rel, len(g["hkls"])))
        return sorted(lista, key=lambda r: r.dois_theta)

    def resumo(self) -> dict:
        a, b, c, al, be, ga = self.celula
        return {"nome": self.nome, "grupo_espacial": self.grupo_espacial,
                "celula": {"a": a, "b": b, "c": c, "alfa": al, "beta": be, "gama": ga},
                "operacoes": len(self.operacoes), "atomos": len(self.atomos), "avisos": list(self.avisos)}

    def para_dict(self, cor: str = None, visivel: bool = True) -> dict:
        """Forma gravada no projeto .vespera (o CIF vai junto: o projeto não depende do arquivo original)."""
        return {"nome": self.nome, "cif": self.cif or self.para_cif(), "cor": cor, "visivel": visivel}

    def para_cif(self) -> str:
        a, b, c, al, be, ga = self.celula
        linhas = [f"data_{re.sub(r'[^A-Za-z0-9]', '_', self.nome)}",
                  f"_chemical_formula_structural '{self.nome}'"]
        if self.grupo_espacial:
            linhas.append(f"_symmetry_space_group_name_H-M '{self.grupo_espacial}'")
        for tag, v in zip(("a", "b", "c", "alpha", "beta", "gamma"), (a, b, c, al, be, ga)):
            linhas.append(f"_cell_{'length' if len(tag) == 1 else 'angle'}_{tag} {v:g}")
        linhas += ["loop_", "_symmetry_equiv_pos_as_xyz"]
        for rot, trans in self.operacoes:
            linhas.append("'" + ", ".join(_formatar_linha_op(rot[i], trans[i]) for i in range(3)) + "'")
        linhas += ["loop_", "_atom_site_label", "_atom_site_type_symbol", "_atom_site_fract_x",
                   "_atom_site_fract_y", "_atom_site_fract_z", "_atom_site_occupancy", "_atom_site_B_iso_or_equiv"]
        for i, (el, x, y, z, occ, bi) in enumerate(self.atomos, 1):
            linhas.append(f"{el}{i} {el} {x:g} {y:g} {z:g} {occ:g} {bi:g}")
        return "\n".join(linhas) + "\n"


def _formatar_linha_op(rot, trans) -> str:
    termos = []
    for coef, eixo in zip(rot, "xyz"):
        if abs(coef) < 1e-9:
            continue
        termos.append(("-" if coef < 0 else "+") + ("" if abs(abs(coef) - 1) < 1e-9 else f"{abs(coef):g}") + eixo)
    t = float(trans) % 1.0
    if t > 1e-9:
        termos.append("+" + str(Fraction(t).limit_denominator(12)))
    s = "".join(termos) or "0"
    return s[1:] if s.startswith("+") else s


def fase_do_dict(dados: dict) -> Fase:
    return Fase.de_cif(dados.get("cif", ""), dados.get("nome") or None)


# ============================================================================
# Exemplo: CeO2 (fluorita, Fm-3m) gerado aqui mesmo, sem depender de arquivos de terceiros
# ============================================================================
def _operacoes_fm3m() -> list:
    """48 operações do grupo pontual m-3m (permutações e trocas de sinal) x 4 translações da rede F."""
    ops = []
    for perm in itertools.permutations(range(3)):
        for sinais in itertools.product((1, -1), repeat=3):
            rot = np.zeros((3, 3))
            for linha, (col, s) in enumerate(zip(perm, sinais)):
                rot[linha, col] = s
            for t in ((0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0)):
                ops.append((rot, np.array(t, dtype=float)))
    return ops


def fase_exemplo_ceo2() -> Fase:
    fase = Fase("CeO2", (5.411, 5.411, 5.411, 90.0, 90.0, 90.0), _operacoes_fm3m(),
                [("Ce", 0.0, 0.0, 0.0, 1.0, 0.3), ("O", 0.25, 0.25, 0.25, 1.0, 0.6)], "F m -3 m")
    fase.cif = fase.para_cif()
    return fase


def padrao_simulado(fase: Fase, dois_theta: np.ndarray, comprimento_onda: float = COMPRIMENTO_ONDA_PADRAO,
                    fwhm: float = 0.35, fundo: float = 120.0, escala: float = 2000.0, ruido: float = 0.0,
                    semente: int = 0) -> np.ndarray:
    """Difratograma simulado (picos pseudo-Voigt sobre fundo decrescente): dados de exemplo e testes."""
    x = np.asarray(dois_theta, dtype=float)
    y = fundo * (1 + 2.5 * np.exp(-(x - x.min()) / 12.0))
    for r in fase.reflexoes(comprimento_onda, float(x.min()) - 2, float(x.max()) + 2, 0.1):
        largura = fwhm * (1 + 0.004 * r.dois_theta)
        g = np.exp(-4 * math.log(2) * ((x - r.dois_theta) / largura) ** 2)
        lor = 1 / (1 + 4 * ((x - r.dois_theta) / largura) ** 2)
        y += escala * r.intensidade / 100 * (0.6 * g + 0.4 * lor)
    if ruido:
        rng = np.random.default_rng(semente)
        y = rng.poisson(np.clip(y, 0, None) * ruido) / ruido
    return y


def projeto_exemplo_dict() -> dict:
    """Dados e configuração do projeto de exemplo de DRX (usado pelo app e pela API)."""
    fase = fase_exemplo_ceo2()
    x = np.round(np.arange(10.0, 80.0001, 0.02), 4)
    df = pd.DataFrame({
        COLUNA_2THETA: x,
        "CeO2 calcinado 500 °C": padrao_simulado(fase, x, fwhm=0.45, escala=1800, ruido=1.0, semente=1),
        "CeO2 calcinado 800 °C": padrao_simulado(fase, x, fwhm=0.22, escala=2600, ruido=1.0, semente=2),
    })
    return {"df": df, "config": {"drx_fases": [fase.para_dict(cor="#b91c1c")]}}
