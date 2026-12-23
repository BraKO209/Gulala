from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QComboBox,
    QMessageBox, QFormLayout, QFrame,
)
from PyQt6.QtCore import Qt
from PyQt6.QtPrintSupport import QPrinterInfo

from database.connection import get_connection
from config import (
    COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BROWN_MUTED, BTN_PRIMARY_QSS,
)


class PrintersSettingsWidget(QWidget):
    """Configuración de impresoras: ticket cliente vs comanda de cocina."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        instruccion = QLabel(
            "Seleccioná la impresora predeterminada para cada tipo de impresión. "
            "Si se deja en blanco, se usará la impresora predeterminada del sistema."
        )
        instruccion.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        instruccion.setWordWrap(True)
        layout.addWidget(instruccion)

        box = QFrame()
        box.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
                padding: 16px;
            }}
        """)
        form = QFormLayout(box)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.combo_ticket = QComboBox()
        self.combo_comanda = QComboBox()
        for cb in (self.combo_ticket, self.combo_comanda):
            cb.addItem("(Predeterminada del sistema)", "")
            for info in QPrinterInfo.availablePrinters():
                cb.addItem(info.printerName(), info.printerName())

        form.addRow("Impresora Ticket Cliente:", self.combo_ticket)
        form.addRow("Impresora Comanda Cocina:", self.combo_comanda)
        layout.addWidget(box)

        btn_guardar = QPushButton("Guardar impresoras")
        btn_guardar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_guardar.setStyleSheet(BTN_PRIMARY_QSS)
        btn_guardar.clicked.connect(self._guardar)
        layout.addWidget(btn_guardar)

        layout.addStretch()
        self.recargar()

    def recargar(self):
        self._cargar_configuracion()

    def _cargar_configuracion(self):
        conn = get_connection()
        cur = conn.cursor()
        for key, combo in (
            ("impresora_ticket", self.combo_ticket),
            ("impresora_comanda", self.combo_comanda),
        ):
            row = cur.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            valor = row["value"] if row else ""
            idx = combo.findData(valor)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        conn.close()

    def _guardar(self):
        datos = {
            "impresora_ticket": self.combo_ticket.currentData() or "",
            "impresora_comanda": self.combo_comanda.currentData() or "",
        }
        conn = get_connection()
        cur = conn.cursor()
        for key, valor in datos.items():
            cur.execute(
                "INSERT INTO settings (key, value) VALUES (?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, valor),
            )
        conn.commit()
        conn.close()
        QMessageBox.information(self, "Guardado", "Impresoras configuradas correctamente.")
