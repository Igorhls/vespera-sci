"""
vespera.core: o motor do Vespera Sci, sem interface gráfica (não depende do Qt).

Pode ser usado em scripts Python, em lote e por outros programas (por exemplo, um plugin do QGIS):

    from vespera.core import Projeto

    proj = Projeto.abrir("campanha.vespera")
    proj.exportar("figura.pdf")

API pública:
- Projeto, abrir: projeto do Vespera (dados + títulos + configuração), com renderizar() e exportar().
- renderizar, exportar_figura: desenhar um gráfico a partir de DataFrame + configuração.
- TIPOS_GRAFICO, DEFAULT_CONFIG.
- calcular_regressao_linear, calcular_banda_regressao: estatística usada nos gráficos de dispersão.

Os nomes são carregados sob demanda: importar vespera.core não carrega o matplotlib nem o pandas.
"""

_EXPORTADOS = {
    "Projeto": ("vespera.core.projeto", "Projeto"),
    "abrir": ("vespera.core.projeto", "abrir"),
    "EXTENSOES_PROJETO": ("vespera.core.projeto", "EXTENSOES_PROJETO"),
    "renderizar": ("vespera.core.renderizacao", "renderizar"),
    "exportar_figura": ("vespera.core.renderizacao", "exportar_figura"),
    "TIPOS_GRAFICO": ("vespera.core.renderizacao", "TIPOS_GRAFICO"),
    "FORMATOS_EXPORTACAO": ("vespera.core.renderizacao", "FORMATOS_EXPORTACAO"),
    "DEFAULT_CONFIG": ("vespera.config.themes", "DEFAULT_CONFIG"),
    "calcular_regressao_linear": ("vespera.core.sanitizer", "calcular_regressao_linear"),
    "calcular_banda_regressao": ("vespera.core.sanitizer", "calcular_banda_regressao"),
}

__all__ = sorted(_EXPORTADOS)


def __getattr__(nome):
    if nome in _EXPORTADOS:
        import importlib

        modulo, atributo = _EXPORTADOS[nome]
        valor = getattr(importlib.import_module(modulo), atributo)
        globals()[nome] = valor
        return valor
    raise AttributeError(f"module 'vespera.core' has no attribute {nome!r}")


def __dir__():
    return sorted(set(globals()) | set(__all__))
