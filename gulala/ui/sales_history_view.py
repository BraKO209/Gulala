from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFrame,
    QLineEdit, QComboBox, QMessageBox, QDateEdit,
)
from PyQt6.QtCore import Qt, QDate

from database.connection import get_connection
from config import (
    COLOR_ORANGE, COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER,
    COLOR_BROWN, COLOR_BROWN_MUTED, format_money,
)


class SalesHistoryView(QWidget):
    """Vista HISTORIAL DE VENTAS: listado de órdenes con filtros y actualización automática."""

    def __init__(self):
        super().__init__()
        self._ultima_fecha_hoy = QDate.currentDate()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        head = QHBoxLayout()
        title = QLabel("HISTORIAL DE VENTAS")
        title.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN};")

        self.lbl_auto = QLabel("● Actualización automática")
        self.lbl_auto.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {COLOR_ORANGE}; background: {COLOR_CREAM}; "
            f"padding: 3px 10px; border-radius: 10px;"
        )

        self.lbl_count = QLabel("0 órdenes")
        self.lbl_count.setStyleSheet(
            f"font-size: 12px; font-weight: 700; color: {COLOR_BROWN_MUTED};"
        )

        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.lbl_auto)
        head.addStretch()
        head.addWidget(self.lbl_count)
        layout.addLayout(head)

        # ---------- Filtros (sin botón Refrescar manual) ----------
        filtros_frame = QFrame()
        filtros_frame.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
            }}
        """)
        filtros = QGridLayout(filtros_frame)
        filtros.setContentsMargins(14, 10, 14, 10)
        filtros.setHorizontalSpacing(10)
        filtros.setVerticalSpacing(8)

        def _lbl(texto):
            l = QLabel(texto)
            l.setStyleSheet(
                f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN}; border: none; background: transparent;"
            )
            return l

        self.edit_buscar = QLineEdit()
        self.edit_buscar.setPlaceholderText("Buscar por cliente, comanda o DNI...")
        self.edit_buscar.setMinimumWidth(160)
        self.edit_buscar.textChanged.connect(self._cargar_ordenes)

        self.combo_medio = QComboBox()
        self.combo_medio.addItems(["Todos los medios", "Efectivo", "Tarjeta", "Transferencia"])
        self.combo_medio.setMinimumWidth(165)
        self.combo_medio.currentIndexChanged.connect(self._cargar_ordenes)

        self.combo_tipo = QComboBox()
        self.combo_tipo.addItems(["Todos", "Mostrador", "Delivery"])
        self.combo_tipo.setMinimumWidth(110)
        self.combo_tipo.currentIndexChanged.connect(self._cargar_ordenes)

        self.date_desde = QDateEdit()
        self.date_desde.setCalendarPopup(True)
        self.date_desde.setDate(QDate.currentDate().addDays(-30))
        self.date_desde.setDisplayFormat("dd/MM/yyyy")
        self.date_desde.setMinimumWidth(110)
        self.date_desde.dateChanged.connect(self._cargar_ordenes)

        self.date_hasta = QDateEdit()
        self.date_hasta.setCalendarPopup(True)
        self.date_hasta.setDate(QDate.currentDate())
        self.date_hasta.setDisplayFormat("dd/MM/yyyy")
        self.date_hasta.setMinimumWidth(110)
        self.date_hasta.dateChanged.connect(self._cargar_ordenes)

        # Fila 0
        filtros.addWidget(_lbl("Buscar:"), 0, 0)
        filtros.addWidget(self.edit_buscar, 0, 1, 1, 3)
        filtros.addWidget(_lbl("Medio:"), 0, 4)
        filtros.addWidget(self.combo_medio, 0, 5)
        filtros.addWidget(_lbl("Tipo:"), 0, 6)
        filtros.addWidget(self.combo_tipo, 0, 7)
        # Fila 1
        filtros.addWidget(_lbl("Desde:"), 1, 0)
        filtros.addWidget(self.date_desde, 1, 1)
        filtros.addWidget(_lbl("Hasta:"), 1, 2)
        filtros.addWidget(self.date_hasta, 1, 3)

        lbl_tip = QLabel("Doble clic en una fila para ver el detalle completo")
        lbl_tip.setStyleSheet(
            f"font-size: 11px; font-style: italic; color: {COLOR_BROWN_MUTED}; border: none; background: transparent;"
        )
        filtros.addWidget(lbl_tip, 1, 4, 1, 4, Qt.AlignmentFlag.AlignRight)

        filtros.setColumnStretch(1, 2)
        filtros.setColumnStretch(3, 2)
        filtros.setColumnStretch(5, 1)
        filtros.setColumnStretch(7, 1)

        layout.addWidget(filtros_frame)

        # ---------- Tabla de órdenes ----------
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Comanda", "Fecha", "Cliente", "DNI", "Medio de pago",
            "Tipo", "Subtotal", "Delivery", "Total"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setMinimumSectionSize(76)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._ver_detalle)
        layout.addWidget(self.table)

        # ---------- Total del período ----------
        total_bar = QFrame()
        total_bar.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_BROWN};
                border-radius: 10px;
            }}
        """)
        tb_lay = QHBoxLayout(total_bar)
        tb_lay.setContentsMargins(16, 10, 16, 10)
        lbl_t_txt = QLabel("TOTAL DEL PERÍODO")
        lbl_t_txt.setStyleSheet(
            f"font-size: 12px; font-weight: 800; color: {COLOR_CREAM}; letter-spacing: 1px; border: none;"
        )
        self.lbl_total_periodo = QLabel("$0")
        self.lbl_total_periodo.setStyleSheet(
            "font-size: 18px; font-weight: 900; color: #F8A91F; border: none;"
        )
        tb_lay.addWidget(lbl_t_txt)
        tb_lay.addStretch()
        tb_lay.addWidget(self.lbl_total_periodo)
        layout.addWidget(total_bar)

        self._cargar_ordenes()

    # ------------------------------------------------------------------
    def recargar(self):
        """Recarga el historial automáticamente, avanzando 'Hasta' si cambió el día."""
        hoy = QDate.currentDate()
        if hoy != self._ultima_fecha_hoy:
            if self.date_hasta.date() == self._ultima_fecha_hoy:
                self.date_hasta.blockSignals(True)
                self.date_hasta.setDate(hoy)
                self.date_hasta.blockSignals(False)
            self._ultima_fecha_hoy = hoy
        self._cargar_ordenes()

    def _cargar_ordenes(self):
        conn = get_connection()
        cur = conn.cursor()

        query = """
            SELECT o.id, o.numero, o.fecha, o.creado_en, o.customer_id,
                   o.customer_name, c.dni AS customer_dni,
                   o.medio_pago, o.km_delivery, o.costo_delivery,
                   o.subtotal, o.total, o.observaciones
            FROM orders o
            LEFT JOIN customers c ON c.id = o.customer_id
            WHERE o.estado = 'pagada'
        """
        params = []

        busqueda = self.edit_buscar.text().strip()
        if busqueda:
            query += (
                " AND (COALESCE(o.customer_name, '') LIKE ?"
                " OR CAST(o.numero AS TEXT) LIKE ?"
                " OR COALESCE(c.dni, '') LIKE ?)"
            )
            params.extend([f"%{busqueda}%", f"%{busqueda}%", f"%{busqueda}%"])

        medio = self.combo_medio.currentText()
        if medio != "Todos los medios":
            query += " AND o.medio_pago = ?"
            params.append(medio)

        tipo = self.combo_tipo.currentText()
        if tipo == "Delivery":
            query += " AND o.km_delivery > 0"
        elif tipo == "Mostrador":
            query += " AND (o.km_delivery IS NULL OR o.km_delivery = 0)"

        desde = self.date_desde.date().toString("yyyy-MM-dd")
        hasta = self.date_hasta.date().toString("yyyy-MM-dd")
        query += " AND o.fecha BETWEEN ? AND ?"
        params.extend([desde, hasta])

        query += " ORDER BY o.id DESC"

        ordenes = cur.execute(query, params).fetchall()
        conn.close()

        self.table.setRowCount(len(ordenes))
        total_general = 0

        for i, o in enumerate(ordenes):
            item_num = QTableWidgetItem(f"#{int(o['numero']):04d}")
            item_num.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_num.setData(Qt.ItemDataRole.UserRole, o["id"])
            self.table.setItem(i, 0, item_num)

            hora = ""
            if o["creado_en"] and len(o["creado_en"]) >= 16:
                hora = " " + o["creado_en"][11:16]
            self.table.setItem(i, 1, QTableWidgetItem(f"{o['fecha'] or ''}{hora}"))
            self.table.setItem(i, 2, QTableWidgetItem(o["customer_name"] or "Consumidor final"))
            self.table.setItem(i, 3, QTableWidgetItem(o["customer_dni"] or "—"))
            self.table.setItem(i, 4, QTableWidgetItem(o["medio_pago"] or "Efectivo"))

            tipo_txt = "Delivery" if (o["km_delivery"] or 0) > 0 else "Mostrador"
            item_tipo = QTableWidgetItem(tipo_txt)
            item_tipo.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 5, item_tipo)

            item_sub = QTableWidgetItem(format_money(o["subtotal"] or 0))
            item_sub.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 6, item_sub)

            item_del = QTableWidgetItem(format_money(o["costo_delivery"] or 0))
            item_del.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 7, item_del)

            item_tot = QTableWidgetItem(format_money(o["total"] or 0))
            item_tot.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 8, item_tot)

            total_general += o["total"] or 0

        self.lbl_count.setText(f"{len(ordenes)} {'orden' if len(ordenes) == 1 else 'órdenes'}")
        self.lbl_total_periodo.setText(format_money(total_general))

        self.table.resizeColumnsToContents()
        for col, min_w in ((0, 76), (1, 132), (3, 92), (4, 108), (5, 90), (6, 86), (7, 78), (8, 88)):
            if self.table.columnWidth(col) < min_w:
                self.table.setColumnWidth(col, min_w)

    # ------------------------------------------------------------------
    def _ver_detalle(self, index):
        row = index.row()
        item_num = self.table.item(row, 0)
        order_id = item_num.data(Qt.ItemDataRole.UserRole) if item_num else None
        if not order_id:
            return

        conn = get_connection()
        cur = conn.cursor()
        o = cur.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        items = cur.execute(
            """
            SELECT oi.nombre_snapshot, oi.qty, oi.total_linea,
                   oi.opcion_proteina, oi.nota_cocina
            FROM order_items oi WHERE oi.order_id=?
            """,
            (order_id,),
        ).fetchall()
        conn.close()

        if not o:
            return

        detalle = (
            f"Comanda #{int(o['numero']):04d}\n"
            f"Fecha: {o['fecha']} {o['creado_en'][11:16] if o['creado_en'] and len(o['creado_en']) >= 16 else ''}\n"
            f"Cliente: {o['customer_name'] or 'Consumidor final'}\n"
            f"Medio de pago: {o['medio_pago'] or 'Efectivo'}\n"
            f"Delivery: {o['km_delivery'] or 0} km ({format_money(o['costo_delivery'] or 0)})\n"
            f"Observaciones: {o['observaciones'] or '—'}\n\n"
            f"ÍTEMS:\n"
        )
        for it in items:
            detalle += f"• {it['nombre_snapshot']} x{it['qty']} = {format_money(it['total_linea'])}\n"
            if it["opcion_proteina"]:
                detalle += f"      ({it['opcion_proteina']})\n"
            if it["nota_cocina"]:
                detalle += f"      Nota: {it['nota_cocina']}\n"

        detalle += f"\nTOTAL: {format_money(o['total'] or 0)}"

        msg = QMessageBox(self)
        msg.setWindowTitle(f"Detalle Comanda #{int(o['numero']):04d}")
        msg.setText(detalle)
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg.exec()
