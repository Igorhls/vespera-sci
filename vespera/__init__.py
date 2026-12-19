"""
Vespera Sci: estúdio científico de gráficos e estatística.

Pacotes:
- vespera.core: motor sem interface (projetos, renderização, exportação, estatística). Use em scripts.
- vespera.gui: aplicativo desktop (PySide6 / Qt).
- vespera.config: paletas, fontes, configuração padrão e modelos de dados.
- vespera.cli: linha de comando (python -m vespera --help).
"""


def _ler_versao() -> str:
    try:
        from vespera.core.updater import ler_versao_local

        return ler_versao_local().get("version", "0.0.0")
    except Exception:
        return "0.0.0"


def __getattr__(nome):
    if nome == "__version__":
        versao = _ler_versao()
        globals()["__version__"] = versao
        return versao
    raise AttributeError(f"module 'vespera' has no attribute {nome!r}")
