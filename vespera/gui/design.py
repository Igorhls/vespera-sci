"""
Tokens de design do Vespera Sci: a escala única de espaçamento, fontes e cantos.

Todo número de layout da interface sai daqui, em vez de valores soltos espalhados pelos
widgets. Assim a identidade visual futura (a partir da logo) e os ajustes por sistema
operacional mudam num lugar só.

Base: grade de 4 px (Fluent 2, Microsoft), com 2 px como meio passo para detalhes finos.
Fontes: corpo de 13 px, o tamanho de texto padrão do macOS e denso o bastante no Windows.
Cantos: aninhados, o canto interno = canto externo - folga (regra da Apple para cantos
concêntricos), por isso o trilho do seletor tem 8 px e as opções dentro dele, 6 px.
"""


class Esp:
    """Espaçamentos (px): margens, distância entre controles e preenchimentos."""

    NENHUM = 0
    XXS = 2   # meio passo: entre linhas de texto coladas, bordas finas
    XS = 4    # ícone e texto, botões de ferramenta
    S = 8     # entre controles de um mesmo grupo (padrão)
    M = 12    # margem interna de cartões e grupos
    L = 16    # entre seções
    XL = 24   # margens de telas inteiras
    XXL = 32  # respiro de títulos grandes


class Fonte:
    """Escala tipográfica (px). A família é a do sistema, definida em app.py."""

    ROTULO = 11     # rótulos de seção em caixa alta, selos
    LEGENDA = 12    # textos de apoio, cabeçalhos de tabela, barra de status
    CORPO = 13      # texto e controles
    SUBTITULO = 15  # títulos de cartões, painéis e diálogos
    TITULO = 28     # título da tela inicial


class Raio:
    """Cantos arredondados (px)."""

    PEQUENO = 4    # caixas de seleção, barras de rolagem, dicas
    CONTROLE = 6   # botões, campos, itens de menu, opções do seletor
    TRILHO = 8     # trilho do seletor segmentado (CONTROLE + folga de 2)
    CARTAO = 10    # cartões, menus, grupos, painéis
    DESTAQUE = 12  # cartões grandes da tela inicial


class Tam:
    """Tamanhos fixos (px)."""

    CONTROLE = 32       # altura de botões e campos (padrão do Fluent 2)
    ICONE = 16          # ícones dentro de botões
    BOTAO_ICONE = 32    # botão só com ícone (quadrado)
    BARRA_ROLAGEM = 8
    # Preenchimento vertical de botões e campos: (32 - ~18 da linha de texto - 2 da borda) / 2.
    # É o único 6 fora da grade de 4 px, como o meio passo do próprio Fluent 2 (size60).
    PREENCHIMENTO_CONTROLE = 6


def margens(valor: int):
    """Atalho para setContentsMargins com o mesmo valor nos quatro lados."""
    return (valor, valor, valor, valor)
