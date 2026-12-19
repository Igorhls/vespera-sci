"""
Inicialização do aplicativo desktop do Vespera Sci.
Chamado por `python main.py [arquivo]`, `python -m vespera [arquivo]` e pelo VesperaSci.exe.
"""

import logging
import os
import sys

from vespera.core.paths import configurar_logging, diretorio_recursos

logger = logging.getLogger("vespera")


def _registrar_excecao_nao_tratada(tipo, valor, tb):
    """Erros não tratados vão para o log em vez de desaparecerem (no .exe sem console não há stderr)."""
    if issubclass(tipo, KeyboardInterrupt):
        sys.__excepthook__(tipo, valor, tb)
        return
    logger.critical("Exceção não tratada", exc_info=(tipo, valor, tb))


def executar(arquivo: str = None) -> int:
    """Abre a janela principal; com `arquivo`, já carrega esse projeto (.vespera / .json)."""
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFontDatabase, QIcon
    from PySide6.QtWidgets import QApplication

    from vespera.gui.main_window import VesperaMainWindow

    caminho_log = configurar_logging()
    sys.excepthook = _registrar_excecao_nao_tratada
    logger.info("Iniciando Vespera Sci (log: %s)", caminho_log)

    # Desacopla o ícone da barra de tarefas do executável genérico do Python no Windows
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("vesperasci.desktop.app.1.0")
        except (AttributeError, OSError):
            logger.debug("Não foi possível definir o AppUserModelID")

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Vespera Sci")
    app.setOrganizationName("VesperaSci")
    # Fonte nativa do sistema (SF, Segoe UI...): aparência de app do próprio SO e nada a mais no pacote
    app.setFont(QFontDatabase.systemFont(QFontDatabase.GeneralFont))

    icon_path = os.path.join(diretorio_recursos(), "assets", "app_icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = VesperaMainWindow()
    window.show()
    if arquivo:
        # Depois da sessão restaurada, para que o arquivo pedido prevaleça sobre o último projeto aberto
        QTimer.singleShot(0, lambda: window.abrir_arquivo(arquivo))

    return app.exec()
