# -*- mode: python ; coding: utf-8 -*-
"""
Configuração única de empacotamento do Vespera Sci (PyInstaller) para Windows e macOS.
Usada por build_macos.sh, build_exe.py e pelo workflow do GitHub: pyinstaller --noconfirm VesperaSci.spec
"""

import json
import re
import sys

NOME = "VesperaSci"
MACOS = sys.platform == "darwin"

with open("version.json", encoding="utf-8") as f:
    VERSAO = json.load(f)["version"]

# Módulos que o app não usa, mas que viriam junto por dependências opcionais
EXCLUDES = [
    "tkinter",
    "_tkinter",
    "PySide6.QtNetwork",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtPdf",
    "PySide6.QtDBus",
    "requests",
    "urllib3",
    "IPython",
    "pytest",
]

# Bibliotecas e plugins do Qt que só servem aos módulos acima. Entram via plugins genéricos
# (o leitor de PDF de imageformats puxa o QtPdf; o teclado virtual puxa Qt Quick/QML) e
# custam ~25 MB e dezenas de bibliotecas verificadas pelo sistema a cada abertura.
# Cobre os nomes no macOS (QtPdf.framework), Windows (Qt6Pdf.dll) e Linux (libQt6Pdf.so).
QT_DESCARTADOS = re.compile(
    r"Qt6?(Pdf|Quick|Qml|VirtualKeyboard|Network)"
    r"|/plugins/(platforminputcontexts|networkinformation|tls)/"
    r"|/imageformats/(lib)?qpdf"
    r"|qtuiotouchplugin"  # toque via protocolo TUIO (rede): depende do QtNetwork
)


def _manter(entrada):
    return not QT_DESCARTADOS.search(entrada[0].replace("\\", "/"))


a = Analysis(
    ["main.py"],
    # O código (pacote vespera/) entra pelos imports; aqui só os arquivos que não são Python
    datas=[("assets", "assets"), ("version.json", ".")],
    # O matplotlib só importa estes backends ao salvar em PDF/SVG; sem isso a exportação falha no app empacotado
    hiddenimports=["matplotlib.backends.backend_pdf", "matplotlib.backends.backend_svg"],
    excludes=EXCLUDES,
)
a.binaries = [b for b in a.binaries if _manter(b)]
a.datas = [d for d in a.datas if _manter(d)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NOME,
    console=False,
    # UPX deixa a abertura mais lenta (descompressão) e invalida a assinatura no macOS
    upx=False,
    icon="assets/app_icon.icns" if MACOS else "assets/app_icon.ico",
)
executaveis = [exe]
if not MACOS:
    # vespera.exe: mesma aplicação com console, para a linha de comando (vespera render projeto.vespera)
    executaveis.append(EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="vespera",
        console=True,
        upx=False,
        icon="assets/app_icon.ico",
    ))
coll = COLLECT(*executaveis, a.binaries, a.datas, upx=False, name=NOME)

if MACOS:
    app = BUNDLE(
        coll,
        name=f"{NOME}.app",
        icon="assets/app_icon.icns",
        bundle_identifier="com.vesperasci.app",
        version=VERSAO,
        info_plist={
            "CFBundleDisplayName": "Vespera Sci",
            "NSHighResolutionCapable": True,
            # Com isto, um Mac abaixo do mínimo mostra um aviso claro em vez de abrir e fechar.
            # Tem de bater com a plataforma macosx_13_0 do workflow de build.
            "LSMinimumSystemVersion": "13.0",
        },
    )
