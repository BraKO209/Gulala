from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit,
    QMessageBox, QGridLayout, QLineEdit, QTextBrowser, QFrame,
    QComboBox, QCheckBox, QTabWidget,
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QIcon

from database.connection import get_connection
from config import (
    APP_NAME, COLOR_BROWN, COLOR_BROWN_MUTED, COLOR_BORDER, COLOR_CREAM_LIGHT,
    BTN_PRIMARY_QSS, get_icon_path,
)
from ui.ticket_printer import (
    cargar_logo_base64,
    construir_html_ticket_cliente,
    construir_html_comanda_cocina,
    ICONOS_COMANDA_HEADER,
    ICONOS_COMANDA_ITEMS,
    ICONOS_PIE,
    DEFAULT_ICON_HEADER,
    DEFAULT_ICON_ITEM,
    DEFAULT_ICON_PIE,
)


class TicketEditorWidget(QWidget):
    """Editor de textos e íconos del Ticket de Cliente y la Comanda de Cocina con vista previa en vivo."""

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
            "Configurá los textos y los íconos personalizados que se imprimen en el "
            "Ticket de Cliente y la Comanda de Cocina. La vista previa se actualiza al instante."
        )
        instruccion.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        instruccion.setWordWrap(True)
        left.addWidget(instruccion)

        grid = QGridLayout()
        grid.setSpacing(10)

        self.edit_nombre_local = QLineEdit()
        self.edit_header = QTextEdit()
        self.edit_header.setMaximumHeight(68)
        self.edit_pie = QTextEdit()
        self.edit_pie.setMaximumHeight(68)

        for lbl_txt, w, row in (
            ("Nombre del local:", self.edit_nombre_local, 0),
            ("Encabezado del ticket:", self.edit_header, 1),
            ("Pie del ticket:", self.edit_pie, 2),
        ):
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet(f"font-weight: 700; color: {COLOR_BROWN}; font-size: 13px;")
            grid.addWidget(lbl, row, 0)
            grid.addWidget(w, row, 1)

        # Controles de personalización de íconos
        self.chk_mostrar_iconos = QCheckBox("Imprimir íconos GULALA en comandas y tickets")
        self.chk_mostrar_iconos.setChecked(True)
        self.chk_mostrar_iconos.setStyleSheet(f"font-weight: 800; color: {COLOR_BROWN}; font-size: 13px;")
        grid.addWidget(self.chk_mostrar_iconos, 3, 0, 1, 2)

        self.combo_ico_header = self._crear_combo_iconos(ICONOS_COMANDA_HEADER)
        self.combo_ico_item = self._crear_combo_iconos(ICONOS_COMANDA_ITEMS)
        self.combo_ico_pie = self._crear_combo_iconos(ICONOS_PIE)

        for lbl_txt, cb, row in (
            ("Ícono cabecera comanda:", self.combo_ico_header, 4),
            ("Ícono junto a ítems:", self.combo_ico_item, 5),
            ("Sticker de cierre:", self.combo_ico_pie, 6),
        ):
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet(f"font-weight: 700; color: {COLOR_BROWN}; font-size: 13px;")
            grid.addWidget(lbl, row, 0)
            grid.addWidget(cb, row, 1)

        left.addLayout(grid)

        btn_guardar = QPushButton("Guardar configuración de ticket y comanda")
        btn_guardar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_guardar.setStyleSheet(BTN_PRIMARY_QSS)
        btn_guardar.clicked.connect(self._guardar)
        left.addWidget(btn_guardar)
        left.addStretch()

        root.addLayout(left, stretch=3)

        # ---------- Derecha: Vista previa en vivo (Formato comandera 80 mm) ----------
        right_card = QFrame()
        right_card.setMinimumWidth(335)
        right_card.setMaximumWidth(370)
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

        lbl_prev = QLabel("VISTA PREVIA EN VIVO — COMANDERA 80 MM")
        lbl_prev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_prev.setStyleSheet(
            f"font-size: 11px; font-weight: 900; color: {COLOR_BROWN}; letter-spacing: 1px; border: none;"
        )
        rl.addWidget(lbl_prev)

        self.preview_tabs = QTabWidget()
        self.preview_ticket = QTextBrowser()
        self.preview_comanda = QTextBrowser()
        for browser in (self.preview_ticket, self.preview_comanda):
            browser.setStyleSheet(f"""
                QTextBrowser {{
                    background: #FFFFFF;
                    border: 1px solid {COLOR_BORDER};
                    border-radius: 8px;
                }}
            """)

        self.preview_tabs.addTab(self.preview_comanda, "Comanda Cocina")
        self.preview_tabs.addTab(self.preview_ticket, "Ticket Cliente")
        rl.addWidget(self.preview_tabs, stretch=1)

        root.addWidget(right_card, stretch=2)

        # Actualizar preview en vivo al escribir o cambiar íconos
        self.edit_nombre_local.textChanged.connect(self.actualizar_preview)
        self.edit_header.textChanged.connect(self.actualizar_preview)
        self.edit_pie.textChanged.connect(self.actualizar_preview)
        self.chk_mostrar_iconos.toggled.connect(self._on_toggle_iconos)
        self.combo_ico_header.currentIndexChanged.connect(self.actualizar_preview)
        self.combo_ico_item.currentIndexChanged.connect(self.actualizar_preview)
        self.combo_ico_pie.currentIndexChanged.connect(self.actualizar_preview)

        self.recargar()

    # ------------------------------------------------------------------
    def _crear_combo_iconos(self, opciones):
        cb = QComboBox()
        cb.setIconSize(QSize(24, 24))
        for key, label in opciones:
            p = get_icon_path(key) if key else ""
            if p:
                cb.addItem(QIcon(p), label, key)
            else:
                cb.addItem(label, key)
        return cb

    def _seleccionar_combo_por_valor(self, cb: QComboBox, valor: str):
        idx = cb.findData(valor)
        if idx >= 0:
            cb.setCurrentIndex(idx)

    def _on_toggle_iconos(self, checked: bool):
        self.combo_ico_header.setEnabled(checked)
        self.combo_ico_item.setEnabled(checked)
        self.combo_ico_pie.setEnabled(checked)
        self.actualizar_preview()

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
            "mostrar_iconos_comanda": "1",
            "icono_comanda_header": DEFAULT_ICON_HEADER,
            "icono_comanda_item": DEFAULT_ICON_ITEM,
            "icono_ticket_pie": DEFAULT_ICON_PIE,
        }
        widgets = (
            self.edit_nombre_local, self.edit_header, self.edit_pie,
            self.chk_mostrar_iconos, self.combo_ico_header,
            self.combo_ico_item, self.combo_ico_pie,
        )
        for w in widgets:
            w.blockSignals(True)

        vals = {}
        for key, default in defaults.items():
            row = cur.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            vals[key] = row["value"] if row is not None and row["value"] is not None else default

        self.edit_nombre_local.setText(vals["nombre_local"])
        self.edit_header.setPlainText(vals["texto_ticket_header"])
        self.edit_pie.setPlainText(vals["texto_ticket_pie"])

        mostrar = str(vals["mostrar_iconos_comanda"]).strip().lower() not in ("0", "false", "no")
        self.chk_mostrar_iconos.setChecked(mostrar)
        self.combo_ico_header.setEnabled(mostrar)
        self.combo_ico_item.setEnabled(mostrar)
        self.combo_ico_pie.setEnabled(mostrar)

        self._seleccionar_combo_por_valor(self.combo_ico_header, vals["icono_comanda_header"])
        self._seleccionar_combo_por_valor(self.combo_ico_item, vals["icono_comanda_item"])
        self._seleccionar_combo_por_valor(self.combo_ico_pie, vals["icono_ticket_pie"])

        for w in widgets:
            w.blockSignals(False)
        conn.close()

    def actualizar_preview(self):
        conn = get_connection()
        row = conn.execute("SELECT value FROM settings WHERE key='logo_bytes'").fetchone()
        conn.close()
        logo_b64 = cargar_logo_base64(row["value"] if row else None)

        pedido_demo = {
            "customer_name": "Cliente de ejemplo",
            "llamador": "14",
            "turno_nombre": "Turno Noche",
            "km_delivery": 2.5,
            "costo_delivery": 2000,
            "subtotal": 18000,
            "total": 20000,
            "medio_pago": "Transferencia",
            "observaciones": "Tocar timbre 2B, llevar servilletas",
            "items": [
                {
                    "nombre": "CHIMUELO",
                    "opcion_proteina": "Carne",
                    "qty": 1,
                    "line_total": 15500,
                    "excluded_ingredient_names": ["Choclo"],
                    "added_ingredient_names": ["Guacamole"],
                    "side_nombre": "Papas",
                    "extras": [{"nombre": "Pileta de cheddar"}],
                    "nota_cocina": "Bien doradito",
                },
                {
                    "nombre": "Pepsi",
                    "qty": 1,
                    "line_total": 2500,
                },
            ],
        }

        mostrar = self.chk_mostrar_iconos.isChecked()
        ico_header = self.combo_ico_header.currentData() or ""
        ico_item = self.combo_ico_item.currentData() or ""
        ico_pie = self.combo_ico_pie.currentData() or ""
        nombre_local = self.edit_nombre_local.text().strip() or APP_NAME

        html_ticket = construir_html_ticket_cliente(
            pedido=pedido_demo,
            order_number=42,
            nombre_local=nombre_local,
            texto_header=self.edit_header.toPlainText().strip() or "GULALA - BURRITOS Y COMBOS",
            texto_pie=self.edit_pie.toPlainText().strip() or "¡Gracias por tu compra!",
            logo_b64=logo_b64,
            logo_width=64,
            mostrar_iconos=mostrar,
            icono_item=ico_item,
            icono_pie=ico_pie,
        )
        self.preview_ticket.setHtml(html_ticket)

        html_comanda = construir_html_comanda_cocina(
            pedido=pedido_demo,
            order_number=42,
            nombre_local=nombre_local,
            mostrar_iconos=mostrar,
            icono_header=ico_header,
            icono_item=ico_item,
            icono_pie=ico_pie,
        )
        self.preview_comanda.setHtml(html_comanda)

    def _guardar(self):
        datos = {
            "nombre_local": self.edit_nombre_local.text().strip() or APP_NAME,
            "texto_ticket_header": self.edit_header.toPlainText().strip() or "GULALA - BURRITOS Y COMBOS",
            "texto_ticket_pie": self.edit_pie.toPlainText().strip() or "¡Gracias por tu compra!",
            "mostrar_iconos_comanda": "1" if self.chk_mostrar_iconos.isChecked() else "0",
            "icono_comanda_header": self.combo_ico_header.currentData() or "",
            "icono_comanda_item": self.combo_ico_item.currentData() or "",
            "icono_ticket_pie": self.combo_ico_pie.currentData() or "",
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
        QMessageBox.information(
            self,
            "Guardado",
            "Configuración de ticket y comanda guardada correctamente.",
        )
