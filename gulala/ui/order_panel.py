import os
from datetime import date

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QFrame, QLineEdit,
    QComboBox, QMessageBox,
)
from PyQt6.QtCore import Qt, pyqtSignal, QByteArray
from PyQt6.QtGui import QKeySequence, QPixmap, QIntValidator

from database.connection import (
    get_connection,
    obtener_proximo_numero_comanda,
    obtener_max_km_delivery,
)
from ui.customer_select_dialog import CustomerSelectDialog
from config import (
    LOGO_PATH, MAX_DELIVERY_KM,
    COLOR_ORANGE, COLOR_ORANGE_HOVER, COLOR_YELLOW, COLOR_YELLOW_SOFT,
    COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_BROWN, COLOR_BROWN_MUTED, COLOR_PELIGRO, COLOR_PELIGRO_SOFT,
    format_money,
)


class OrderPanel(QWidget):
    """
    Panel lateral derecho: vista previa del ticket del cliente.
    Se actualiza automáticamente ante cambios de clientes, tarifas y ventas.
    """

    cobrar_solicitado = pyqtSignal(dict)
    clientes_modificados = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(290)
        self.setMaximumWidth(390)
        self.setObjectName("OrderPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#OrderPanel {{
                background: {COLOR_CREAM_LIGHT};
                border-left: 2px solid {COLOR_BORDER};
            }}
        """)

        self.items = []
        self.customer_id = None
        self.customer_name = "Consumidor final"
        self.km = 0.0
        self.costo_delivery = 0
        self.medio_pago = "Efectivo"
        self._bloqueo_cobro = False
        self._editando_split = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(9)

        # ---------- Encabezado tipo ticket con mini logo ----------
        top_card = QFrame()
        top_card.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_BROWN};
                border-radius: 10px;
                border-bottom: 3px solid {COLOR_YELLOW};
            }}
        """)
        top_lay = QHBoxLayout(top_card)
        top_lay.setContentsMargins(10, 8, 10, 8)
        top_lay.setSpacing(8)

        self.mini_logo = QLabel()
        self.mini_logo.setFixedSize(32, 32)
        self.mini_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mini_logo.setStyleSheet("background: #FFFFFF; border-radius: 6px; padding: 2px; border: none;")
        self._cargar_mini_logo()

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        lbl_ticket = QLabel("TICKET ACTUAL")
        lbl_ticket.setStyleSheet(
            f"font-size: 14px; font-weight: 900; color: {COLOR_YELLOW}; letter-spacing: 1px; background: transparent; border: none;"
        )
        lbl_sub = QLabel("Vista previa de venta")
        lbl_sub.setStyleSheet(
            f"font-size: 10px; font-weight: 600; color: {COLOR_CREAM}; background: transparent; border: none;"
        )
        title_col.addWidget(lbl_ticket)
        title_col.addWidget(lbl_sub)

        self.lbl_ticket_num = QLabel("#0001")
        self.lbl_ticket_num.setStyleSheet(f"""
            QLabel {{
                background: {COLOR_ORANGE};
                color: #FFFFFF;
                font-size: 13px;
                font-weight: 900;
                padding: 4px 8px;
                border-radius: 6px;
                border: none;
            }}
        """)

        top_lay.addWidget(self.mini_logo)
        top_lay.addLayout(title_col)
        top_lay.addStretch()
        top_lay.addWidget(self.lbl_ticket_num)
        layout.addWidget(top_card)

        # ---------- Cliente (seleccionar + quitar rápido) ----------
        cli_row = QHBoxLayout()
        cli_row.setSpacing(6)
        self.btn_cliente = QPushButton("👤  Consumidor final")
        self.btn_cliente.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cliente.setToolTip("Asociar un cliente registrado (por DNI o nombre)")
        self.btn_cliente.setStyleSheet(f"""
            QPushButton {{
                background: {COLOR_ORANGE};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 9px 12px;
                font-size: 13px;
                font-weight: 700;
                text-align: left;
            }}
            QPushButton:hover {{ background: {COLOR_ORANGE_HOVER}; }}
        """)
        self.btn_cliente.clicked.connect(self._seleccionar_cliente)

        self.btn_quitar_cliente = QPushButton("✕")
        self.btn_quitar_cliente.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_quitar_cliente.setFixedSize(36, 36)
        self.btn_quitar_cliente.setToolTip("Volver a Consumidor final")
        self.btn_quitar_cliente.setStyleSheet(f"""
            QPushButton {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
                border: 1px solid {COLOR_BORDER_STRONG};
                border-radius: 8px;
                font-size: 13px;
                font-weight: 900;
            }}
            QPushButton:hover {{ background: {COLOR_PELIGRO_SOFT}; color: {COLOR_PELIGRO}; border-color: {COLOR_PELIGRO}; }}
        """)
        self.btn_quitar_cliente.clicked.connect(self._limpiar_cliente)
        self.btn_quitar_cliente.setVisible(False)

        cli_row.addWidget(self.btn_cliente, stretch=1)
        cli_row.addWidget(self.btn_quitar_cliente)
        layout.addLayout(cli_row)

        # ---------- Lista de ítems ----------
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Ítem", "Cant.", "Importe"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setWordWrap(True)
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background: #FFFFFF;
                border: 1.5px dashed {COLOR_BORDER_STRONG};
                border-radius: 10px;
                font-size: 12px;
                color: {COLOR_BROWN};
                gridline-color: {COLOR_CREAM};
            }}
            QTableWidget::item {{ padding: 4px 5px; }}
            QHeaderView::section {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
                font-weight: 800;
                font-size: 11px;
                border: none;
                border-bottom: 1.5px solid {COLOR_BORDER_STRONG};
                padding: 5px;
            }}
        """)
        layout.addWidget(self.table, stretch=1)

        btn_quitar = QPushButton("🗑  Quitar ítem seleccionado")
        btn_quitar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_quitar.setStyleSheet(f"""
            QPushButton {{
                background: #FFFFFF;
                border: 1px solid #FCA5A5;
                color: {COLOR_PELIGRO};
                border-radius: 7px;
                padding: 5px 8px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {COLOR_PELIGRO_SOFT}; border-color: {COLOR_PELIGRO}; }}
        """)
        btn_quitar.clicked.connect(self._quitar_item)
        layout.addWidget(btn_quitar)

        # ---------- Llamador y Delivery compactos ----------
        llam_frame = QFrame()
        llam_frame.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1.5px solid {COLOR_BORDER}; border-radius: 8px; }}"
        )
        llam_lay = QHBoxLayout(llam_frame)
        llam_lay.setContentsMargins(10, 5, 10, 5)
        llam_lay.setSpacing(6)

        lbl_llam = QLabel("🔔 Llamador:")
        lbl_llam.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN}; border: none;")

        self.edit_llamador = QLineEdit()
        self.edit_llamador.setPlaceholderText("N°")
        self.edit_llamador.setFixedWidth(68)
        self.edit_llamador.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.edit_llamador.setValidator(QIntValidator(1, 9999, self))
        self.edit_llamador.setToolTip("Número de llamador / avisador entregado al cliente")

        self.edit_observaciones = QLineEdit()
        self.edit_observaciones.setPlaceholderText("Obs. de la comanda (opcional)")

        llam_lay.addWidget(lbl_llam)
        llam_lay.addWidget(self.edit_llamador)
        llam_lay.addWidget(self.edit_observaciones, stretch=1)
        layout.addWidget(llam_frame)

        # ---------- Delivery compacto ----------
        del_frame = QFrame()
        del_frame.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1.5px solid {COLOR_BORDER}; border-radius: 8px; }}"
        )
        del_lay = QHBoxLayout(del_frame)
        del_lay.setContentsMargins(10, 6, 10, 6)
        del_lay.setSpacing(6)

        lbl_del = QLabel("🚚 Delivery:")
        lbl_del.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLOR_BROWN}; border: none;")

        self.edit_km = QLineEdit()
        self.edit_km.setPlaceholderText("km")
        self.edit_km.setFixedWidth(54)
        self.edit_km.textChanged.connect(self._calcular_delivery)

        lbl_arrow = QLabel("→")
        lbl_arrow.setStyleSheet(f"color: {COLOR_BROWN_MUTED}; font-weight: 800; border: none;")

        self.lbl_costo_delivery = QLabel("$0")
        self.lbl_costo_delivery.setStyleSheet(
            f"font-size: 12px; font-weight: 900; color: {COLOR_ORANGE}; border: none;"
        )

        del_lay.addWidget(lbl_del)
        del_lay.addWidget(self.edit_km)
        del_lay.addWidget(lbl_arrow)
        del_lay.addWidget(self.lbl_costo_delivery)
        del_lay.addStretch()
        layout.addWidget(del_frame)

        self.lbl_advertencia_km = QLabel("")
        self.lbl_advertencia_km.setStyleSheet(
            f"color: {COLOR_PELIGRO}; font-size: 11px; font-weight: 700;"
        )
        self.lbl_advertencia_km.setWordWrap(True)
        self.lbl_advertencia_km.setVisible(False)
        layout.addWidget(self.lbl_advertencia_km)

        # ---------- Medio de pago ----------
        pago_row = QHBoxLayout()
        lbl_pago = QLabel("Pago:")
        lbl_pago.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN};")
        self.combo_pago = QComboBox()
        self.combo_pago.addItems(["Efectivo", "Tarjeta", "Transferencia", "Efectivo/Transferencia"])
        self.combo_pago.currentTextChanged.connect(self._set_medio_pago)
        pago_row.addWidget(lbl_pago)
        pago_row.addWidget(self.combo_pago, stretch=1)
        layout.addLayout(pago_row)

        # ---------- Desglose pago mixto (Efectivo / Transferencia) ----------
        self.split_frame = QFrame()
        self.split_frame.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 1.5px solid {COLOR_ORANGE};
                border-radius: 8px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        sp_lay = QVBoxLayout(self.split_frame)
        sp_lay.setContentsMargins(9, 6, 9, 6)
        sp_lay.setSpacing(5)

        sp_inputs = QHBoxLayout()
        sp_inputs.setSpacing(6)

        lbl_ef = QLabel("Ef. $:")
        lbl_ef.setStyleSheet(f"font-size: 11.5px; font-weight: 800; color: {COLOR_BROWN};")
        self.edit_monto_efectivo = QLineEdit()
        self.edit_monto_efectivo.setPlaceholderText("0")
        self.edit_monto_efectivo.setValidator(QIntValidator(0, 99999999, self))
        self.edit_monto_efectivo.textEdited.connect(self._on_edit_efectivo)

        lbl_tr = QLabel("Transf. $:")
        lbl_tr.setStyleSheet(f"font-size: 11.5px; font-weight: 800; color: {COLOR_BROWN};")
        self.edit_monto_transferencia = QLineEdit()
        self.edit_monto_transferencia.setPlaceholderText("0")
        self.edit_monto_transferencia.setValidator(QIntValidator(0, 99999999, self))
        self.edit_monto_transferencia.textEdited.connect(self._on_edit_transferencia)

        sp_inputs.addWidget(lbl_ef)
        sp_inputs.addWidget(self.edit_monto_efectivo, stretch=1)
        sp_inputs.addWidget(lbl_tr)
        sp_inputs.addWidget(self.edit_monto_transferencia, stretch=1)
        sp_lay.addLayout(sp_inputs)

        self.lbl_split_estado = QLabel("Ingresá cuánto abona en efectivo y cuánto por transferencia")
        self.lbl_split_estado.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {COLOR_BROWN_MUTED};")
        self.lbl_split_estado.setWordWrap(True)
        sp_lay.addWidget(self.lbl_split_estado)

        self.split_frame.setVisible(False)
        layout.addWidget(self.split_frame)

        # ---------- Totales ----------
        frame_totales = QFrame()
        frame_totales.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 1.5px solid {COLOR_BORDER_STRONG};
                border-radius: 10px;
            }}
        """)
        tot_layout = QVBoxLayout(frame_totales)
        tot_layout.setContentsMargins(12, 9, 12, 9)
        tot_layout.setSpacing(4)

        self.lbl_subtotal = self._fila_total("Subtotal", "$0")
        self.lbl_delivery_row = self._fila_total("Delivery", "$0")

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {COLOR_CREAM}; border: none;")

        self.lbl_total = self._fila_total("TOTAL", "$0", grande=True)

        tot_layout.addLayout(self.lbl_subtotal)
        tot_layout.addLayout(self.lbl_delivery_row)
        tot_layout.addWidget(sep)
        tot_layout.addLayout(self.lbl_total)
        layout.addWidget(frame_totales)

        # ---------- Botón cobrar (F12) ----------
        self.btn_cobrar = QPushButton("COBRAR / PAGAR  (F12)")
        self.btn_cobrar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cobrar.setFixedHeight(48)
        self.btn_cobrar.setShortcut(QKeySequence("F12"))
        self.btn_cobrar.setToolTip("Cobrar el pedido y emitir tickets (F12)")
        self.btn_cobrar.setStyleSheet(f"""
            QPushButton {{
                background: {COLOR_ORANGE};
                color: #FFFFFF;
                font-weight: 900;
                font-size: 14px;
                border-radius: 10px;
                border-bottom: 3px solid {COLOR_BROWN};
                letter-spacing: 0.8px;
            }}
            QPushButton:hover {{ background: {COLOR_ORANGE_HOVER}; }}
            QPushButton:disabled {{ background: {COLOR_BORDER}; color: {COLOR_BROWN_MUTED}; border-bottom: none; }}
        """)
        self.btn_cobrar.clicked.connect(self._cobrar)
        layout.addWidget(self.btn_cobrar)

        self._actualizar_numero_ticket()
        self._actualizar_tabla()

    # ------------------------------------------------------------------
    def _cargar_mini_logo(self):
        pixmap = None
        if os.path.exists(LOGO_PATH):
            pixmap = QPixmap(LOGO_PATH)
        else:
            try:
                conn = get_connection()
                row = conn.execute("SELECT value FROM settings WHERE key='logo_bytes'").fetchone()
                conn.close()
                if row and row["value"]:
                    pixmap = QPixmap()
                    pixmap.loadFromData(QByteArray.fromHex(row["value"].encode()))
            except Exception:
                pass
        if pixmap and not pixmap.isNull():
            self.mini_logo.setPixmap(
                pixmap.scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
            self.mini_logo.setText("")
        else:
            self.mini_logo.setPixmap(QPixmap())
            self.mini_logo.setText("🌯")

    # ------------------------------------------------------------------
    def _fila_total(self, etiqueta, valor, grande=False):
        h = QHBoxLayout()
        l1 = QLabel(etiqueta)
        l1.setStyleSheet(
            f"font-size: {'14px' if grande else '12px'}; font-weight: {'900' if grande else '700'}; "
            f"color: {COLOR_BROWN}; border: none; background: transparent;"
        )
        l2 = QLabel(valor)
        l2.setStyleSheet(
            f"font-size: {'20px' if grande else '13px'}; font-weight: 900; "
            f"color: {COLOR_ORANGE if grande else COLOR_BROWN}; border: none; background: transparent;"
        )
        h.addWidget(l1)
        h.addStretch()
        h.addWidget(l2)
        return h

    def _actualizar_numero_ticket(self):
        num = obtener_proximo_numero_comanda()
        self.lbl_ticket_num.setText(f"#{num:04d}")

    def refrescar_datos(self):
        """
        Actualiza automáticamente el panel de venta:
        - Mini logo
        - Próximo número de comanda
        - Nombre y puntos vigentes del cliente seleccionado (o reinicia si fue borrado)
        - Costo de delivery según las tarifas actuales
        """
        self._cargar_mini_logo()
        self._actualizar_numero_ticket()

        if self.customer_id is not None:
            conn = get_connection()
            c = conn.execute(
                "SELECT id, nombre, dni, puntos_acumulados FROM customers WHERE id=?",
                (self.customer_id,),
            ).fetchone()
            conn.close()
            if c:
                self.customer_name = c["nombre"]
                suf = f"({c['puntos_acumulados'] or 0} pts)" if (c["dni"] or "").strip() else "(sin DNI)"
                self.btn_cliente.setText(f"👤  {c['nombre']}  {suf}")
                self.btn_quitar_cliente.setVisible(True)
            else:
                self._limpiar_cliente()

        if self.edit_km.text().strip():
            self._calcular_delivery()
        else:
            self._actualizar_totales(self._subtotal_actual())

    # ------------------------------------------------------------------
    def agregar_item(self, item_dict):
        self.items.append(item_dict)
        self._actualizar_tabla()

    def _actualizar_tabla(self):
        self.table.setRowCount(len(self.items))
        subtotal = 0
        for i, it in enumerate(self.items):
            nombre = it["nombre"]
            if it["opcion_proteina"]:
                nombre += f" ({it['opcion_proteina']})"
            if it["excluded_ingredient_names"]:
                nombre += "\n  Sin: " + ", ".join(it["excluded_ingredient_names"])
            if it["side_nombre"]:
                nombre += f"\n  + {it['side_nombre']}"
            if it["drink_nombre"]:
                nombre += f"\n  + {it['drink_nombre']}"
            for ex in it.get("extras", []):
                nombre += f"\n  + {ex['nombre']}"
            if it.get("nota_cocina"):
                nombre += f"\n  Nota: {it['nota_cocina']}"

            self.table.setItem(i, 0, QTableWidgetItem(nombre))
            qty_item = QTableWidgetItem(str(it["qty"]))
            qty_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 1, qty_item)
            tot_item = QTableWidgetItem(format_money(it["line_total"]))
            tot_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 2, tot_item)
            subtotal += it["line_total"]

        self.table.resizeRowsToContents()
        self._actualizar_totales(subtotal)

    def _actualizar_totales(self, subtotal):
        total = subtotal + self.costo_delivery
        self.lbl_subtotal.itemAt(2).widget().setText(format_money(subtotal))
        self.lbl_delivery_row.itemAt(2).widget().setText(format_money(self.costo_delivery))
        self.lbl_total.itemAt(2).widget().setText(format_money(total))
        if self.medio_pago == "Efectivo/Transferencia":
            self._recalcular_split_por_total(total)

    # ------------------------------------------------------------------
    def _quitar_item(self):
        row = self.table.currentRow()
        if row < 0:
            return
        del self.items[row]
        self._actualizar_tabla()

    def _limpiar_cliente(self):
        self.customer_id = None
        self.customer_name = "Consumidor final"
        self.btn_cliente.setText("👤  Consumidor final")
        self.btn_quitar_cliente.setVisible(False)

    def _seleccionar_cliente(self):
        dlg = CustomerSelectDialog(self)
        dlg.cliente_creado.connect(self.clientes_modificados.emit)
        if dlg.exec():
            conn = get_connection()
            c = conn.execute(
                "SELECT id, nombre, dni, puntos_acumulados FROM customers WHERE id=?",
                (dlg.selected_id,),
            ).fetchone()
            conn.close()
            if c:
                self.customer_id = c["id"]
                self.customer_name = c["nombre"]
                suf = f"({c['puntos_acumulados'] or 0} pts)" if (c["dni"] or "").strip() else "(sin DNI)"
                self.btn_cliente.setText(f"👤  {c['nombre']}  {suf}")
                self.btn_quitar_cliente.setVisible(True)

    def _calcular_delivery(self):
        texto = self.edit_km.text().strip()
        self.lbl_advertencia_km.setText("")
        self.lbl_advertencia_km.setVisible(False)
        if not texto:
            self.km = 0.0
            self.costo_delivery = 0
            self.lbl_costo_delivery.setText("$0")
            self._actualizar_totales(self._subtotal_actual())
            return
        try:
            km = float(texto.replace(",", "."))
        except ValueError:
            self.lbl_advertencia_km.setText("Kilómetros inválidos.")
            self.lbl_advertencia_km.setVisible(True)
            self.costo_delivery = 0
            self.lbl_costo_delivery.setText("$0")
            self._actualizar_totales(self._subtotal_actual())
            return

        max_km = obtener_max_km_delivery(MAX_DELIVERY_KM)
        if km > max_km:
            self.lbl_advertencia_km.setText(
                f"Máximo {max_km:g} km según tus tramos. No se efectúan deliveries."
            )
            self.lbl_advertencia_km.setVisible(True)
            self.km = km
            self.costo_delivery = 0
            self.lbl_costo_delivery.setText("fuera de rango")
            self._actualizar_totales(self._subtotal_actual())
            return
        if km < 0:
            self.lbl_advertencia_km.setText("Kilómetros inválidos.")
            self.lbl_advertencia_km.setVisible(True)
            self.costo_delivery = 0
            self.lbl_costo_delivery.setText("$0")
            self._actualizar_totales(self._subtotal_actual())
            return

        self.km = km
        conn = get_connection()
        zona = conn.execute(
            "SELECT precio FROM delivery_zones WHERE km_desde <= ? AND km_hasta >= ? ORDER BY km_desde LIMIT 1",
            (km, km),
        ).fetchone()
        if not zona:
            zona = conn.execute(
                "SELECT precio FROM delivery_zones WHERE km_hasta >= ? ORDER BY km_hasta ASC LIMIT 1",
                (km,),
            ).fetchone()
        conn.close()

        if zona:
            self.costo_delivery = zona["precio"]
            self.lbl_costo_delivery.setText(format_money(zona["precio"]))
        else:
            self.costo_delivery = 0
            self.lbl_costo_delivery.setText("$0")

        self._actualizar_totales(self._subtotal_actual())

    def _subtotal_actual(self):
        return sum(it["line_total"] for it in self.items)

    def _total_actual(self):
        return self._subtotal_actual() + self.costo_delivery

    def _leer_entero(self, line_edit: QLineEdit) -> int:
        txt = line_edit.text().strip()
        try:
            return max(0, int(txt)) if txt else 0
        except ValueError:
            return 0

    def _set_medio_pago(self, texto):
        self.medio_pago = texto
        es_mixto = texto == "Efectivo/Transferencia"
        self.split_frame.setVisible(es_mixto)
        if es_mixto:
            self._recalcular_split_por_total(self._total_actual())

    def _recalcular_split_por_total(self, total: int):
        if self._editando_split:
            return
        self._editando_split = True
        try:
            ef = self._leer_entero(self.edit_monto_efectivo)
            tr = self._leer_entero(self.edit_monto_transferencia)
            if total <= 0:
                self.edit_monto_efectivo.clear()
                self.edit_monto_transferencia.clear()
            elif ef == 0 and tr == 0:
                # Sugerencia inicial 50/50 fácil de editar
                mitad = total // 2
                self.edit_monto_efectivo.setText(str(mitad))
                self.edit_monto_transferencia.setText(str(total - mitad))
            elif ef <= total:
                self.edit_monto_transferencia.setText(str(total - ef))
            else:
                self.edit_monto_efectivo.setText(str(total))
                self.edit_monto_transferencia.setText("0")
        finally:
            self._editando_split = False
        self._actualizar_estado_split()

    def _on_edit_efectivo(self, _txt):
        if self._editando_split:
            return
        self._editando_split = True
        try:
            total = self._total_actual()
            ef = self._leer_entero(self.edit_monto_efectivo)
            restante = max(0, total - ef)
            self.edit_monto_transferencia.setText(str(restante))
        finally:
            self._editando_split = False
        self._actualizar_estado_split()

    def _on_edit_transferencia(self, _txt):
        if self._editando_split:
            return
        self._editando_split = True
        try:
            total = self._total_actual()
            tr = self._leer_entero(self.edit_monto_transferencia)
            restante = max(0, total - tr)
            self.edit_monto_efectivo.setText(str(restante))
        finally:
            self._editando_split = False
        self._actualizar_estado_split()

    def _actualizar_estado_split(self):
        total = self._total_actual()
        ef = self._leer_entero(self.edit_monto_efectivo)
        tr = self._leer_entero(self.edit_monto_transferencia)
        suma = ef + tr
        if total == 0:
            self.lbl_split_estado.setText("Agregá ítems para dividir el pago.")
            self.lbl_split_estado.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {COLOR_BROWN_MUTED};")
        elif suma == total:
            self.lbl_split_estado.setText(
                f"✓ Cubierto: Ef. {format_money(ef)} + Transf. {format_money(tr)}"
            )
            self.lbl_split_estado.setStyleSheet(f"font-size: 10.5px; font-weight: 800; color: {COLOR_ORANGE};")
        elif suma < total:
            self.lbl_split_estado.setText(f"Faltan asignar {format_money(total - suma)} del total.")
            self.lbl_split_estado.setStyleSheet(f"font-size: 10.5px; font-weight: 800; color: {COLOR_PELIGRO};")
        else:
            self.lbl_split_estado.setText(f"Excede el total por {format_money(suma - total)}.")
            self.lbl_split_estado.setStyleSheet(f"font-size: 10.5px; font-weight: 800; color: {COLOR_PELIGRO};")

    # ------------------------------------------------------------------
    def _cobrar(self):
        if self._bloqueo_cobro:
            return
        if not self.items:
            QMessageBox.warning(self, "Error", "Agregá al menos un ítem antes de cobrar.")
            return
        max_km = obtener_max_km_delivery(MAX_DELIVERY_KM)
        if self.km > max_km:
            QMessageBox.warning(
                self, "Error",
                f"El delivery supera los {max_km:g} km configurados. Corregí los kilómetros antes de cobrar.",
            )
            return

        total = self._total_actual()
        if self.medio_pago == "Efectivo/Transferencia":
            monto_ef = self._leer_entero(self.edit_monto_efectivo)
            monto_tr = self._leer_entero(self.edit_monto_transferencia)
            if monto_ef + monto_tr != total:
                QMessageBox.warning(
                    self,
                    "Pago mixto incompleto",
                    f"La suma de Efectivo ({format_money(monto_ef)}) + Transferencia ({format_money(monto_tr)}) "
                    f"es {format_money(monto_ef + monto_tr)}, pero el total del pedido es {format_money(total)}.\n\n"
                    "Ajustá los montos para que coincidan exactamente con el total.",
                )
                return
            if monto_ef <= 0 or monto_tr <= 0:
                QMessageBox.warning(
                    self,
                    "Pago mixto",
                    "Para usar «Efectivo/Transferencia» ambos montos deben ser mayores a $0.\n"
                    "Si abona todo con un solo medio, seleccionalo directamente en Pago.",
                )
                return
        elif self.medio_pago == "Efectivo":
            monto_ef, monto_tr = total, 0
        elif self.medio_pago == "Transferencia":
            monto_ef, monto_tr = 0, total
        else:
            monto_ef, monto_tr = 0, 0

        self._bloqueo_cobro = True
        self.btn_cobrar.setEnabled(False)

        pedido = {
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "subtotal": self._subtotal_actual(),
            "descuento": 0,
            "km_delivery": self.km,
            "costo_delivery": self.costo_delivery,
            "llamador": self.edit_llamador.text().strip(),
            "observaciones": self.edit_observaciones.text().strip(),
            "medio_pago": self.medio_pago,
            "monto_efectivo": monto_ef,
            "monto_transferencia": monto_tr,
            "total": total,
            "items": list(self.items),
        }
        self.cobrar_solicitado.emit(pedido)

    def desbloquear_cobro(self):
        self._bloqueo_cobro = False
        self.btn_cobrar.setEnabled(True)

    def vaciar_pedido(self):
        self.items = []
        self._limpiar_cliente()
        self.km = 0.0
        self.costo_delivery = 0
        self.edit_km.clear()
        self.edit_llamador.clear()
        self.edit_observaciones.clear()
        self.edit_monto_efectivo.clear()
        self.edit_monto_transferencia.clear()
        self.split_frame.setVisible(False)
        self.medio_pago = "Efectivo"
        self.combo_pago.setCurrentIndex(0)
        self.lbl_costo_delivery.setText("$0")
        self.lbl_advertencia_km.setText("")
        self.lbl_advertencia_km.setVisible(False)
        self._actualizar_numero_ticket()
        self._actualizar_tabla()
