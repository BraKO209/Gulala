from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QTextBrowser, QTabWidget, QMessageBox, QWidget,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import (
    obtener_datos_cierre_caja,
    cerrar_turno_actual_manual,
)
from config import (
    COLOR_ORANGE, COLOR_YELLOW, COLOR_YELLOW_SOFT, COLOR_CREAM, COLOR_CREAM_LIGHT,
    COLOR_BORDER, COLOR_BORDER_STRONG, COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ACCENT_QSS,
    format_money,
)
from ui.ticket_printer import TicketPrinter


class CashClosureDialog(QDialog):
    """
    Ventana CIERRE DE CAJA:
    - Muestra todo lo vendido en el turno y la sumatoria total.
    - Permite separar/filtrar entre Todo junto, Efectivo y Transferencia (desglosando pagos mixtos).
    - Incluye vista previa en vivo e impresión del ticket resumido «CIERRE DE CAJA» (80 mm).
    """

    turno_cerrado = pyqtSignal()

    def __init__(
        self,
        parent,
        shift_key: str,
        turno_nombre: str = "",
        turno_horario: str = "",
        fecha_turno: str = "",
        es_turno_actual: bool = True,
    ):
        super().__init__(parent)
        self.shift_key = shift_key
        self.es_turno_actual = es_turno_actual
        self._filtro_pago = "todos"  # todos | efectivo | transferencia

        self.datos = obtener_datos_cierre_caja(
            shift_key=shift_key,
            turno_nombre=turno_nombre,
            turno_horario=turno_horario,
            fecha_turno=fecha_turno,
        )

        self.setWindowTitle(
            f"Cierre de Caja — {self.datos['turno_nombre']} ({self.datos['fecha_turno']})"
        )
        self.resize(1120, 680)
        self.setMinimumSize(900, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # ---------- Encabezado ----------
        hdr = QHBoxLayout()
        lbl_t = QLabel("CIERRE DE CAJA")
        lbl_t.setStyleSheet(f"font-size: 20px; font-weight: 900; color: {COLOR_BROWN};")
        lbl_sub = QLabel(
            f"{self.datos['turno_nombre']} ({self.datos['turno_horario'] or '—'})  •  "
            f"Fecha: {self.datos['fecha_turno']}"
        )
        lbl_sub.setStyleSheet(
            f"font-size: 12px; font-weight: 700; color: {COLOR_ORANGE}; background: {COLOR_CREAM}; "
            f"padding: 4px 12px; border-radius: 10px;"
        )
        hdr.addWidget(lbl_t)
        hdr.addSpacing(10)
        hdr.addWidget(lbl_sub)
        hdr.addStretch()
        root.addLayout(hdr)

        # ---------- Tarjetas resumen (Total + Efectivo + Transferencia + Ventas) ----------
        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        cards_row.addWidget(
            self._crear_kpi_card(
                "TOTAL GENERAL",
                format_money(self.datos["total_general"]),
                f"{self.datos['cantidad_ordenes']} ventas • {self.datos['unidades_totales']} uds.",
                bg=COLOR_BROWN, fg="#FFFFFF", accent=COLOR_YELLOW,
            ),
            stretch=1,
        )
        cards_row.addWidget(
            self._crear_kpi_card(
                "EFECTIVO",
                format_money(self.datos["total_efectivo"]),
                f"{self.datos['cant_efectivo']} ef. + {self.datos['cant_mixtas']} mixta(s)",
                bg="#FFFFFF", fg=COLOR_BROWN, accent=COLOR_ORANGE,
            ),
            stretch=1,
        )
        cards_row.addWidget(
            self._crear_kpi_card(
                "TRANSFERENCIA",
                format_money(self.datos["total_transferencia"]),
                f"{self.datos['cant_transferencia']} transf. + {self.datos['cant_mixtas']} mixta(s)",
                bg="#FFFFFF", fg=COLOR_BROWN, accent=COLOR_ORANGE,
            ),
            stretch=1,
        )
        extra_sub = (
            f"Tarjeta: {format_money(self.datos['total_tarjeta'])}"
            if self.datos["total_tarjeta"] > 0
            else "Sin cobros con tarjeta"
        )
        cards_row.addWidget(
            self._crear_kpi_card(
                "DELIVERY COBRADO",
                format_money(self.datos["total_delivery"]),
                extra_sub,
                bg=COLOR_CREAM_LIGHT, fg=COLOR_BROWN, accent=COLOR_BROWN,
            ),
            stretch=1,
        )
        root.addLayout(cards_row)

        # ---------- Cuerpo: Izquierda (tablas + filtro) | Derecha (ticket 80 mm) ----------
        body = QHBoxLayout()
        body.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(10)

        # Botones de separación Todo / Efectivo / Transferencia
        sep_bar = QHBoxLayout()
        sep_bar.setSpacing(8)
        lbl_ver = QLabel("Separar vista:")
        lbl_ver.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN};")
        sep_bar.addWidget(lbl_ver)

        self._btns_filtro = {}
        for key, texto in (
            ("todos", "Todo junto"),
            ("efectivo", "Solo Efectivo"),
            ("transferencia", "Solo Transferencia"),
        ):
            b = QPushButton(texto)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setCheckable(True)
            b.clicked.connect(lambda _c=False, k=key: self._cambiar_filtro(k))
            sep_bar.addWidget(b)
            self._btns_filtro[key] = b

        sep_bar.addStretch()
        self.lbl_subtotal_filtro = QLabel("")
        self.lbl_subtotal_filtro.setStyleSheet(
            f"font-size: 13px; font-weight: 900; color: {COLOR_ORANGE};"
        )
        sep_bar.addWidget(self.lbl_subtotal_filtro)
        left.addLayout(sep_bar)

        # Sub-pestañas: Detalle de ventas y Resumen por producto
        self.inner_tabs = QTabWidget()

        self.table_ventas = QTableWidget()
        self.table_ventas.setColumnCount(7)
        self.table_ventas.setHorizontalHeaderLabels([
            "Comanda", "Hora", "Cliente", "Medio", "Efectivo", "Transferencia", "Total"
        ])
        hh = self.table_ventas.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table_ventas.verticalHeader().setVisible(False)
        self.table_ventas.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_ventas.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_ventas.setAlternatingRowColors(True)

        self.table_productos = QTableWidget()
        self.table_productos.setColumnCount(3)
        self.table_productos.setHorizontalHeaderLabels(["Producto vendido", "Unidades", "Importe total"])
        hh2 = self.table_productos.horizontalHeader()
        hh2.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh2.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh2.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_productos.verticalHeader().setVisible(False)
        self.table_productos.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_productos.setAlternatingRowColors(True)

        self.inner_tabs.addTab(self.table_ventas, "Detalle de ventas")
        self.inner_tabs.addTab(self.table_productos, "Resumen por producto")
        left.addWidget(self.inner_tabs, stretch=1)

        body.addLayout(left, stretch=3)

        # ---------- Derecha: Vista previa ticket Cierre de Caja (80 mm) ----------
        right_card = QFrame()
        right_card.setMinimumWidth(330)
        right_card.setMaximumWidth(365)
        right_card.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1.5px solid {COLOR_BORDER_STRONG};
                border-radius: 12px;
            }}
        """)
        rl = QVBoxLayout(right_card)
        rl.setContentsMargins(10, 10, 10, 10)
        rl.setSpacing(6)

        lbl_prev = QLabel("TICKET CIERRE DE CAJA (80 MM)")
        lbl_prev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_prev.setStyleSheet(
            f"font-size: 11px; font-weight: 900; color: {COLOR_BROWN}; letter-spacing: 0.8px; border: none;"
        )
        rl.addWidget(lbl_prev)

        self.preview_ticket = QTextBrowser()
        self.preview_ticket.setStyleSheet(f"""
            QTextBrowser {{
                background: #FFFFFF;
                border: 1px solid {COLOR_BORDER};
                border-radius: 8px;
            }}
        """)
        rl.addWidget(self.preview_ticket, stretch=1)
        body.addWidget(right_card, stretch=2)

        root.addLayout(body, stretch=1)

        # ---------- Botones inferiores ----------
        foot = QHBoxLayout()
        foot.setSpacing(10)

        btn_imprimir = QPushButton("🖨  Imprimir ticket Cierre de Caja (80 mm)")
        btn_imprimir.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_imprimir.setStyleSheet(BTN_PRIMARY_QSS)
        btn_imprimir.clicked.connect(self._imprimir_ticket)
        foot.addWidget(btn_imprimir)

        if self.es_turno_actual:
            btn_cerrar_y_imprimir = QPushButton("🔒  Imprimir y cerrar turno")
            btn_cerrar_y_imprimir.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_cerrar_y_imprimir.setStyleSheet(BTN_ACCENT_QSS)
            btn_cerrar_y_imprimir.clicked.connect(self._imprimir_y_cerrar_turno)
            foot.addWidget(btn_cerrar_y_imprimir)

        foot.addStretch()

        btn_salir = QPushButton("Cerrar")
        btn_salir.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_salir.setStyleSheet(BTN_SECONDARY_QSS)
        btn_salir.clicked.connect(self.accept)
        foot.addWidget(btn_salir)

        root.addLayout(foot)

        self._poblar_productos()
        self._actualizar_preview_ticket()
        self._cambiar_filtro("todos")

    # ------------------------------------------------------------------
    def _crear_kpi_card(self, titulo, valor, subtitulo, bg, fg, accent) -> QFrame:
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {bg};
                border: 1.5px solid {COLOR_BORDER_STRONG};
                border-radius: 10px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(2)

        l1 = QLabel(titulo)
        l1.setStyleSheet(f"font-size: 10.5px; font-weight: 800; color: {fg}; letter-spacing: 0.6px;")
        l2 = QLabel(valor)
        l2.setStyleSheet(f"font-size: 19px; font-weight: 900; color: {accent};")
        l3 = QLabel(subtitulo)
        l3.setStyleSheet(
            f"font-size: 10.5px; font-weight: 600; color: {COLOR_CREAM if bg == COLOR_BROWN else COLOR_BROWN_MUTED};"
        )
        lay.addWidget(l1)
        lay.addWidget(l2)
        lay.addWidget(l3)
        return card

    def _cambiar_filtro(self, clave: str):
        self._filtro_pago = clave
        for k, b in self._btns_filtro.items():
            activo = k == clave
            b.setChecked(activo)
            if activo:
                b.setStyleSheet(BTN_PRIMARY_QSS)
            else:
                b.setStyleSheet(BTN_SECONDARY_QSS)
        self._poblar_ventas()

    def _poblar_ventas(self):
        ordenes = self.datos["ordenes"]
        filtradas = []
        suma_vista = 0

        for o in ordenes:
            ef = int(o["monto_efectivo_calc"] or 0)
            tr = int(o["monto_transferencia_calc"] or 0)
            tot = int(o["total"] or 0)

            if self._filtro_pago == "efectivo":
                if ef <= 0:
                    continue
                suma_vista += ef
            elif self._filtro_pago == "transferencia":
                if tr <= 0:
                    continue
                suma_vista += tr
            else:
                suma_vista += tot
            filtradas.append(o)

        self.table_ventas.setRowCount(len(filtradas))
        for i, o in enumerate(filtradas):
            it_n = QTableWidgetItem(f"#{int(o['numero']):04d}")
            it_n.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_ventas.setItem(i, 0, it_n)

            hora = o["creado_en"][11:16] if o["creado_en"] and len(o["creado_en"]) >= 16 else ""
            it_h = QTableWidgetItem(hora)
            it_h.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_ventas.setItem(i, 1, it_h)

            self.table_ventas.setItem(i, 2, QTableWidgetItem(o["customer_name"] or "Consumidor final"))
            self.table_ventas.setItem(i, 3, QTableWidgetItem(o["medio_pago"] or "Efectivo"))

            for col, val in (
                (4, o["monto_efectivo_calc"]),
                (5, o["monto_transferencia_calc"]),
                (6, o["total"]),
            ):
                it_m = QTableWidgetItem(format_money(val) if val else "—")
                it_m.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table_ventas.setItem(i, col, it_m)

        self.table_ventas.resizeColumnsToContents()
        etiqueta = {
            "todos": "Sumatoria total",
            "efectivo": "Total en Efectivo",
            "transferencia": "Total en Transferencia",
        }[self._filtro_pago]
        self.lbl_subtotal_filtro.setText(f"{etiqueta}: {format_money(suma_vista)}")

    def _poblar_productos(self):
        prods = self.datos["productos"]
        self.table_productos.setRowCount(len(prods))
        for i, p in enumerate(prods):
            self.table_productos.setItem(i, 0, QTableWidgetItem(p["nombre"]))
            it_u = QTableWidgetItem(str(int(p["unidades"] or 0)))
            it_u.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_productos.setItem(i, 1, it_u)
            it_m = QTableWidgetItem(format_money(p["total_monto"] or 0))
            it_m.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table_productos.setItem(i, 2, it_m)

    def _actualizar_preview_ticket(self):
        printer = TicketPrinter(self)
        self.preview_ticket.setHtml(printer.html_cierre_caja(self.datos))

    def _imprimir_ticket(self):
        printer = TicketPrinter(self)
        try:
            printer.imprimir_cierre_caja(self.datos)
        except Exception as exc:
            QMessageBox.warning(self, "Impresión", f"No se pudo imprimir el cierre de caja:\n{exc}")

    def _imprimir_y_cerrar_turno(self):
        resp = QMessageBox.question(
            self,
            "Imprimir y cerrar turno",
            f"¿Querés imprimir el ticket de Cierre de Caja y cerrar ahora el turno «{self.datos['turno_nombre']}»?\n\n"
            "• El turno quedará archivado en «Turnos guardados» y CSV.\n"
            "• La próxima venta comenzará un turno nuevo en #0001.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        self._imprimir_ticket()
        try:
            cerrar_turno_actual_manual()
            self.turno_cerrado.emit()
            QMessageBox.information(
                self,
                "Cierre de caja completado",
                "El turno se cerró y guardó correctamente. El próximo turno iniciará en #0001.",
            )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo cerrar el turno:\n{exc}")
