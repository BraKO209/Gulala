import os

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFrame,
    QLineEdit, QComboBox, QMessageBox, QPushButton, QTabWidget, QDialog,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import (
    get_connection,
    eliminar_ordenes_por_id,
    limpiar_historial_ventas,
    obtener_turno_actual,
    verificar_y_archivar_turnos_vencidos,
    cerrar_turno_actual_manual,
)
from config import (
    SHIFTS_ARCHIVE_DIR,
    COLOR_ORANGE, COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER,
    COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_DANGER_OUTLINE_QSS, BTN_ICON_DEL_QSS, BTN_SECONDARY_QSS, BTN_ACCENT_QSS,
    format_money,
)
from ui.settings_data import pedir_contrasena_jefe
from ui.cash_closure_dialog import CashClosureDialog


class ShiftOrdersDialog(QDialog):
    """Muestra todas las comandas pertenecientes a un turno guardado en archivo."""

    def __init__(self, parent, closure_row: dict):
        super().__init__(parent)
        self.closure = closure_row
        self.setWindowTitle(
            f"Turno guardado — {closure_row['turno_nombre']} ({closure_row['fecha_turno']})"
        )
        self.resize(860, 520)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        hdr = QLabel(
            f"{closure_row['turno_nombre']} ({closure_row['turno_horario'] or '—'})  •  "
            f"Fecha: {closure_row['fecha_turno']}  •  "
            f"Cerrado: {closure_row['cerrado_en']}  •  "
            f"Total: {format_money(closure_row['total_general'] or 0)}"
        )
        hdr.setWordWrap(True)
        hdr.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {COLOR_BROWN};")
        lay.addWidget(hdr)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Comanda", "Llamador", "Fecha / Hora", "Cliente", "Medio", "Tipo", "Delivery", "Total"
        ])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._ver_detalle_orden)
        lay.addWidget(self.table, stretch=1)

        tip = QLabel("Doble clic en una comanda para ver el detalle completo de ítems.")
        tip.setStyleSheet(f"font-size: 11px; font-style: italic; color: {COLOR_BROWN_MUTED};")
        lay.addWidget(tip)

        self._cargar()

    def _cargar(self):
        conn = get_connection()
        rows = conn.execute(
            """
            SELECT id, numero, llamador, fecha, creado_en, customer_name,
                   medio_pago, km_delivery, costo_delivery, total
            FROM orders
            WHERE shift_key = ? AND estado = 'pagada'
            ORDER BY numero ASC, id ASC
            """,
            (self.closure["shift_key"],),
        ).fetchall()
        conn.close()

        self.table.setRowCount(len(rows))
        for i, o in enumerate(rows):
            it_num = QTableWidgetItem(f"#{int(o['numero']):04d}")
            it_num.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_num.setData(Qt.ItemDataRole.UserRole, o["id"])
            self.table.setItem(i, 0, it_num)

            it_ll = QTableWidgetItem(f"N° {o['llamador']}" if (o["llamador"] or "").strip() else "—")
            it_ll.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 1, it_ll)

            hora = o["creado_en"][11:16] if o["creado_en"] and len(o["creado_en"]) >= 16 else ""
            self.table.setItem(i, 2, QTableWidgetItem(f"{o['fecha'] or ''} {hora}".strip()))
            self.table.setItem(i, 3, QTableWidgetItem(o["customer_name"] or "Consumidor final"))
            self.table.setItem(i, 4, QTableWidgetItem(o["medio_pago"] or "Efectivo"))

            tipo = "Delivery" if (o["km_delivery"] or 0) > 0 else "Mostrador"
            it_t = QTableWidgetItem(tipo)
            it_t.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 5, it_t)

            it_d = QTableWidgetItem(format_money(o["costo_delivery"] or 0))
            it_d.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 6, it_d)

            it_tot = QTableWidgetItem(format_money(o["total"] or 0))
            it_tot.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 7, it_tot)

        self.table.resizeColumnsToContents()

    def _ver_detalle_orden(self, index):
        item_num = self.table.item(index.row(), 0)
        order_id = item_num.data(Qt.ItemDataRole.UserRole) if item_num else None
        if order_id:
            mostrar_detalle_orden(self, int(order_id))


def mostrar_detalle_orden(parent, order_id: int):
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

    llamador_str = f"N° {o['llamador']}" if (o["llamador"] or "").strip() else "—"
    turno_str = o["turno_nombre"] or "—"
    mp_str = o["medio_pago"] or "Efectivo"
    if mp_str == "Efectivo/Transferencia":
        mp_str += (
            f" (Ef: {format_money(o['monto_efectivo'] or 0)} | "
            f"Transf: {format_money(o['monto_transferencia'] or 0)})"
        )
    detalle = (
        f"Comanda #{int(o['numero']):04d}\n"
        f"Turno: {turno_str} ({o['turno_horario'] or ''})\n"
        f"Llamador: {llamador_str}\n"
        f"Fecha: {o['fecha']} {o['creado_en'][11:16] if o['creado_en'] and len(o['creado_en']) >= 16 else ''}\n"
        f"Cliente: {o['customer_name'] or 'Consumidor final'}\n"
        f"Medio de pago: {mp_str}\n"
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

    msg = QMessageBox(parent)
    msg.setWindowTitle(f"Detalle Comanda #{int(o['numero']):04d}")
    msg.setText(detalle)
    msg.setStandardButtons(QMessageBox.StandardButton.Ok)
    msg.exec()


class SalesHistoryView(QWidget):
    """
    Vista HISTORIAL DE VENTAS:
    - Pestaña 1: Turno actual en curso (se reinicia y archiva automáticamente al cambiar de turno)
    - Pestaña 2: Turnos guardados automáticamente (con resumen, detalle completo y CSV)
    """

    historial_modificado = pyqtSignal()

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel("HISTORIAL DE VENTAS POR TURNO")
        title.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN};")

        self.lbl_auto = QLabel("● Guardado y reinicio automático por turno")
        self.lbl_auto.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {COLOR_ORANGE}; background: {COLOR_CREAM}; "
            f"padding: 3px 10px; border-radius: 10px;"
        )

        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.lbl_auto)
        head.addStretch()
        layout.addLayout(head)

        self.tabs = QTabWidget()
        self.tab_actual = self._construir_tab_actual()
        self.tab_guardados = self._construir_tab_guardados()
        self.tabs.addTab(self.tab_actual, "Turno actual (en curso)")
        self.tabs.addTab(self.tab_guardados, "Turnos guardados (archivo automático)")
        layout.addWidget(self.tabs, stretch=1)

        self.recargar()

    # ------------------------------------------------------------------
    def _construir_tab_actual(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        # Barra de turno activo + acciones
        bar = QFrame()
        bar.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM};
                border: 1.5px solid {COLOR_ORANGE};
                border-radius: 10px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(12, 8, 12, 8)
        b_lay.setSpacing(8)

        self.lbl_turno_info = QLabel("Turno activo")
        self.lbl_turno_info.setStyleSheet(f"font-size: 13px; font-weight: 900; color: {COLOR_BROWN};")

        self.lbl_count = QLabel("0 órdenes")
        self.lbl_count.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLOR_BROWN_MUTED};")

        self.btn_cierre_caja = QPushButton("🧾  Cierre de Caja")
        self.btn_cierre_caja.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cierre_caja.setStyleSheet(BTN_PRIMARY_QSS)
        self.btn_cierre_caja.clicked.connect(self._abrir_cierre_caja_actual)

        self.btn_cerrar_turno = QPushButton("Cerrar y guardar turno")
        self.btn_cerrar_turno.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cerrar_turno.setStyleSheet(BTN_ACCENT_QSS)
        self.btn_cerrar_turno.clicked.connect(self._cerrar_turno_manual)

        self.btn_eliminar_sel = QPushButton("Eliminar seleccionadas")
        self.btn_eliminar_sel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_eliminar_sel.setStyleSheet(BTN_DANGER_OUTLINE_QSS)
        self.btn_eliminar_sel.setEnabled(False)
        self.btn_eliminar_sel.clicked.connect(self._eliminar_seleccionadas)

        self.btn_vaciar_todo = QPushButton("Vaciar historial")
        self.btn_vaciar_todo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_vaciar_todo.setStyleSheet(BTN_DANGER_OUTLINE_QSS)
        self.btn_vaciar_todo.clicked.connect(self._vaciar_historial_completo)

        b_lay.addWidget(self.lbl_turno_info)
        b_lay.addSpacing(8)
        b_lay.addWidget(self.lbl_count)
        b_lay.addStretch()
        b_lay.addWidget(self.btn_cierre_caja)
        b_lay.addWidget(self.btn_cerrar_turno)
        b_lay.addWidget(self.btn_eliminar_sel)
        b_lay.addWidget(self.btn_vaciar_todo)
        lay.addWidget(bar)

        # Filtros del turno actual
        filtros_frame = QFrame()
        filtros_frame.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
            }}
        """)
        filtros = QGridLayout(filtros_frame)
        filtros.setContentsMargins(12, 8, 12, 8)
        filtros.setHorizontalSpacing(10)

        def _lbl(texto):
            l = QLabel(texto)
            l.setStyleSheet(
                f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN}; border: none; background: transparent;"
            )
            return l

        self.edit_buscar = QLineEdit()
        self.edit_buscar.setPlaceholderText("Buscar por cliente, comanda, llamador o DNI...")
        self.edit_buscar.textChanged.connect(self._cargar_ordenes_turno_actual)

        self.combo_medio = QComboBox()
        self.combo_medio.addItems([
            "Todos los medios", "Efectivo", "Tarjeta", "Transferencia", "Efectivo/Transferencia"
        ])
        self.combo_medio.currentIndexChanged.connect(self._cargar_ordenes_turno_actual)

        self.combo_tipo = QComboBox()
        self.combo_tipo.addItems(["Todos", "Mostrador", "Delivery"])
        self.combo_tipo.currentIndexChanged.connect(self._cargar_ordenes_turno_actual)

        filtros.addWidget(_lbl("Buscar:"), 0, 0)
        filtros.addWidget(self.edit_buscar, 0, 1)
        filtros.addWidget(_lbl("Medio:"), 0, 2)
        filtros.addWidget(self.combo_medio, 0, 3)
        filtros.addWidget(_lbl("Tipo:"), 0, 4)
        filtros.addWidget(self.combo_tipo, 0, 5)
        filtros.setColumnStretch(1, 3)
        filtros.setColumnStretch(3, 1)
        filtros.setColumnStretch(5, 1)
        lay.addWidget(filtros_frame)

        # Tabla de órdenes del turno actual (con columna Llamador y Borrar)
        self.table = QTableWidget()
        self.table.setColumnCount(11)
        self.table.setHorizontalHeaderLabels([
            "Comanda", "Llamador", "Fecha / Hora", "Cliente", "DNI",
            "Medio de pago", "Tipo", "Subtotal", "Delivery", "Total", "Borrar"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setMinimumSectionSize(60)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(self._ver_detalle)
        self.table.itemSelectionChanged.connect(self._actualizar_estado_seleccion)
        lay.addWidget(self.table, stretch=1)

        # Total del turno actual
        total_bar = QFrame()
        total_bar.setStyleSheet(f"QFrame {{ background: {COLOR_BROWN}; border-radius: 10px; }}")
        tb_lay = QHBoxLayout(total_bar)
        tb_lay.setContentsMargins(16, 10, 16, 10)
        lbl_t_txt = QLabel("TOTAL DEL TURNO ACTUAL")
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
        lay.addWidget(total_bar)

        return w

    # ------------------------------------------------------------------
    def _construir_tab_guardados(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        top = QHBoxLayout()
        info = QLabel(
            "Cada vez que termina un turno configurado por horario (o se cierra manualmente), "
            "su resumen y todas sus comandas quedan archivados aquí y en archivos CSV."
        )
        info.setWordWrap(True)
        info.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")

        btn_cierre_g = QPushButton("🧾  Cierre de Caja")
        btn_cierre_g.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cierre_g.setStyleSheet(BTN_PRIMARY_QSS)
        btn_cierre_g.clicked.connect(self._abrir_cierre_caja_guardado)

        btn_ver = QPushButton("Ver comandas del turno")
        btn_ver.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ver.setStyleSheet(BTN_ACCENT_QSS)
        btn_ver.clicked.connect(self._abrir_turno_guardado_seleccionado)

        btn_carpeta = QPushButton("Abrir carpeta CSV")
        btn_carpeta.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_carpeta.setStyleSheet(BTN_SECONDARY_QSS)
        btn_carpeta.clicked.connect(self._abrir_carpeta_turnos)

        top.addWidget(info, stretch=1)
        top.addWidget(btn_cierre_g)
        top.addWidget(btn_ver)
        top.addWidget(btn_carpeta)
        lay.addLayout(top)

        self.table_turnos = QTableWidget()
        self.table_turnos.setColumnCount(10)
        self.table_turnos.setHorizontalHeaderLabels([
            "Fecha", "Turno", "Horario", "Cerrado el", "Ventas",
            "Efectivo", "Tarjeta", "Transferencia", "Delivery", "Total"
        ])
        hh = self.table_turnos.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_turnos.verticalHeader().setVisible(False)
        self.table_turnos.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_turnos.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_turnos.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_turnos.setAlternatingRowColors(True)
        self.table_turnos.doubleClicked.connect(self._abrir_turno_guardado_seleccionado)
        lay.addWidget(self.table_turnos, stretch=1)

        self._turnos_guardados_cache = []
        return w

    # ------------------------------------------------------------------
    def recargar(self):
        try:
            verificar_y_archivar_turnos_vencidos()
        except Exception:
            pass
        self._cargar_ordenes_turno_actual()
        self._cargar_turnos_guardados()

    def _cargar_ordenes_turno_actual(self):
        turno = obtener_turno_actual()
        self.lbl_turno_info.setText(f"Turno activo: {turno['nombre']} ({turno['horario']})")

        conn = get_connection()
        cur = conn.cursor()

        query = """
            SELECT o.id, o.numero, o.llamador, o.fecha, o.creado_en, o.customer_id,
                   o.customer_name, c.dni AS customer_dni,
                   o.medio_pago, o.km_delivery, o.costo_delivery,
                   o.subtotal, o.total, o.observaciones
            FROM orders o
            LEFT JOIN customers c ON c.id = o.customer_id
            WHERE o.estado = 'pagada' AND o.shift_key = ?
        """
        params = [turno["shift_key"]]

        busqueda = self.edit_buscar.text().strip()
        if busqueda:
            query += (
                " AND (COALESCE(o.customer_name, '') LIKE ?"
                " OR CAST(o.numero AS TEXT) LIKE ?"
                " OR COALESCE(o.llamador, '') LIKE ?"
                " OR COALESCE(c.dni, '') LIKE ?)"
            )
            params.extend([f"%{busqueda}%", f"%{busqueda}%", f"%{busqueda}%", f"%{busqueda}%"])

        medio = self.combo_medio.currentText()
        if medio != "Todos los medios":
            query += " AND o.medio_pago = ?"
            params.append(medio)

        tipo = self.combo_tipo.currentText()
        if tipo == "Delivery":
            query += " AND o.km_delivery > 0"
        elif tipo == "Mostrador":
            query += " AND (o.km_delivery IS NULL OR o.km_delivery = 0)"

        query += " ORDER BY o.id DESC"

        ordenes = cur.execute(query, params).fetchall()
        conn.close()

        self.table.setRowCount(len(ordenes))
        total_general = 0

        for i, o in enumerate(ordenes):
            num_fmt = f"#{int(o['numero']):04d}"
            item_num = QTableWidgetItem(num_fmt)
            item_num.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_num.setData(Qt.ItemDataRole.UserRole, o["id"])
            self.table.setItem(i, 0, item_num)

            llam_val = (o["llamador"] or "").strip()
            item_llam = QTableWidgetItem(f"N° {llam_val}" if llam_val else "—")
            item_llam.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 1, item_llam)

            hora = ""
            if o["creado_en"] and len(o["creado_en"]) >= 16:
                hora = " " + o["creado_en"][11:16]
            self.table.setItem(i, 2, QTableWidgetItem(f"{o['fecha'] or ''}{hora}"))
            self.table.setItem(i, 3, QTableWidgetItem(o["customer_name"] or "Consumidor final"))
            self.table.setItem(i, 4, QTableWidgetItem(o["customer_dni"] or "—"))
            self.table.setItem(i, 5, QTableWidgetItem(o["medio_pago"] or "Efectivo"))

            tipo_txt = "Delivery" if (o["km_delivery"] or 0) > 0 else "Mostrador"
            item_tipo = QTableWidgetItem(tipo_txt)
            item_tipo.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 6, item_tipo)

            item_sub = QTableWidgetItem(format_money(o["subtotal"] or 0))
            item_sub.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 7, item_sub)

            item_del = QTableWidgetItem(format_money(o["costo_delivery"] or 0))
            item_del.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 8, item_del)

            item_tot = QTableWidgetItem(format_money(o["total"] or 0))
            item_tot.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 9, item_tot)

            btn_del = QPushButton("🗑")
            btn_del.setToolTip(f"Eliminar comanda {num_fmt}")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setStyleSheet(BTN_ICON_DEL_QSS)
            btn_del.setFixedSize(34, 26)
            oid = o["id"]
            btn_del.clicked.connect(lambda _chk=False, order_id=oid, n=num_fmt: self._eliminar_una_orden(order_id, n))

            cell_box = QWidget()
            cell_box.setStyleSheet("background: transparent;")
            c_lay = QHBoxLayout(cell_box)
            c_lay.setContentsMargins(4, 2, 4, 2)
            c_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c_lay.addWidget(btn_del)
            self.table.setCellWidget(i, 10, cell_box)

            total_general += o["total"] or 0

        self.lbl_count.setText(f"{len(ordenes)} {'orden' if len(ordenes) == 1 else 'órdenes'}")
        self.lbl_total_periodo.setText(format_money(total_general))

        self.table.resizeColumnsToContents()
        for col, min_w in ((0, 74), (1, 76), (2, 128), (4, 86), (5, 102), (6, 86), (7, 82), (8, 76), (9, 86), (10, 62)):
            if self.table.columnWidth(col) < min_w:
                self.table.setColumnWidth(col, min_w)

        self._actualizar_estado_seleccion()

    def _cargar_turnos_guardados(self):
        conn = get_connection()
        rows = conn.execute(
            "SELECT * FROM shift_closures ORDER BY id DESC"
        ).fetchall()
        conn.close()

        self._turnos_guardados_cache = [dict(r) for r in rows]
        self.table_turnos.setRowCount(len(self._turnos_guardados_cache))

        for i, sc in enumerate(self._turnos_guardados_cache):
            it_f = QTableWidgetItem(sc["fecha_turno"] or "")
            it_f.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_turnos.setItem(i, 0, it_f)

            self.table_turnos.setItem(i, 1, QTableWidgetItem(sc["turno_nombre"] or ""))

            it_h = QTableWidgetItem(sc["turno_horario"] or "—")
            it_h.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_turnos.setItem(i, 2, it_h)

            it_c = QTableWidgetItem(sc["cerrado_en"] or "")
            it_c.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_turnos.setItem(i, 3, it_c)

            it_v = QTableWidgetItem(str(sc["cantidad_ordenes"] or 0))
            it_v.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_turnos.setItem(i, 4, it_v)

            for col, key in (
                (5, "total_efectivo"),
                (6, "total_tarjeta"),
                (7, "total_transferencia"),
                (8, "total_delivery"),
                (9, "total_general"),
            ):
                it_m = QTableWidgetItem(format_money(sc[key] or 0))
                it_m.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table_turnos.setItem(i, col, it_m)

        self.table_turnos.resizeColumnsToContents()

    # ------------------------------------------------------------------
    def _abrir_cierre_caja_actual(self):
        turno = obtener_turno_actual()
        dlg = CashClosureDialog(
            self,
            shift_key=turno["shift_key"],
            turno_nombre=turno["nombre"],
            turno_horario=turno["horario"],
            fecha_turno=turno["fecha_turno"],
            es_turno_actual=True,
        )
        dlg.turno_cerrado.connect(self._on_cierre_desde_dialogo)
        dlg.exec()

    def _abrir_cierre_caja_guardado(self):
        row = self.table_turnos.currentRow()
        if row < 0 or row >= len(self._turnos_guardados_cache):
            QMessageBox.information(
                self, "Seleccionar turno",
                "Seleccioná un turno guardado de la tabla para abrir su Cierre de Caja.",
            )
            return
        sc = self._turnos_guardados_cache[row]
        dlg = CashClosureDialog(
            self,
            shift_key=sc["shift_key"],
            turno_nombre=sc["turno_nombre"],
            turno_horario=sc.get("turno_horario") or "",
            fecha_turno=sc.get("fecha_turno") or "",
            es_turno_actual=False,
        )
        dlg.exec()

    def _on_cierre_desde_dialogo(self):
        self.recargar()
        self.historial_modificado.emit()

    def _abrir_turno_guardado_seleccionado(self):
        row = self.table_turnos.currentRow()
        if row < 0 or row >= len(self._turnos_guardados_cache):
            QMessageBox.information(self, "Seleccionar turno", "Seleccioná un turno guardado para ver sus comandas.")
            return
        dlg = ShiftOrdersDialog(self, self._turnos_guardados_cache[row])
        dlg.exec()

    def _abrir_carpeta_turnos(self):
        os.makedirs(SHIFTS_ARCHIVE_DIR, exist_ok=True)
        try:
            os.startfile(SHIFTS_ARCHIVE_DIR)
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"No se pudo abrir la carpeta:\n{exc}")

    def _cerrar_turno_manual(self):
        turno = obtener_turno_actual()
        resp = QMessageBox.question(
            self,
            "Cerrar y guardar turno",
            f"¿Querés cerrar y guardar ahora el turno «{turno['nombre']}»?\n\n"
            "• Todas las ventas actuales quedarán archivadas en «Turnos guardados» y en un archivo CSV.\n"
            "• El turno actual se reiniciará en 0 ventas y la próxima comanda será #0001.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            res = cerrar_turno_actual_manual()
            self.recargar()
            self.historial_modificado.emit()
            if res:
                QMessageBox.information(
                    self,
                    "Turno guardado",
                    f"Se archivó el turno «{res['turno_nombre']}» con {res['cantidad_ordenes']} ventas "
                    f"por {format_money(res['total_general'])}.\nEl nuevo turno ya comenzó en #0001.",
                )
            else:
                QMessageBox.information(
                    self,
                    "Turno reiniciado",
                    "No había ventas registradas en el turno actual. El contador quedó listo en #0001.",
                )
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo cerrar el turno:\n{exc}")

    # ------------------------------------------------------------------
    def _obtener_ordenes_seleccionadas(self):
        filas = sorted({idx.row() for idx in self.table.selectionModel().selectedRows()})
        resultado = []
        for row in filas:
            item_num = self.table.item(row, 0)
            if item_num:
                oid = item_num.data(Qt.ItemDataRole.UserRole)
                if oid is not None:
                    resultado.append((int(oid), item_num.text()))
        return resultado

    def _actualizar_estado_seleccion(self):
        sel = self._obtener_ordenes_seleccionadas()
        n = len(sel)
        self.btn_eliminar_sel.setEnabled(n > 0)
        self.btn_eliminar_sel.setText(
            f"Eliminar seleccionadas ({n})" if n > 0 else "Eliminar seleccionadas"
        )

    def _eliminar_una_orden(self, order_id: int, num_fmt: str):
        if not pedir_contrasena_jefe(
            self, f"Ingresá la contraseña de administrador para eliminar la comanda {num_fmt}:"
        ):
            return

        resp = QMessageBox.question(
            self,
            "Eliminar comanda",
            f"¿Seguro que querés eliminar la comanda {num_fmt} del historial?\n\n"
            "• También se descontarán los puntos sumados por esta venta (si tenía cliente).\n"
            "• Antes de borrar, se guardará un respaldo preventivo automático.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            eliminar_ordenes_por_id([order_id], descontar_puntos=True)
            self.recargar()
            self.historial_modificado.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Error al eliminar", f"No se pudo eliminar la comanda:\n{exc}")

    def _eliminar_seleccionadas(self):
        sel = self._obtener_ordenes_seleccionadas()
        if not sel:
            return

        etiqueta = sel[0][1] if len(sel) == 1 else f"{len(sel)} comandas"
        if not pedir_contrasena_jefe(
            self, f"Ingresá la contraseña de administrador para eliminar {etiqueta}:"
        ):
            return

        lista_nums = ", ".join(n for _, n in sel[:8])
        if len(sel) > 8:
            lista_nums += f" y {len(sel) - 8} más"

        resp = QMessageBox.question(
            self,
            "Eliminar comandas seleccionadas",
            f"¿Seguro que querés eliminar {etiqueta} del historial?\n"
            f"({lista_nums})\n\n"
            "• También se descontarán los puntos sumados por esas ventas.\n"
            "• Antes de borrar, se guardará un respaldo preventivo automático.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        try:
            eliminadas = eliminar_ordenes_por_id([oid for oid, _ in sel], descontar_puntos=True)
            self.recargar()
            self.historial_modificado.emit()
            QMessageBox.information(
                self,
                "Eliminación completada",
                f"Se eliminaron {eliminadas} {'comanda' if eliminadas == 1 else 'comandas'} del historial.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al eliminar", f"No se pudieron eliminar las comandas:\n{exc}")

    def _vaciar_historial_completo(self):
        if not pedir_contrasena_jefe(
            self, "Ingresá la contraseña de administrador para vaciar el historial:"
        ):
            return

        box = QMessageBox(self)
        box.setWindowTitle("Vaciar historial completo")
        box.setText("Elegí qué querés vaciar:")
        box.setInformativeText(
            "Tus productos, ingredientes, precios, tarifas de delivery, turnos configurados, logo y ajustes "
            "se conservan intactos. Antes de borrar se crea un respaldo preventivo automático."
        )
        btn_solo_ventas = box.addButton("Solo historial de ventas y turnos", QMessageBox.ButtonRole.AcceptRole)
        btn_ventas_clientes = box.addButton("Ventas, turnos y clientes", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()

        clicked = box.clickedButton()
        if clicked not in (btn_solo_ventas, btn_ventas_clientes):
            return

        incluir_clientes = clicked == btn_ventas_clientes
        try:
            limpiar_historial_ventas(incluir_clientes=incluir_clientes)
            self.recargar()
            self.historial_modificado.emit()
            QMessageBox.information(
                self,
                "Historial vaciado",
                "El historial se vació correctamente y la próxima comanda comenzará en #0001.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al vaciar", f"No se pudo vaciar el historial:\n{exc}")

    def _ver_detalle(self, index):
        row = index.row()
        item_num = self.table.item(row, 0)
        order_id = item_num.data(Qt.ItemDataRole.UserRole) if item_num else None
        if order_id:
            mostrar_detalle_orden(self, int(order_id))
