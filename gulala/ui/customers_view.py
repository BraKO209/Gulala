from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QMessageBox, QHeaderView, QAbstractItemView,
    QFrame, QGridLayout, QComboBox, QLineEdit,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import get_connection
from ui.customer_dialog import CustomerDialog
from config import (
    COLOR_ORANGE, COLOR_YELLOW, COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER,
    COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_ICON_EDIT_QSS, BTN_ICON_DEL_QSS, format_money,
)


class CustomersView(QWidget):
    """Vista CLIENTES: listado, alta/edición/borrado, filtros y estadísticas de puntos."""

    clientes_modificados = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        # Encabezado
        head = QHBoxLayout()
        title = QLabel("CLIENTES")
        title.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN};")
        lbl_live = QLabel("● Actualización automática")
        lbl_live.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {COLOR_ORANGE}; background: {COLOR_CREAM}; "
            f"padding: 3px 10px; border-radius: 10px;"
        )
        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(lbl_live)
        head.addStretch()
        layout.addLayout(head)

        # Estadísticas superiores
        stats_frame = QFrame()
        stats_frame.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 12px;
            }}
        """)
        stats_layout = QGridLayout(stats_frame)
        stats_layout.setContentsMargins(14, 12, 14, 12)
        stats_layout.setSpacing(12)

        self.lbl_total_clientes = QLabel("0")
        self.lbl_clientes_con_puntos = QLabel("0")
        self.lbl_top_puntos = QLabel("—")
        self.lbl_top_frecuente = QLabel("—")

        stats_layout.addWidget(self._stat_card("Total clientes", self.lbl_total_clientes, COLOR_ORANGE), 0, 0)
        stats_layout.addWidget(self._stat_card("Con puntos", self.lbl_clientes_con_puntos, COLOR_YELLOW), 0, 1)
        stats_layout.addWidget(self._stat_card("Más puntos", self.lbl_top_puntos, COLOR_BROWN), 0, 2)
        stats_layout.addWidget(self._stat_card("Más frecuente", self.lbl_top_frecuente, COLOR_ORANGE), 0, 3)

        layout.addWidget(stats_frame)

        # Filtros rápidos
        filtros = QHBoxLayout()
        filtros.setSpacing(10)
        self.edit_buscar = QLineEdit()
        self.edit_buscar.setPlaceholderText("Buscar por nombre, DNI o WhatsApp...")
        self.edit_buscar.setMinimumWidth(260)
        self.edit_buscar.textChanged.connect(self._cargar_clientes)

        self.combo_filtro = QComboBox()
        self.combo_filtro.addItems(["Todos", "Con puntos > 0", "Sin puntos"])
        self.combo_filtro.currentIndexChanged.connect(self._cargar_clientes)

        btn_add = QPushButton("+ Agregar cliente")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._agregar_cliente)

        filtros.addWidget(self.edit_buscar)
        filtros.addWidget(self.combo_filtro)
        filtros.addStretch()
        filtros.addWidget(btn_add)
        layout.addLayout(filtros)

        # Tabla de clientes
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Nombre", "DNI", "WhatsApp", "Puntos", "Compras", "Gastado", "Acciones"
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        self._cargar_clientes()

    # ------------------------------------------------------------------
    def _stat_card(self, titulo, valor_label, accent):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 1px solid {COLOR_BORDER};
                border-top: 3px solid {accent};
                border-radius: 9px;
            }}
        """)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(10, 8, 10, 8)
        cl.setSpacing(2)
        lbl_t = QLabel(titulo.upper())
        lbl_t.setStyleSheet(
            f"font-size: 10px; color: {COLOR_BROWN_MUTED}; font-weight: 800; border: none; background: transparent;"
        )
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        valor_label.setStyleSheet(
            f"font-size: 16px; font-weight: 900; color: {COLOR_BROWN}; border: none; background: transparent;"
        )
        valor_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        valor_label.setWordWrap(True)
        cl.addWidget(lbl_t)
        cl.addWidget(valor_label)
        return card

    # ------------------------------------------------------------------
    def recargar(self):
        """Recarga estadísticas y tabla manteniendo filtros activos."""
        self._cargar_clientes()

    def _cargar_clientes(self):
        conn = get_connection()
        cur = conn.cursor()

        query = """
            SELECT c.id, c.nombre, c.dni, c.whatsapp, c.puntos_acumulados,
                   COUNT(o.id) AS compras,
                   COALESCE(SUM(o.total), 0) AS gastado
            FROM customers c
            LEFT JOIN orders o ON o.customer_id = c.id AND o.estado = 'pagada'
        """
        params = []
        where = []
        busqueda = self.edit_buscar.text().strip()
        if busqueda:
            where.append("(c.nombre LIKE ? OR COALESCE(c.dni, '') LIKE ? OR COALESCE(c.whatsapp, '') LIKE ?)")
            params.extend([f"%{busqueda}%", f"%{busqueda}%", f"%{busqueda}%"])
        filtro = self.combo_filtro.currentText()
        if filtro == "Con puntos > 0":
            where.append("c.puntos_acumulados > 0")
        elif filtro == "Sin puntos":
            where.append("(c.puntos_acumulados IS NULL OR c.puntos_acumulados = 0)")
        if where:
            query += " WHERE " + " AND ".join(where)
        query += " GROUP BY c.id ORDER BY c.puntos_acumulados DESC, c.nombre ASC"

        clientes = cur.execute(query, params).fetchall()

        total = cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        con_puntos = cur.execute("SELECT COUNT(*) FROM customers WHERE puntos_acumulados > 0").fetchone()[0]
        top_puntos = cur.execute(
            "SELECT nombre, puntos_acumulados FROM customers WHERE puntos_acumulados > 0 ORDER BY puntos_acumulados DESC LIMIT 1"
        ).fetchone()
        top_freq = cur.execute("""
            SELECT c.nombre, COUNT(o.id) AS compras
            FROM customers c
            JOIN orders o ON o.customer_id = c.id AND o.estado = 'pagada'
            GROUP BY c.id
            ORDER BY compras DESC, c.nombre ASC
            LIMIT 1
        """).fetchone()
        conn.close()

        self.lbl_total_clientes.setText(str(total))
        self.lbl_clientes_con_puntos.setText(str(con_puntos))
        self.lbl_top_puntos.setText(
            f"{top_puntos['nombre']} ({top_puntos['puntos_acumulados']} pts)" if top_puntos else "—"
        )
        self.lbl_top_frecuente.setText(
            f"{top_freq['nombre']} ({top_freq['compras']})" if top_freq else "—"
        )

        self.table.clearContents()
        self.table.setRowCount(0)
        self.table.setRowCount(len(clientes))
        for i, c in enumerate(clientes):
            item_nom = QTableWidgetItem(c["nombre"] or "")
            item_nom.setData(Qt.ItemDataRole.UserRole, c["id"])
            self.table.setItem(i, 0, item_nom)
            self.table.setItem(i, 1, QTableWidgetItem(c["dni"] or "Sin DNI"))
            self.table.setItem(i, 2, QTableWidgetItem(c["whatsapp"] or "—"))

            pts_txt = str(c["puntos_acumulados"] or 0) if (c["dni"] or "").strip() else "— (sin DNI)"
            item_pts = QTableWidgetItem(pts_txt)
            item_pts.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 3, item_pts)

            item_comp = QTableWidgetItem(str(c["compras"]))
            item_comp.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 4, item_comp)

            item_gasto = QTableWidgetItem(format_money(c["gastado"] or 0))
            item_gasto.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 5, item_gasto)

            btn_edit = QPushButton("✏️")
            btn_edit.setToolTip("Editar cliente")
            btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_edit.setStyleSheet(BTN_ICON_EDIT_QSS)
            btn_edit.clicked.connect(lambda _, cid=c["id"]: self._editar_cliente(cid))

            btn_del = QPushButton("🗑️")
            btn_del.setToolTip("Eliminar cliente")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setStyleSheet(BTN_ICON_DEL_QSS)
            btn_del.clicked.connect(lambda _, cid=c["id"]: self._borrar_cliente(cid))

            actions_widget = QWidget()
            actions_widget.setStyleSheet("background: transparent;")
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(4, 2, 4, 2)
            actions_layout.setSpacing(6)
            actions_layout.addWidget(btn_edit)
            actions_layout.addWidget(btn_del)
            actions_layout.addStretch()
            self.table.setCellWidget(i, 6, actions_widget)

    # ------------------------------------------------------------------
    def _agregar_cliente(self):
        dlg = CustomerDialog(self)
        if dlg.exec():
            self._cargar_clientes()
            self.clientes_modificados.emit()

    def _editar_cliente(self, customer_id):
        dlg = CustomerDialog(self, customer_id)
        if dlg.exec():
            self._cargar_clientes()
            self.clientes_modificados.emit()

    def _borrar_cliente(self, customer_id):
        conn = get_connection()
        tiene_ordenes = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE customer_id=?", (customer_id,)
        ).fetchone()[0]
        conn.close()

        if tiene_ordenes > 0:
            QMessageBox.warning(
                self,
                "No se puede eliminar",
                "Este cliente tiene órdenes vinculadas. No se puede borrar.\n"
                "Edite sus datos en su lugar.",
            )
            return

        reply = QMessageBox.question(
            self,
            "Eliminar cliente",
            "¿Está seguro de eliminar este cliente?\nEsta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("DELETE FROM customers WHERE id=?", (customer_id,))
            conn.commit()
            self._cargar_clientes()
            self.clientes_modificados.emit()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")
        finally:
            conn.close()
