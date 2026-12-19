"""
Ponto de entrada do Vespera Sci (aplicativo e linha de comando).

    py main.py                          abre o aplicativo
    py main.py projeto.vespera          abre o aplicativo com o projeto
    py main.py render projeto.vespera -o figura.pdf
    py main.py --help

O código fica no pacote vespera/ (vespera.core, vespera.gui, vespera.cli).
"""

import os
import sys

from vespera.core.paths import diretorio_dados_usuario, executando_empacotado

if executando_empacotado():
    # O PyInstaller aponta o matplotlib para uma pasta temporária nova a cada execução, o que refaz o
    # catálogo de fontes do sistema (~10 s) em toda abertura. Precisa vir antes de importar o matplotlib.
    os.environ["MPLCONFIGDIR"] = os.path.join(diretorio_dados_usuario(), "matplotlib")

from vespera.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
