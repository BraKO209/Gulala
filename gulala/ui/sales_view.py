from datetime import date

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QMessageBox,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap

from database.connection import (
    get_connection,
    obtener_turno_actual,
    obtener_proximo_numero_comanda,
    verificar_y_archivar_turnos_vencidos,
)
from ui.product_customizer_dialog import ProductCustomizerDialog
from ui.combo_customizer_dialog import ComboCustomizerDialog
from ui.manual_item_dialog import ManualItemDialog
from ui.order_panel import OrderPanel
from ui.ticket_printer import TicketPrinter
from ui.flow_layout import FlowLayout
from config import (
    COLOR_ORANGE, COLOR_YELLOW, COLOR_YELLOW_SOFT,
    COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_SECONDARY_QSS, get_product_card_colors, format_money, get_icon_path,
)


class SalesView(QWidget):
    """Vista VENTAS: grilla fluida de productos y panel derecho de ticket/cobro."""

    venta_realizada = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._categoria_activa = "TODOS"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ---------- Header de la sección ----------
        header = QFrame()
        header.setFixedHeight(58)
        header.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border-bottom: 1.5px solid {COLOR_BORDER}; }}"
        )
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 0, 20, 0)
        h_layout.setSpacing(12)

        lbl_title = QLabel("VENTAS")
        lbl_title.setStyleSheet(
            f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN}; letter-spacing: 0.6px; border: none;"
        )
        h_layout.addWidget(lbl_title)

        # Filtros rápidos por categoría (dinámicos desde la BD)
        self.cat_bar = QHBoxLayout()
        self.cat_bar.setSpacing(6)
        h_layout.addSpacing(10)
        h_layout.addLayout(self.cat_bar)

        h_layout.addStretch()

        btn_manual = QPushButton("+ Agregar manual")
        btn_manual.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_manual.setStyleSheet(BTN_SECONDARY_QSS)
        btn_manual.clicked.connect(self._agregar_manual)
        h_layout.addWidget(btn_manual)
        layout.addWidget(header)

        # ---------- Contenido: grilla + panel derecho ----------
        content = QHBoxLayout()
        content.setContentsMargins(16, 16, 0, 14)
        content.setSpacing(14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.setWidget(self._crear_widget_grilla())
        content.addWidget(scroll, stretch=1)

        # Panel derecho (ticket/cobro)
        self.order_panel = OrderPanel()
        self.order_panel.cobrar_solicitado.connect(self._procesar_cobro)
        content.addWidget(self.order_panel)

        layout.addLayout(content, stretch=1)

    # ------------------------------------------------------------------
    def _crear_widget_grilla(self):
        self.grid_widget = QWidget()
        self.grid_widget.setStyleSheet("background: transparent;")
        self.flow = FlowLayout(self.grid_widget, h_spacing=14, v_spacing=14)
        self._reconstruir_categorias()
        self._poblar_grilla()
        return self.grid_widget

    def _reconstruir_categorias(self):
        while self.cat_bar.count():
            item = self.cat_bar.takeAt(0)
            w = item.widget() if item else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        conn = get_connection()
        cats = [
            r["nombre"]
            for r in conn.execute("SELECT nombre FROM categories ORDER BY nombre").fetchall()
        ]
        conn.close()

        opciones = ["TODOS"] + cats
        if self._categoria_activa not in opciones:
            self._categoria_activa = "TODOS"

        for cat in opciones:
            activo = cat == self._categoria_activa
            btn = QPushButton(cat)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if activo:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {COLOR_ORANGE};
                        color: #FFFFFF;
                        border: 1.5px solid {COLOR_ORANGE};
                        border-radius: 14px;
                        padding: 4px 12px;
                        font-size: 11px;
                        font-weight: 800;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {COLOR_CREAM_LIGHT};
                        color: {COLOR_BROWN};
                        border: 1.5px solid {COLOR_BORDER};
                        border-radius: 14px;
                        padding: 4px 12px;
                        font-size: 11px;
                        font-weight: 700;
                    }}
                    QPushButton:hover {{
                        background: {COLOR_YELLOW_SOFT};
                        border-color: {COLOR_YELLOW};
                    }}
                """)
            btn.clicked.connect(lambda _, c=cat: self._seleccionar_categoria(c))
            self.cat_bar.addWidget(btn)

    def _seleccionar_categoria(self, cat):
        self._categoria_activa = cat
        self._reconstruir_categorias()
        self._poblar_grilla()

    def recargar_grilla(self):
        """Vuelve a dibujar categorías y tarjetas desde la BD."""
        self._reconstruir_categorias()
        self._poblar_grilla()

    def recargar_todo(self):
        """Recarga catálogo y también actualiza el panel de venta (ticket, cliente, delivery)."""
        self.recargar_grilla()
        self.order_panel.refrescar_datos()

    def _poblar_grilla(self):
        while self.flow.count():
            item = self.flow.takeAt(0)
            w = item.widget() if item else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        conn = get_connection()
        cur = conn.cursor()
        if self._categoria_activa == "TODOS":
            rows = cur.execute("""
                SELECT p.id, p.nombre, p.precio_con_papas, p.precio_con_nachos,
                       IFNULL(p.es_combo_doble, 0) AS es_combo_doble,
                       c.nombre AS categoria
                FROM products p
                JOIN categories c ON p.category_id = c.id
                WHERE p.activo = 1
                ORDER BY c.nombre, p.nombre
            """).fetchall()
        else:
            rows = cur.execute("""
                SELECT p.id, p.nombre, p.precio_con_papas, p.precio_con_nachos,
                       IFNULL(p.es_combo_doble, 0) AS es_combo_doble,
                       c.nombre AS categoria
                FROM products p
                JOIN categories c ON p.category_id = c.id
                WHERE c.nombre = ? AND p.activo = 1
                ORDER BY p.nombre
            """, (self._categoria_activa,)).fetchall()
        conn.close()

        if not rows:
            vacio = QLabel("No hay productos activos en esta categoría.")
            vacio.setStyleSheet(
                f"color: {COLOR_BROWN_MUTED}; font-size: 13px; font-weight: 600; padding: 20px;"
            )
            self.flow.addWidget(vacio)
            self.grid_widget.updateGeometry()
            return

        card_icons = ["holding_burrito", "burrito_cut", "combo", "burrito_chili", "ventas", "sparkle_point"]
        for idx, row in enumerate(rows):
            bg, hover, fg = get_product_card_colors(row["nombre"], idx)
            card = QFrame()
            card.setFixedSize(190, 128)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setStyleSheet(f"""
                QFrame {{
                    background: {bg};
                    border-radius: 14px;
                    border: 2px solid rgba(99, 39, 19, 0.12);
                }}
                QFrame:hover {{
                    background: {hover};
                    border: 2px solid {COLOR_CREAM};
                }}
            """)

            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 9, 10, 9)
            cl.setSpacing(3)

            top_row = QHBoxLayout()
            top_row.setContentsMargins(0, 0, 0, 0)
            top_row.setSpacing(4)

            text_col = QVBoxLayout()
            text_col.setContentsMargins(0, 0, 0, 0)
            text_col.setSpacing(2)

            cat_lbl = QLabel(row["categoria"])
            cat_lbl.setStyleSheet(
                f"font-size: 9px; font-weight: 800; color: {fg}; letter-spacing: 1px; background: transparent; border: none;"
            )
            name = QLabel(row["nombre"])
            name.setStyleSheet(
                f"font-weight: 900; font-size: 13.5px; color: {fg}; background: transparent; border: none;"
            )
            name.setWordWrap(True)
            text_col.addWidget(cat_lbl)
            text_col.addWidget(name)
            top_row.addLayout(text_col, stretch=1)

            ic_lbl = QLabel()
            ic_lbl.setFixedSize(46, 46)
            ic_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ic_lbl.setStyleSheet("background: transparent; border: none;")
            ic_path = get_icon_path(card_icons[idx % len(card_icons)])
            if ic_path:
                pm = QPixmap(ic_path).scaled(
                    44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                ic_lbl.setPixmap(pm)
            top_row.addWidget(ic_lbl, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)

            price_bg = "rgba(255, 255, 255, 0.22)" if fg != COLOR_BROWN else "rgba(99, 39, 19, 0.12)"
            price = QLabel(
                f"Papas:  {format_money(row['precio_con_papas'])}\n"
                f"Nachos: {format_money(row['precio_con_nachos'])}"
            )
            price.setStyleSheet(
                f"font-size: 10.5px; font-weight: 800; color: {fg}; background: {price_bg}; "
                f"border-radius: 7px; padding: 4px 7px; border: none;"
            )

            for lbl in (cat_lbl, name, price, ic_lbl):
                lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

            cl.addLayout(top_row)
            cl.addStretch()
            cl.addWidget(price)

            cat_up = (row["categoria"] or "").upper()
            nom_up = (row["nombre"] or "").upper()
            is_combo = (
                bool(row["es_combo_doble"])
                or "COMBO" in cat_up
                or "PROMO" in cat_up
                or "COMBO" in nom_up
                or "PROMO" in nom_up
            )
            card.mousePressEvent = (
                lambda e, pid=row["id"], combo=is_combo: self._abrir_personalizador(pid, combo)
            )
            self.flow.addWidget(card)

        self.grid_widget.updateGeometry()

    # ------------------------------------------------------------------
    def _abrir_personalizador(self, product_id, is_combo=False):
        if is_combo:
            dlg = ComboCustomizerDialog(self, combo_product_id=product_id)
            if dlg.exec():
                self.order_panel.agregar_item(dlg.result_data)
            return

        dlg = ProductCustomizerDialog(self, product_id=product_id, is_combo=False)
        if dlg.exec():
            self.order_panel.agregar_item(dlg.result_data)
        elif getattr(dlg, "solicito_combo_doble", False):
            dlg_combo = ComboCustomizerDialog(self, combo_product_id=None, default_burrito_1_id=product_id)
            if dlg_combo.exec():
                self.order_panel.agregar_item(dlg_combo.result_data)

    def _agregar_manual(self):
        dlg = ManualItemDialog(self)
        if dlg.exec():
            self.order_panel.agregar_item(dlg.result_data)

    # ------------------------------------------------------------------
    def _procesar_cobro(self, pedido):
        """Guarda el pedido en BD, registra puntos, imprime doble ticket y actualiza vistas."""
        try:
            self._guardar_pedido(pedido)
        except Exception as e:
            QMessageBox.critical(self, "Error al guardar", f"No se pudo guardar la orden: {e}")
            self.order_panel.desbloquear_cobro()
            return

        # Doble impresión (ticket cliente con logo y paleta + comanda de cocina)
        printer = TicketPrinter(self)
        try:
            printer.imprimir_doble(pedido, pedido["numero"])
        except Exception as e:
            QMessageBox.warning(self, "Impresión", f"Hubo un problema al imprimir: {e}")

        QMessageBox.information(
            self,
            "Cobro realizado",
            f"Comanda #{pedido['numero']:04d} cobrada por {format_money(pedido['total'])}.",
        )

        self.order_panel.vaciar_pedido()
        self.order_panel.desbloquear_cobro()
        self.venta_realizada.emit()

    # ------------------------------------------------------------------
    def _guardar_pedido(self, pedido):
        verificar_y_archivar_turnos_vencidos()
        turno = obtener_turno_actual()
        numero = obtener_proximo_numero_comanda()

        conn = get_connection()
        cur = conn.cursor()

        hoy = date.today().isoformat()
        llamador = (pedido.get("llamador") or "").strip()
        mp = pedido.get("medio_pago") or "Efectivo"
        tot = int(pedido.get("total") or 0)
        if mp == "Efectivo/Transferencia":
            monto_ef = int(pedido.get("monto_efectivo") or 0)
            monto_tr = int(pedido.get("monto_transferencia") or 0)
        elif mp == "Efectivo":
            monto_ef, monto_tr = tot, 0
        elif mp == "Transferencia":
            monto_ef, monto_tr = 0, tot
        else:
            monto_ef, monto_tr = 0, 0

        cur.execute(
            """
            INSERT INTO orders
                (numero, fecha, creado_en, customer_id, customer_name,
                 subtotal, descuento, km_delivery, costo_delivery, observaciones,
                 medio_pago, monto_efectivo, monto_transferencia,
                 total, estado, llamador, turno_nombre, turno_horario, shift_key)
            VALUES (?,?,datetime('now','localtime'),?,?,?,?,?,?,?,?,?,?,?,'pagada',?,?,?,?)
            """,
            (
                numero, hoy,
                pedido["customer_id"],
                pedido["customer_name"],
                pedido["subtotal"],
                pedido["descuento"],
                pedido["km_delivery"],
                pedido["costo_delivery"],
                pedido["observaciones"],
                mp,
                monto_ef,
                monto_tr,
                tot,
                llamador,
                turno["nombre"],
                turno["horario"],
                turno["shift_key"],
            ),
        )
        order_id = cur.lastrowid
        pedido["numero"] = numero
        pedido["llamador"] = llamador
        pedido["monto_efectivo"] = monto_ef
        pedido["monto_transferencia"] = monto_tr
        pedido["turno_nombre"] = turno["nombre"]
        pedido["turno_horario"] = turno["horario"]
        pedido["shift_key"] = turno["shift_key"]

        for it in pedido["items"]:
            cur.execute(
                """
                INSERT INTO order_items
                    (order_id, product_id, nombre_snapshot, precio_snapshot, puntos_snapshot,
                     opcion_proteina, qty, es_manual, nota_cocina, total_linea)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    order_id,
                    it["product_id"],
                    it["nombre"],
                    it["precio_unitario"],
                    0,
                    it["opcion_proteina"],
                    it["qty"],
                    it["es_manual"],
                    it["nota_cocina"],
                    it["line_total"],
                ),
            )
            item_id = cur.lastrowid

            for iid in it["excluded_ingredient_ids"]:
                cur.execute(
                    "INSERT INTO order_item_exclusions (order_item_id, ingredient_id) VALUES (?,?)",
                    (item_id, iid),
                )
            for iid in it["added_ingredient_ids"]:
                cur.execute(
                    "INSERT INTO order_item_additions (order_item_id, ingredient_id) VALUES (?,?)",
                    (item_id, iid),
                )
            if it["side_id"] > 0:
                cur.execute(
                    "INSERT INTO order_item_side (order_item_id, side_id) VALUES (?,?)",
                    (item_id, it["side_id"]),
                )
            if it["drink_id"] > 0:
                cur.execute(
                    "INSERT INTO order_item_drink (order_item_id, drink_id) VALUES (?,?)",
                    (item_id, it["drink_id"]),
                )
            for ex in it.get("extras", []):
                cur.execute(
                    "INSERT OR IGNORE INTO order_item_extras (order_item_id, extra_id) VALUES (?,?)",
                    (item_id, ex["id"]),
                )

        cur.execute(
            """
            INSERT INTO transactions
                (tipo, fuente, order_id, fecha, creado_en, categoria, descripcion, monto)
            VALUES ('ingreso','comanda',?,?,datetime('now','localtime'),'Ventas Menú',?,?)
            """,
            (
                order_id,
                hoy,
                f"Comanda #{numero} — {pedido['customer_name']} [{pedido['medio_pago']}]",
                pedido["total"],
            ),
        )

        if pedido["customer_id"]:
            c_row = cur.execute(
                "SELECT dni FROM customers WHERE id=?", (pedido["customer_id"],)
            ).fetchone()
            tiene_dni = bool(c_row and (c_row["dni"] or "").strip())
            if tiene_dni:
                puntos_venta = sum(it["qty"] * 10 for it in pedido["items"])
                cur.execute(
                    "UPDATE customers SET puntos_acumulados = puntos_acumulados + ? WHERE id=?",
                    (puntos_venta, pedido["customer_id"]),
                )

        conn.commit()
        conn.close()
