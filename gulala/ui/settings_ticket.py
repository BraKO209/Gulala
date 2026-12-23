from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit,
    QMessageBox, QGridLayout, QLineEdit, QTextBrowser, QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import get_connection
from config import (
    APP_NAME, COLOR_BROWN, COLOR_BROWN_MUTED, COLOR_BORDER, COLOR_CREAM_LIGHT,
    BTN_PRIMARY_QSS,
)
from ui.ticket_printer import cargar_logo_base64, construir_html_ticket_cliente


class TicketEditorWidget(QWidget):
    """Editor de textos del ticket del cliente con vista previa en vivo."""

    ticket_actualizado = pyqtSignal()

    def __init__(self):
        super().__init__()
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(20)

        # ---------- Izquierda: Formulario ----------
        left = QVBoxLayout()
        left.setSpacing(12)

        instruccion = QLabel(
            "Configurá los textos que aparecen en el Ticket de Cliente. "
            "La vista previa de la derecha se actualiza automáticamente."
        )
        instruccion.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        instruccion.setWordWrap(True)
        left.addWidget(instruccion)

        grid = QGridLayout()
        grid.setSpacing(10)

        self.edit_nombre_local = QLineEdit()
        self.edit_header = QTextEdit()
        self.edit_header.setMaximumHeight(82)
        self.edit_pie = QTextEdit()
        self.edit_pie.setMaximumHeight(82)

        for lbl_txt, w, row in (
            ("Nombre del local:", self.edit_nombre_local, 0),
            ("Encabezado del ticket:", self.edit_header, 1),
            ("Pie del ticket:", self.edit_pie, 2),
        ):
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet(f"font-weight: 700; color: {COLOR_BROWN}; font-size: 13px;")
            grid.addWidget(lbl, row, 0)
            grid.addWidget(w, row, 1)

        left.addLayout(grid)

        btn_guardar = QPushButton("Guardar configuración de ticket")
        btn_guardar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_guardar.setStyleSheet(BTN_PRIMARY_QSS)
        btn_guardar.clicked.connect(self._guardar)
        left.addWidget(btn_guardar)
        left.addStretch()

        root.addLayout(left, stretch=3)

        # ---------- Derecha: Vista previa en vivo del ticket ----------
        right_card = QFrame()
        right_card.setMinimumWidth(345)
        right_card.setMaximumWidth(420)
        right_card.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 12px;
            }}
        """)
        rl = QVBoxLayout(right_card)
        rl.setContentsMargins(12, 10, 12, 12)
        rl.setSpacing(8)

        lbl_prev = QLabel("VISTA PREVIA EN VIVO DEL TICKET")
        lbl_prev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_prev.setStyleSheet(
            f"font-size: 11px; font-weight: 900; color: {COLOR_BROWN}; letter-spacing: 1px; border: none;"
        )
        rl.addWidget(lbl_prev)

        self.preview = QTextBrowser()
        self.preview.setStyleSheet(f"""
            QTextBrowser {{
                background: #FFFFFF;
                border: 1px solid {COLOR_BORDER};
                border-radius: 8px;
            }}
        """)
        rl.addWidget(self.preview, stretch=1)

        root.addWidget(right_card, stretch=2)

        # Actualizar preview en vivo al escribir
        self.edit_nombre_local.textChanged.connect(self.actualizar_preview)
        self.edit_header.textChanged.connect(self.actualizar_preview)
        self.edit_pie.textChanged.connect(self.actualizar_preview)

        self.recargar()

    # ------------------------------------------------------------------
    def recargar(self):
        self._cargar_configuracion()
        self.actualizar_preview()

    def _cargar_configuracion(self):
        conn = get_connection()
        cur = conn.cursor()
        defaults = {
            "nombre_local": APP_NAME,
            "texto_ticket_header": "GULALA - BURRITOS Y COMBOS",
            "texto_ticket_pie": "¡Gracias por tu compra!",
        }
        for widget in (self.edit_nombre_local, self.edit_header, self.edit_pie):
            widget.blockSignals(True)
        for key, default in defaults.items():
            row = cur.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            valor = row["value"] if row else default
            if key == "nombre_local":
                self.edit_nombre_local.setText(valor)
            elif key == "texto_ticket_header":
                self.edit_header.setPlainText(valor)
            elif key == "texto_ticket_pie":
                self.edit_pie.setPlainText(valor)
        for widget in (self.edit_nombre_local, self.edit_header, self.edit_pie):
            widget.blockSignals(False)
        conn.close()

    def actualizar_preview(self):
        conn = get_connection()
        row = conn.execute("SELECT value FROM settings WHERE key='logo_bytes'").fetchone()
        conn.close()
        logo_b64 = cargar_logo_base64(row["value"] if row else None)

        pedido_demo = {
            "customer_name": "Cliente de ejemplo",
            "km_delivery": 2.5,
            "costo_delivery": 2000,
            "subtotal": 18000,
            "total": 20000,
            "medio_pago": "Transferencia",
            "items": [
                {
                    "nombre": "CHIMUELO",
                    "opcion_proteina": "Carne",
                    "qty": 1,
                    "line_total": 15500,
                    "excluded_ingredient_names": ["Choclo"],
                    "side_nombre": "Papas",
                    "extras": [],
                    "nota_cocina": "Bien doradito",
                },
                {
                    "nombre": "Pepsi",
                    "qty": 1,
                    "line_total": 2500,
                },
            ],
        }
        html_ticket = construir_html_ticket_cliente(
            pedido=pedido_demo,
            order_number=42,
            nombre_local=self.edit_nombre_local.text().strip() or APP_NAME,
            texto_header=self.edit_header.toPlainText().strip() or "GULALA - BURRITOS Y COMBOS",
            texto_pie=self.edit_pie.toPlainText().strip() or "¡Gracias por tu compra!",
            logo_b64=logo_b64,
            logo_width=64,
        )
        self.preview.setHtml(html_ticket)

    def _guardar(self):
        datos = {
            "nombre_local": self.edit_nombre_local.text().strip() or APP_NAME,
            "texto_ticket_header": self.edit_header.toPlainText().strip() or "GULALA - BURRITOS Y COMBOS",
            "texto_ticket_pie": self.edit_pie.toPlainText().strip() or "¡Gracias por tu compra!",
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
        self.actualizar_preview()
        self.ticket_actualizado.emit()
        QMessageBox.information(self, "Guardado", "Configuración de ticket guardada correctamente.")
