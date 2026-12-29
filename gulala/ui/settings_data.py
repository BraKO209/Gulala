import hashlib
import hmac
import os
from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QFrame, QDialog, QLineEdit,
)
from PyQt6.QtCore import Qt, pyqtSignal

from config import (
    COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_BROWN, COLOR_BROWN_MUTED, COLOR_ORANGE, COLOR_PELIGRO,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ACCENT_QSS, BTN_DANGER_OUTLINE_QSS,
)
from database.connection import (
    exportar_backup, restaurar_backup, obtener_resumen_datos,
    limpiar_historial_ventas,
)

# Hash SHA-256 de la contraseña de administrador para vaciar historial
_ADMIN_RESET_PASSWORD_HASH = "8f6158788fef794c4a869e467373a2df63451c2f7f17f88a69bf40520c41ce92"


def verificar_contrasena_limpieza(contrasena: str) -> bool:
    """Valida en tiempo constante la contraseña requerida para vaciar o borrar historial."""
    digest = hashlib.sha256((contrasena or "").strip().encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest, _ADMIN_RESET_PASSWORD_HASH)


def pedir_contrasena_jefe(parent, mensaje: str = "Ingresá la contraseña de administrador para continuar:") -> bool:
    """Muestra un diálogo con campo oculto para autorizar operaciones sensibles de historial."""
    dlg = QDialog(parent)
    dlg.setWindowTitle("Autorización de administrador")
    dlg.setFixedWidth(360)

    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(12)

    lbl = QLabel(mensaje)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {COLOR_BROWN};")
    lay.addWidget(lbl)

    txt_pass = QLineEdit()
    txt_pass.setEchoMode(QLineEdit.EchoMode.Password)
    txt_pass.setPlaceholderText("Contraseña...")
    lay.addWidget(txt_pass)

    btns = QHBoxLayout()
    btns.setSpacing(8)
    btns.addStretch()

    btn_cancel = QPushButton("Cancelar")
    btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_cancel.setStyleSheet(BTN_SECONDARY_QSS)
    btn_cancel.clicked.connect(dlg.reject)

    btn_ok = QPushButton("Autorizar")
    btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_ok.setStyleSheet(BTN_PRIMARY_QSS)
    btn_ok.setDefault(True)
    btn_ok.clicked.connect(dlg.accept)

    btns.addWidget(btn_cancel)
    btns.addWidget(btn_ok)
    lay.addLayout(btns)

    txt_pass.setFocus()
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return False

    if not verificar_contrasena_limpieza(txt_pass.text()):
        QMessageBox.warning(
            parent,
            "Contraseña incorrecta",
            "La contraseña ingresada es incorrecta. No se borraron datos.",
        )
        return False
    return True


class DataSettingsWidget(QWidget):
    """Gestión de almacenamiento local persistente, copias de seguridad y restauración."""

    datos_restaurados = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        info = QLabel(
            "Todos los datos de GULALA (ventas, clientes, productos, precios y ajustes) "
            "se guardan automáticamente de forma local y permanente en tu equipo, junto con "
            "respaldos automáticos diarios."
        )
        info.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        info.setWordWrap(True)
        layout.addWidget(info)

        # Tarjeta de estado de almacenamiento
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1.5px solid {COLOR_BORDER_STRONG};
                border-radius: 12px;
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(8)

        titulo_card = QLabel("Estado de la base de datos local")
        titulo_card.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {COLOR_BROWN};")
        c_lay.addWidget(titulo_card)

        self.lbl_ruta_db = QLabel()
        self.lbl_ruta_db.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_ruta_db.setWordWrap(True)
        self.lbl_ruta_db.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN};")
        c_lay.addWidget(self.lbl_ruta_db)

        self.lbl_resumen = QLabel()
        self.lbl_resumen.setWordWrap(True)
        self.lbl_resumen.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLOR_ORANGE};")
        c_lay.addWidget(self.lbl_resumen)

        self.lbl_backups = QLabel()
        self.lbl_backups.setWordWrap(True)
        self.lbl_backups.setStyleSheet(f"font-size: 11.5px; color: {COLOR_BROWN_MUTED};")
        c_lay.addWidget(self.lbl_backups)

        layout.addWidget(card)

        # Botones de respaldo / restauración
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        btn_exportar = QPushButton("Guardar copia de seguridad (.db)")
        btn_exportar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_exportar.setStyleSheet(BTN_PRIMARY_QSS)
        btn_exportar.clicked.connect(self._exportar_backup)

        btn_restaurar = QPushButton("Restaurar respaldo (.db)")
        btn_restaurar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_restaurar.setStyleSheet(BTN_ACCENT_QSS)
        btn_restaurar.clicked.connect(self._restaurar_backup)

        row1.addWidget(btn_exportar)
        row1.addWidget(btn_restaurar)
        row1.addStretch()
        layout.addLayout(row1)

        # Botones de acceso a carpetas locales
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        btn_carpeta = QPushButton("Abrir carpeta de datos")
        btn_carpeta.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_carpeta.setStyleSheet(BTN_SECONDARY_QSS)
        btn_carpeta.clicked.connect(lambda: self._abrir_carpeta(self._info.get("data_dir", "")))

        btn_backups = QPushButton("Abrir respaldos automáticos")
        btn_backups.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_backups.setStyleSheet(BTN_SECONDARY_QSS)
        btn_backups.clicked.connect(lambda: self._abrir_carpeta(self._info.get("backups_dir", "")))

        btn_pdfs = QPushButton("Abrir respaldos PDF")
        btn_pdfs.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_pdfs.setStyleSheet(BTN_SECONDARY_QSS)
        btn_pdfs.clicked.connect(lambda: self._abrir_carpeta(self._info.get("pdf_dir", "")))

        row2.addWidget(btn_carpeta)
        row2.addWidget(btn_backups)
        row2.addWidget(btn_pdfs)
        row2.addStretch()
        layout.addLayout(row2)

        # Zona de limpieza de historial (conserva menú, precios, delivery y ajustes)
        clean_card = QFrame()
        clean_card.setStyleSheet(f"""
            QFrame {{
                background: #FFF5F5;
                border: 1.5px solid #FECACA;
                border-radius: 12px;
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        cl_lay = QVBoxLayout(clean_card)
        cl_lay.setContentsMargins(16, 12, 16, 12)
        cl_lay.setSpacing(8)

        lbl_clean_title = QLabel("Limpiar historial de pruebas / reiniciar operaciones")
        lbl_clean_title.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {COLOR_PELIGRO};")
        cl_lay.addWidget(lbl_clean_title)

        lbl_clean_desc = QLabel(
            "Borra las ventas registradas y reinicia la numeración de comandas a #0001. "
            "Tus productos, ingredientes, precios, tarifas de delivery, logo y ajustes se conservan intactos. "
            "Requiere contraseña de administrador."
        )
        lbl_clean_desc.setWordWrap(True)
        lbl_clean_desc.setStyleSheet(f"font-size: 11.5px; color: {COLOR_BROWN_MUTED};")
        cl_lay.addWidget(lbl_clean_desc)

        row3 = QHBoxLayout()
        row3.setSpacing(10)

        btn_limpiar_ventas = QPushButton("Vaciar solo historial de ventas")
        btn_limpiar_ventas.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_limpiar_ventas.setStyleSheet(BTN_DANGER_OUTLINE_QSS)
        btn_limpiar_ventas.clicked.connect(lambda: self._confirmar_limpieza(incluir_clientes=False))

        btn_limpiar_todo = QPushButton("Vaciar ventas y clientes")
        btn_limpiar_todo.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_limpiar_todo.setStyleSheet(BTN_DANGER_OUTLINE_QSS)
        btn_limpiar_todo.clicked.connect(lambda: self._confirmar_limpieza(incluir_clientes=True))

        row3.addWidget(btn_limpiar_ventas)
        row3.addWidget(btn_limpiar_todo)
        row3.addStretch()
        cl_lay.addLayout(row3)

        layout.addWidget(clean_card)

        layout.addStretch()
        self._info = {}
        self.recargar()

    # ------------------------------------------------------------------
    def recargar(self):
        self._info = obtener_resumen_datos()
        size_kb = self._info["db_size_bytes"] / 1024.0
        size_txt = f"{size_kb / 1024.0:.2f} MB" if size_kb >= 1024 else f"{size_kb:.1f} KB"

        self.lbl_ruta_db.setText(f"Archivo activo: {self._info['db_path']}")
        self.lbl_resumen.setText(
            f"Registros guardados: {self._info['orders']} ventas  •  "
            f"{self._info['customers']} clientes  •  "
            f"{self._info['products']} productos  •  Tamaño: {size_txt}"
        )
        self.lbl_backups.setText(
            f"Respaldos automáticos disponibles: {self._info['auto_backups']} "
            f"(se guarda uno nuevo automáticamente cada día al abrir la app)."
        )

    def _abrir_carpeta(self, ruta: str):
        if not ruta:
            return
        os.makedirs(ruta, exist_ok=True)
        try:
            os.startfile(ruta)
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"No se pudo abrir la carpeta:\n{exc}")

    def _exportar_backup(self):
        sugerido = f"GULALA_respaldo_{datetime.now().strftime('%Y%m%d_%H%M')}.db"
        destino, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar copia de seguridad de GULALA",
            sugerido,
            "Base de datos SQLite (*.db)",
        )
        if not destino:
            return
        if not destino.lower().endswith(".db"):
            destino += ".db"
        try:
            ruta = exportar_backup(destino)
            self.recargar()
            QMessageBox.information(
                self,
                "Respaldo creado",
                f"La copia de seguridad se guardó correctamente en:\n{ruta}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al respaldar", f"No se pudo crear el respaldo:\n{exc}")

    def _restaurar_backup(self):
        origen, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar respaldo de GULALA",
            self._info.get("backups_dir", ""),
            "Base de datos SQLite (*.db)",
        )
        if not origen:
            return

        resp = QMessageBox.question(
            self,
            "Confirmar restauración",
            "¿Seguro que querés restaurar los datos desde este archivo?\n\n"
            f"{origen}\n\n"
            "Antes de sobrescribir, GULALA guardará automáticamente una copia "
            "de seguridad de tus datos actuales.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            restaurar_backup(origen)
            self.recargar()
            self.datos_restaurados.emit()
            QMessageBox.information(
                self,
                "Datos restaurados",
                "Los datos se restauraron correctamente y todas las vistas fueron actualizadas.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al restaurar", f"No se pudo restaurar el respaldo:\n{exc}")

    def _confirmar_limpieza(self, incluir_clientes: bool):
        if not pedir_contrasena_jefe(self):
            return

        alcance = (
            "TODO el historial de ventas Y todos los clientes registrados"
            if incluir_clientes
            else "TODO el historial de ventas (conservando los clientes)"
        )
        resp = QMessageBox.question(
            self,
            "Confirmar limpieza de datos",
            f"¿Seguro que querés borrar {alcance}?\n\n"
            "• La próxima comanda volverá a comenzar desde #0001.\n"
            "• Tus productos, ingredientes, precios, delivery, logo y ajustes NO se borran.\n"
            "• Antes de borrar, se guardará un respaldo preventivo automático.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            limpiar_historial_ventas(incluir_clientes=incluir_clientes)
            self.recargar()
            self.datos_restaurados.emit()
            QMessageBox.information(
                self,
                "Historial limpio",
                "Se vaciaron los registros seleccionados correctamente. "
                "El sistema quedó listo para registrar nuevas operaciones.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al limpiar", f"No se pudo vaciar el historial:\n{exc}")
