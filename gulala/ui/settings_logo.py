import os

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog,
    QMessageBox, QFrame,
)
from PyQt6.QtCore import Qt, QByteArray, QBuffer, QIODevice, pyqtSignal
from PyQt6.QtGui import QPixmap

from database.connection import get_connection
from config import (
    LOGO_PATH,
    COLOR_CREAM_LIGHT, COLOR_BORDER_STRONG, COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_DANGER_OUTLINE_QSS,
)


class LogoSettingsWidget(QWidget):
    """Configuración del logo de la empresa (header, ticket y vista previa)."""

    logo_cambiado = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        info = QLabel(
            "Este logo se muestra automáticamente en el encabezado del sistema, "
            "en el panel de venta y centrado en el Ticket de Cliente."
        )
        info.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        info.setWordWrap(True)
        layout.addWidget(info)

        preview_card = QFrame()
        preview_card.setFixedSize(260, 220)
        preview_card.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 2px dashed {COLOR_BORDER_STRONG};
                border-radius: 14px;
            }}
        """)
        pc_lay = QVBoxLayout(preview_card)
        pc_lay.setContentsMargins(14, 14, 14, 14)

        self.lbl_preview = QLabel("Sin logo cargado")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setStyleSheet(
            f"color: {COLOR_BROWN_MUTED}; font-size: 13px; border: none; background: transparent;"
        )
        pc_lay.addWidget(self.lbl_preview)
        layout.addWidget(preview_card)

        btns = QHBoxLayout()
        btns.setSpacing(10)

        btn_cargar = QPushButton("Cargar / actualizar logo (PNG, JPG)")
        btn_cargar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cargar.setStyleSheet(BTN_PRIMARY_QSS)
        btn_cargar.clicked.connect(self._cargar_logo)

        btn_quitar = QPushButton("Quitar logo")
        btn_quitar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_quitar.setStyleSheet(BTN_DANGER_OUTLINE_QSS)
        btn_quitar.clicked.connect(self._quitar_logo)

        btns.addWidget(btn_cargar)
        btns.addWidget(btn_quitar)
        btns.addStretch()
        layout.addLayout(btns)

        # Muestra de la paleta oficial del cliente
        pal_box = QFrame()
        pal_box.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER_STRONG};
                border-radius: 10px;
            }}
        """)
        pl = QHBoxLayout(pal_box)
        pl.setContentsMargins(12, 10, 12, 10)
        pl.setSpacing(12)
        lbl_pal = QLabel("Paleta activa GULALA:")
        lbl_pal.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN}; border: none;")
        pl.addWidget(lbl_pal)
        for nom, hx in (
            ("Orange #EC6426", "#EC6426"),
            ("Yellow #F8A91F", "#F8A91F"),
            ("Cream #FDE3CF", "#FDE3CF"),
            ("Brown #632713", "#632713"),
        ):
            chip = QLabel(nom)
            fg = "#FFFFFF" if hx in ("#EC6426", "#632713") else "#632713"
            chip.setStyleSheet(
                f"background: {hx}; color: {fg}; font-size: 11px; font-weight: 800; "
                f"padding: 5px 10px; border-radius: 6px; border: 1px solid rgba(99,39,19,0.2);"
            )
            pl.addWidget(chip)
        pl.addStretch()
        layout.addWidget(pal_box)

        layout.addStretch()
        self.recargar()

    # ------------------------------------------------------------------
    def recargar(self):
        self._cargar_logo_guardado()

    def _cargar_logo_guardado(self):
        pixmap = None
        if os.path.exists(LOGO_PATH):
            pixmap = QPixmap(LOGO_PATH)
        else:
            conn = get_connection()
            row = conn.execute("SELECT value FROM settings WHERE key='logo_bytes'").fetchone()
            conn.close()
            if row and row["value"]:
                pixmap = QPixmap()
                pixmap.loadFromData(QByteArray.fromHex(row["value"].encode()))

        if pixmap and not pixmap.isNull():
            self.lbl_preview.setPixmap(
                pixmap.scaled(
                    220, 185,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.lbl_preview.setText("")
        else:
            self.lbl_preview.clear()
            self.lbl_preview.setText("Sin logo cargado")

    def _cargar_logo(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar logo", "", "Imágenes (*.png *.jpg *.jpeg *.bmp)"
        )
        if not ruta:
            return

        pixmap = QPixmap(ruta)
        if pixmap.isNull():
            QMessageBox.warning(self, "Error", "No se pudo cargar la imagen seleccionada.")
            return

        self.lbl_preview.setPixmap(
            pixmap.scaled(
                220, 185,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.lbl_preview.setText("")

        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        pixmap.save(buffer, "PNG")
        hex_bytes = bytes(buffer.data()).hex()

        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO settings (key, value) VALUES ('logo_bytes', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (hex_bytes,),
        )
        conn.commit()
        conn.close()

        try:
            os.makedirs(os.path.dirname(LOGO_PATH), exist_ok=True)
            pixmap.save(LOGO_PATH, "PNG")
        except Exception:
            pass

        self.logo_cambiado.emit()

    def _quitar_logo(self):
        if QMessageBox.question(
            self, "Quitar logo", "¿Seguro que querés quitar el logo actual?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        conn.execute("DELETE FROM settings WHERE key='logo_bytes'")
        conn.commit()
        conn.close()
        self.lbl_preview.clear()
        self.lbl_preview.setText("Sin logo cargado")
        try:
            if os.path.exists(LOGO_PATH):
                os.remove(LOGO_PATH)
        except Exception:
            pass
        self.logo_cambiado.emit()
