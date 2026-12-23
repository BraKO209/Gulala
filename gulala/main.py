import ctypes
import os
import sys
import traceback
from datetime import datetime

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QIcon

from config import APP_NAME, APP_ICON_PATH, LOGO_PATH, DEFAULT_LOGO_PATH, DATA_DIR
from database.connection import init_db
from database.seed import seed_database
from ui.main_window import MainWindow


def _configurar_app_id_windows():
    """Registra el AppUserModelID para que Windows muestre el ícono de GULALA en la barra de tareas."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GULALA.POS.Desktop.1")
        except Exception:
            pass


def _instalar_manejador_errores():
    """Registra errores inesperados en DATA_DIR/error.log y muestra aviso al usuario en modo escritorio."""
    def _excepthook(exc_type, exc_value, exc_tb):
        detalle = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            log_path = os.path.join(DATA_DIR, "error.log")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n--- {datetime.now().isoformat()} ---\n{detalle}\n")
        except Exception:
            pass
        if QApplication.instance() is not None:
            QMessageBox.critical(
                None,
                f"{APP_NAME} — Error inesperado",
                f"Ocurrió un error inesperado:\n{exc_value}\n\n"
                f"Se guardó el detalle en:\n{os.path.join(DATA_DIR, 'error.log')}",
            )
        else:
            sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _excepthook


def _obtener_icono_app() -> QIcon:
    for ruta in (APP_ICON_PATH, LOGO_PATH, DEFAULT_LOGO_PATH):
        if ruta and os.path.exists(ruta):
            icon = QIcon(ruta)
            if not icon.isNull():
                return icon
    return QIcon()


def main():
    _configurar_app_id_windows()
    init_db()
    seed_database()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    icon = _obtener_icono_app()
    if not icon.isNull():
        app.setWindowIcon(icon)

    _instalar_manejador_errores()

    window = MainWindow()
    if not icon.isNull():
        window.setWindowIcon(icon)
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
