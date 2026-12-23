from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QMessageBox, QHeaderView, QAbstractItemView,
    QTabWidget, QLineEdit, QInputDialog, QDialog, QFormLayout,
    QDoubleSpinBox, QComboBox, QDialogButtonBox,
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QIcon

from database.connection import (
    get_connection,
    delete_ingredient_safely,
    delete_extra_safely,
    delete_side_safely,
    delete_drink_safely,
)
from ui.product_dialog import ProductDialog
from config import (
    COLOR_ORANGE, COLOR_CREAM, COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ICON_EDIT_QSS, BTN_ICON_DEL_QSS,
    format_money, get_icon_path,
)


class _SimplePriceDialog(QDialog):
    """Diálogo reutilizable para crear/editar Extras, Acompañamientos o Bebidas."""

    def __init__(self, parent, titulo, nombre="", precio=0, categoria=None, categorias=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(380)
        self.setModal(True)

        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setSpacing(10)

        self.edit_nombre = QLineEdit(nombre)
        self.edit_nombre.setPlaceholderText("Nombre del ítem...")
        self.spin_precio = QDoubleSpinBox()
        self.spin_precio.setRange(0, 999999)
        self.spin_precio.setDecimals(0)
        self.spin_precio.setPrefix("$ ")
        self.spin_precio.setValue(float(precio or 0))

        form.addRow("Nombre *:", self.edit_nombre)
        form.addRow("Precio ($):", self.spin_precio)

        self.combo_cat = None
        if categorias is not None:
            self.combo_cat = QComboBox()
            self.combo_cat.setEditable(True)
            self.combo_cat.addItems(categorias)
            if categoria:
                idx = self.combo_cat.findText(categoria)
                if idx >= 0:
                    self.combo_cat.setCurrentIndex(idx)
                else:
                    self.combo_cat.setCurrentText(categoria)
            form.addRow("Subcategoría:", self.combo_cat)

        lay.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.button(QDialogButtonBox.StandardButton.Save).setStyleSheet(BTN_PRIMARY_QSS)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet(BTN_SECONDARY_QSS)
        buttons.accepted.connect(self._validar)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _validar(self):
        if not self.edit_nombre.text().strip():
            QMessageBox.warning(self, "Error", "El nombre es obligatorio.")
            return
        self.accept()

    def values(self):
        cat = self.combo_cat.currentText().strip().upper() if self.combo_cat else None
        return (
            self.edit_nombre.text().strip(),
            int(self.spin_precio.value()),
            cat or "GASEOSAS",
        )


class ProductsView(QWidget):
    """Vista PRODUCTOS: gestión completa de Productos, Ingredientes, Extras, Acompañamientos y Bebidas."""

    catalogo_modificado = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        head = QHBoxLayout()
        title = QLabel("PRODUCTOS Y CATÁLOGO")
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

        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(24, 24))
        for widget, icon_name, label in (
            (self._crear_tab_productos(), "burrito_cut", "Productos"),
            (self._crear_tab_ingredientes(), "burrito_chili", "Ingredientes"),
            (self._crear_tab_extras(), "combo", "Extras"),
            (self._crear_tab_acompanamientos(), "holding_burrito", "Acompañamientos"),
            (self._crear_tab_bebidas(), "sombrero", "Bebidas"),
        ):
            p = get_icon_path(icon_name)
            if p:
                self.tabs.addTab(widget, QIcon(p), label)
            else:
                self.tabs.addTab(widget, label)
        layout.addWidget(self.tabs, stretch=1)

        self.recargar()

    # ==================================================================
    # Helpers
    # ==================================================================
    def _config_tabla(self, headers):
        t = QTableWidget()
        t.setColumnCount(len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        return t

    def _celda_acciones(self, on_edit, on_delete):
        btn_edit = QPushButton("✏️")
        btn_edit.setToolTip("Editar")
        btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_edit.setStyleSheet(BTN_ICON_EDIT_QSS)
        btn_edit.clicked.connect(on_edit)

        btn_del = QPushButton("🗑️")
        btn_del.setToolTip("Eliminar")
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(BTN_ICON_DEL_QSS)
        btn_del.clicked.connect(on_delete)

        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(w)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(6)
        lay.addWidget(btn_edit)
        lay.addWidget(btn_del)
        lay.addStretch()
        return w

    def _notificar_cambio(self):
        self.recargar()
        self.catalogo_modificado.emit()

    def recargar(self):
        """Recarga todas las pestañas manteniendo búsquedas y pestaña actual."""
        self._cargar_productos()
        self._cargar_ingredientes()
        self._cargar_extras()
        self._cargar_acompanamientos()
        self._cargar_bebidas()

    # ==================================================================
    # TAB 1: PRODUCTOS
    # ==================================================================
    def _crear_tab_productos(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        bar = QHBoxLayout()
        self.edit_buscar_prod = QLineEdit()
        self.edit_buscar_prod.setPlaceholderText("Buscar producto o categoría...")
        self.edit_buscar_prod.setMaximumWidth(280)
        self.edit_buscar_prod.textChanged.connect(self._cargar_productos)

        btn_add = QPushButton("+ Agregar producto")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._agregar_producto)

        bar.addWidget(self.edit_buscar_prod)
        bar.addStretch()
        bar.addWidget(btn_add)
        lay.addLayout(bar)

        self.table_productos = self._config_tabla([
            "Nombre", "Categoría", "Papas", "Nachos", "Puntos", "Ingredientes", "Activo", "Acciones"
        ])
        lay.addWidget(self.table_productos)
        return w

    def _cargar_productos(self):
        busqueda = self.edit_buscar_prod.text().strip()
        conn = get_connection()
        query = """
            SELECT p.id, p.nombre, c.nombre AS categoria,
                   p.precio_con_papas, p.precio_con_nachos,
                   COALESCE(p.puntos, 0) AS puntos, p.activo,
                   COUNT(pi.ingredient_id) AS cant_ing
            FROM products p
            JOIN categories c ON p.category_id = c.id
            LEFT JOIN product_ingredients pi ON pi.product_id = p.id
        """
        params = []
        if busqueda:
            query += " WHERE p.nombre LIKE ? OR c.nombre LIKE ?"
            params.extend([f"%{busqueda}%", f"%{busqueda}%"])
        query += " GROUP BY p.id ORDER BY c.nombre, p.nombre"
        productos = conn.execute(query, params).fetchall()
        conn.close()

        self.table_productos.clearContents()
        self.table_productos.setRowCount(0)
        self.table_productos.setRowCount(len(productos))
        for i, p in enumerate(productos):
            it_nom = QTableWidgetItem(p["nombre"] or "")
            it_nom.setData(Qt.ItemDataRole.UserRole, p["id"])
            self.table_productos.setItem(i, 0, it_nom)
            self.table_productos.setItem(i, 1, QTableWidgetItem(p["categoria"] or ""))

            for col, val in ((2, p["precio_con_papas"]), (3, p["precio_con_nachos"])):
                it = QTableWidgetItem(format_money(val))
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table_productos.setItem(i, col, it)

            for col, txt in (
                (4, str(p["puntos"])),
                (5, str(p["cant_ing"])),
                (6, "Sí" if p["activo"] else "No"),
            ):
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table_productos.setItem(i, col, it)

            self.table_productos.setCellWidget(
                i, 7,
                self._celda_acciones(
                    lambda _, pid=p["id"]: self._editar_producto(pid),
                    lambda _, pid=p["id"], nom=p["nombre"]: self._borrar_producto(pid, nom),
                ),
            )

    def _agregar_producto(self):
        dlg = ProductDialog(self)
        dlg.ingredientes_modificados.connect(self._notificar_cambio)
        if dlg.exec():
            self._notificar_cambio()

    def _editar_producto(self, product_id):
        dlg = ProductDialog(self, product_id)
        dlg.ingredientes_modificados.connect(self._notificar_cambio)
        if dlg.exec():
            self._notificar_cambio()

    def _borrar_producto(self, product_id, nombre):
        reply = QMessageBox.question(
            self,
            "Eliminar producto",
            f"¿Eliminar el producto \"{nombre}\"?\nEl historial de ventas conservará su nombre y precio.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("UPDATE order_items SET product_id = NULL WHERE product_id = ?", (product_id,))
            cur.execute("DELETE FROM products WHERE id=?", (product_id,))
            conn.commit()
            self._notificar_cambio()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")
        finally:
            conn.close()

    # ==================================================================
    # TAB 2: INGREDIENTES (creación, edición y eliminación libre)
    # ==================================================================
    def _crear_tab_ingredientes(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        info = QLabel(
            "Creá, renombrá o eliminá ingredientes libremente. "
            "Al eliminar un ingrediente se quita automáticamente de las recetas, "
            "conservando intactos los montos y nombres de ventas anteriores."
        )
        info.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        info.setWordWrap(True)
        lay.addWidget(info)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.edit_buscar_ing = QLineEdit()
        self.edit_buscar_ing.setPlaceholderText("Buscar ingrediente...")
        self.edit_buscar_ing.setMinimumWidth(200)
        self.edit_buscar_ing.setMaximumWidth(250)
        self.edit_buscar_ing.textChanged.connect(self._cargar_ingredientes)

        self.edit_nuevo_ing = QLineEdit()
        self.edit_nuevo_ing.setPlaceholderText("Escribir nuevo ingrediente y presionar Enter...")
        self.edit_nuevo_ing.returnPressed.connect(self._crear_ingrediente)

        btn_add = QPushButton("+ Agregar ingrediente")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._crear_ingrediente)

        bar.addWidget(self.edit_buscar_ing)
        bar.addWidget(self.edit_nuevo_ing, stretch=1)
        bar.addWidget(btn_add)
        lay.addLayout(bar)

        self.table_ingredientes = self._config_tabla([
            "Ingrediente", "En productos", "En historial", "Acciones"
        ])
        lay.addWidget(self.table_ingredientes)
        return w

    def _cargar_ingredientes(self):
        busqueda = self.edit_buscar_ing.text().strip()
        conn = get_connection()
        query = """
            SELECT i.id, i.nombre,
                   (SELECT COUNT(*) FROM product_ingredients pi WHERE pi.ingredient_id = i.id) AS en_prods,
                   (SELECT COUNT(*) FROM order_item_exclusions ex WHERE ex.ingredient_id = i.id) +
                   (SELECT COUNT(*) FROM order_item_additions ad WHERE ad.ingredient_id = i.id) AS en_hist
            FROM ingredients i
        """
        params = []
        if busqueda:
            query += " WHERE i.nombre LIKE ?"
            params.append(f"%{busqueda}%")
        query += " ORDER BY i.nombre COLLATE NOCASE"
        filas = conn.execute(query, params).fetchall()
        conn.close()

        self.table_ingredientes.clearContents()
        self.table_ingredientes.setRowCount(0)
        self.table_ingredientes.setRowCount(len(filas))
        for i, r in enumerate(filas):
            it_nom = QTableWidgetItem(r["nombre"])
            it_nom.setData(Qt.ItemDataRole.UserRole, r["id"])
            self.table_ingredientes.setItem(i, 0, it_nom)

            it_p = QTableWidgetItem(str(r["en_prods"]))
            it_p.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_ingredientes.setItem(i, 1, it_p)

            it_h = QTableWidgetItem(str(r["en_hist"]))
            it_h.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_ingredientes.setItem(i, 2, it_h)

            self.table_ingredientes.setCellWidget(
                i, 3,
                self._celda_acciones(
                    lambda _, iid=r["id"], nom=r["nombre"]: self._editar_ingrediente(iid, nom),
                    lambda _, iid=r["id"], nom=r["nombre"], ep=r["en_prods"], eh=r["en_hist"]:
                        self._borrar_ingrediente(iid, nom, ep, eh),
                ),
            )

    def _crear_ingrediente(self):
        nombre = self.edit_nuevo_ing.text().strip()
        if not nombre:
            return
        conn = get_connection()
        cur = conn.cursor()
        try:
            existe = cur.execute(
                "SELECT 1 FROM ingredients WHERE LOWER(nombre) = LOWER(?)", (nombre,)
            ).fetchone()
            if existe:
                QMessageBox.information(self, "Ingrediente existente", f"Ya existe \"{nombre}\".")
                return
            cur.execute("INSERT INTO ingredients (nombre) VALUES (?)", (nombre,))
            conn.commit()
            self.edit_nuevo_ing.clear()
            self._notificar_cambio()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo crear el ingrediente: {e}")
        finally:
            conn.close()

    def _editar_ingrediente(self, ing_id, nombre_actual):
        nuevo, ok = QInputDialog.getText(
            self, "Renombrar ingrediente", "Nuevo nombre:", text=nombre_actual
        )
        if not ok:
            return
        nuevo = nuevo.strip()
        if not nuevo:
            return
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("UPDATE ingredients SET nombre=? WHERE id=?", (nuevo, ing_id))
            conn.commit()
            self._notificar_cambio()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo renombrar: {e}")
        finally:
            conn.close()

    def _borrar_ingrediente(self, ing_id, nombre, en_prods, en_hist):
        extra_msg = ""
        if en_prods or en_hist:
            extra_msg = (
                f"\n\nSe desvinculará de {en_prods} producto(s) "
                f"y {en_hist} referencia(s) del historial (sin afectar totales)."
            )
        reply = QMessageBox.question(
            self,
            "Eliminar ingrediente",
            f"¿Eliminar el ingrediente \"{nombre}\"?{extra_msg}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_ingredient_safely(ing_id)
            self._notificar_cambio()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")

    # ==================================================================
    # TAB 3: EXTRAS
    # ==================================================================
    def _crear_tab_extras(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        bar = QHBoxLayout()
        lbl = QLabel("Extras con cargo adicional disponibles al personalizar pedidos.")
        lbl.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        btn_add = QPushButton("+ Agregar extra")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._agregar_extra)
        bar.addWidget(lbl)
        bar.addStretch()
        bar.addWidget(btn_add)
        lay.addLayout(bar)

        self.table_extras = self._config_tabla(["Extra", "Precio", "Acciones"])
        lay.addWidget(self.table_extras)
        return w

    def _cargar_extras(self):
        conn = get_connection()
        filas = conn.execute("SELECT id, nombre, precio FROM extras ORDER BY nombre COLLATE NOCASE").fetchall()
        conn.close()
        self.table_extras.clearContents()
        self.table_extras.setRowCount(0)
        self.table_extras.setRowCount(len(filas))
        for i, r in enumerate(filas):
            self.table_extras.setItem(i, 0, QTableWidgetItem(r["nombre"]))
            it_p = QTableWidgetItem(format_money(r["precio"]))
            it_p.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table_extras.setItem(i, 1, it_p)
            self.table_extras.setCellWidget(
                i, 2,
                self._celda_acciones(
                    lambda _, eid=r["id"], nom=r["nombre"], pr=r["precio"]: self._editar_extra(eid, nom, pr),
                    lambda _, eid=r["id"], nom=r["nombre"]: self._borrar_extra(eid, nom),
                ),
            )

    def _agregar_extra(self):
        dlg = _SimplePriceDialog(self, "Nuevo extra")
        if dlg.exec():
            nombre, precio, _ = dlg.values()
            conn = get_connection()
            try:
                conn.execute("INSERT INTO extras (nombre, precio) VALUES (?,?)", (nombre, precio))
                conn.commit()
                self._notificar_cambio()
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, "Error", f"No se pudo crear el extra: {e}")
            finally:
                conn.close()

    def _editar_extra(self, eid, nombre, precio):
        dlg = _SimplePriceDialog(self, "Editar extra", nombre=nombre, precio=precio)
        if dlg.exec():
            nuevo_nom, nuevo_pr, _ = dlg.values()
            conn = get_connection()
            try:
                conn.execute("UPDATE extras SET nombre=?, precio=? WHERE id=?", (nuevo_nom, nuevo_pr, eid))
                conn.commit()
                self._notificar_cambio()
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, "Error", f"No se pudo editar el extra: {e}")
            finally:
                conn.close()

    def _borrar_extra(self, eid, nombre):
        if QMessageBox.question(
            self, "Eliminar extra", f"¿Eliminar \"{nombre}\"?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_extra_safely(eid)
            self._notificar_cambio()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")

    # ==================================================================
    # TAB 4: ACOMPAÑAMIENTOS
    # ==================================================================
    def _crear_tab_acompanamientos(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        bar = QHBoxLayout()
        lbl = QLabel("Guarniciones y acompañamientos (Papas, Nachos, etc.).")
        lbl.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        btn_add = QPushButton("+ Agregar acompañamiento")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._agregar_side)
        bar.addWidget(lbl)
        bar.addStretch()
        bar.addWidget(btn_add)
        lay.addLayout(bar)

        self.table_sides = self._config_tabla(["Acompañamiento", "Precio ref.", "Acciones"])
        lay.addWidget(self.table_sides)
        return w

    def _cargar_acompanamientos(self):
        conn = get_connection()
        filas = conn.execute("SELECT id, nombre, precio FROM combo_sides ORDER BY precio DESC, nombre").fetchall()
        conn.close()
        self.table_sides.clearContents()
        self.table_sides.setRowCount(0)
        self.table_sides.setRowCount(len(filas))
        for i, r in enumerate(filas):
            self.table_sides.setItem(i, 0, QTableWidgetItem(r["nombre"]))
            it_p = QTableWidgetItem(format_money(r["precio"]))
            it_p.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table_sides.setItem(i, 1, it_p)
            self.table_sides.setCellWidget(
                i, 2,
                self._celda_acciones(
                    lambda _, sid=r["id"], nom=r["nombre"], pr=r["precio"]: self._editar_side(sid, nom, pr),
                    lambda _, sid=r["id"], nom=r["nombre"]: self._borrar_side(sid, nom),
                ),
            )

    def _agregar_side(self):
        dlg = _SimplePriceDialog(self, "Nuevo acompañamiento")
        if dlg.exec():
            nombre, precio, _ = dlg.values()
            conn = get_connection()
            try:
                conn.execute("INSERT INTO combo_sides (nombre, precio) VALUES (?,?)", (nombre, precio))
                conn.commit()
                self._notificar_cambio()
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, "Error", f"No se pudo crear: {e}")
            finally:
                conn.close()

    def _editar_side(self, sid, nombre, precio):
        dlg = _SimplePriceDialog(self, "Editar acompañamiento", nombre=nombre, precio=precio)
        if dlg.exec():
            nuevo_nom, nuevo_pr, _ = dlg.values()
            conn = get_connection()
            try:
                conn.execute("UPDATE combo_sides SET nombre=?, precio=? WHERE id=?", (nuevo_nom, nuevo_pr, sid))
                conn.commit()
                self._notificar_cambio()
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, "Error", f"No se pudo editar: {e}")
            finally:
                conn.close()

    def _borrar_side(self, sid, nombre):
        if QMessageBox.question(
            self, "Eliminar acompañamiento", f"¿Eliminar \"{nombre}\"?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_side_safely(sid)
            self._notificar_cambio()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")

    # ==================================================================
    # TAB 5: BEBIDAS
    # ==================================================================
    def _crear_tab_bebidas(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        bar = QHBoxLayout()
        lbl = QLabel("Bebidas disponibles para sumar al pedido o combo.")
        lbl.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        btn_add = QPushButton("+ Agregar bebida")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._agregar_bebida)
        bar.addWidget(lbl)
        bar.addStretch()
        bar.addWidget(btn_add)
        lay.addLayout(bar)

        self.table_bebidas = self._config_tabla(["Bebida", "Subcategoría", "Precio", "Acciones"])
        lay.addWidget(self.table_bebidas)
        return w

    def _cargar_bebidas(self):
        conn = get_connection()
        filas = conn.execute(
            "SELECT id, nombre, precio, COALESCE(categoria, 'GASEOSAS') AS categoria "
            "FROM combo_drinks ORDER BY categoria, nombre COLLATE NOCASE"
        ).fetchall()
        conn.close()
        self.table_bebidas.clearContents()
        self.table_bebidas.setRowCount(0)
        self.table_bebidas.setRowCount(len(filas))
        for i, r in enumerate(filas):
            self.table_bebidas.setItem(i, 0, QTableWidgetItem(r["nombre"]))
            it_c = QTableWidgetItem(r["categoria"])
            it_c.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_bebidas.setItem(i, 1, it_c)
            it_p = QTableWidgetItem(format_money(r["precio"]))
            it_p.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table_bebidas.setItem(i, 2, it_p)
            self.table_bebidas.setCellWidget(
                i, 3,
                self._celda_acciones(
                    lambda _, did=r["id"], nom=r["nombre"], pr=r["precio"], cat=r["categoria"]:
                        self._editar_bebida(did, nom, pr, cat),
                    lambda _, did=r["id"], nom=r["nombre"]: self._borrar_bebida(did, nom),
                ),
            )

    def _agregar_bebida(self):
        dlg = _SimplePriceDialog(self, "Nueva bebida", categoria="GASEOSAS", categorias=["GASEOSAS", "OTROS"])
        if dlg.exec():
            nombre, precio, cat = dlg.values()
            conn = get_connection()
            try:
                conn.execute(
                    "INSERT INTO combo_drinks (nombre, precio, categoria) VALUES (?,?,?)",
                    (nombre, precio, cat),
                )
                conn.commit()
                self._notificar_cambio()
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, "Error", f"No se pudo crear la bebida: {e}")
            finally:
                conn.close()

    def _editar_bebida(self, did, nombre, precio, cat):
        dlg = _SimplePriceDialog(
            self, "Editar bebida", nombre=nombre, precio=precio,
            categoria=cat, categorias=["GASEOSAS", "OTROS"],
        )
        if dlg.exec():
            nuevo_nom, nuevo_pr, nuevo_cat = dlg.values()
            conn = get_connection()
            try:
                conn.execute(
                    "UPDATE combo_drinks SET nombre=?, precio=?, categoria=? WHERE id=?",
                    (nuevo_nom, nuevo_pr, nuevo_cat, did),
                )
                conn.commit()
                self._notificar_cambio()
            except Exception as e:
                conn.rollback()
                QMessageBox.warning(self, "Error", f"No se pudo editar la bebida: {e}")
            finally:
                conn.close()

    def _borrar_bebida(self, did, nombre):
        if QMessageBox.question(
            self, "Eliminar bebida", f"¿Eliminar \"{nombre}\"?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_drink_safely(did)
            self._notificar_cambio()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")
