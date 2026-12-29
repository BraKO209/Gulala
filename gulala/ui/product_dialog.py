from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox, QPushButton,
    QScrollArea, QWidget, QGridLayout, QMessageBox, QTextEdit,
    QDialogButtonBox, QFrame, QInputDialog,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import get_connection, delete_ingredient_safely
from config import (
    COLOR_ORANGE, COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER,
    COLOR_BROWN, COLOR_BROWN_MUTED, COLOR_PELIGRO, COLOR_PELIGRO_SOFT,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS,
)


class ProductDialog(QDialog):
    """Ventana modal para crear o editar un producto con gestión libre de ingredientes."""

    ingredientes_modificados = pyqtSignal()

    def __init__(self, parent=None, product_id=None):
        super().__init__(parent)
        self.product_id = product_id
        self.setWindowTitle("Nuevo producto" if product_id is None else "Editar producto")
        self.setMinimumSize(680, 620)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_widget = QWidget()
        main_lay = QVBoxLayout(form_widget)
        main_lay.setSpacing(14)

        # ----- Datos principales en orden lógico -----
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setSpacing(10)

        self.edit_nombre = QLineEdit()
        self.edit_nombre.setPlaceholderText("Ej: BURRITO CLÁSICO")

        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self.combo_categoria = QComboBox()
        btn_new_cat = QPushButton("+")
        btn_new_cat.setFixedSize(34, 34)
        btn_new_cat.setToolTip("Crear nueva categoría")
        btn_new_cat.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_new_cat.setStyleSheet(BTN_SECONDARY_QSS)
        btn_new_cat.clicked.connect(self._agregar_categoria)
        cat_row.addWidget(self.combo_categoria, stretch=1)
        cat_row.addWidget(btn_new_cat)

        self.edit_precio_papas = QDoubleSpinBox()
        self.edit_precio_papas.setRange(0, 999999)
        self.edit_precio_papas.setDecimals(0)
        self.edit_precio_papas.setPrefix("$ ")

        self.edit_precio_nachos = QDoubleSpinBox()
        self.edit_precio_nachos.setRange(0, 999999)
        self.edit_precio_nachos.setDecimals(0)
        self.edit_precio_nachos.setPrefix("$ ")

        self.spin_puntos = QSpinBox()
        self.spin_puntos.setRange(0, 9999)
        self.spin_puntos.setValue(10)

        self.edit_descripcion = QTextEdit()
        self.edit_descripcion.setMaximumHeight(64)
        self.edit_descripcion.setPlaceholderText("Descripción breve del producto...")

        self.check_activo = QCheckBox("Activo en menú de ventas")
        self.check_activo.setChecked(True)
        self.check_proteina = QCheckBox("Tiene opción de proteína (carne / pollo / mixto / vegetariano)")
        self.check_proteina.setChecked(True)
        self.check_combo_doble = QCheckBox(
            "Es combo / promo multiparte (permite elegir y personalizar 2 o más burritos/productos)"
        )
        self.check_combo_doble.setChecked(False)

        combo_cant_row = QHBoxLayout()
        combo_cant_row.setSpacing(8)
        self.lbl_combo_cant = QLabel("Cantidad de burritos/productos incluidos:")
        self.lbl_combo_cant.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        self.spin_combo_cant = QSpinBox()
        self.spin_combo_cant.setRange(2, 20)
        self.spin_combo_cant.setValue(2)
        self.spin_combo_cant.setFixedWidth(72)
        self.spin_combo_cant.setEnabled(False)
        combo_cant_row.addWidget(self.lbl_combo_cant)
        combo_cant_row.addWidget(self.spin_combo_cant)
        combo_cant_row.addStretch()

        self.check_combo_doble.toggled.connect(self.spin_combo_cant.setEnabled)
        self.combo_categoria.currentTextChanged.connect(self._auto_marcar_combo_por_categoria)

        form.addRow("Nombre *:", self.edit_nombre)
        form.addRow("Categoría *:", cat_row)
        form.addRow("Precio con papas ($):", self.edit_precio_papas)
        form.addRow("Precio con nachos ($):", self.edit_precio_nachos)
        form.addRow("Puntos:", self.spin_puntos)
        form.addRow("Descripción:", self.edit_descripcion)
        form.addRow("", self.check_activo)
        form.addRow("", self.check_proteina)
        form.addRow("", self.check_combo_doble)
        form.addRow("", combo_cant_row)
        main_lay.addLayout(form)

        # ----- Sección Receta / Ingredientes (crear + marcar + eliminar) -----
        ing_box = QFrame()
        ing_box.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
            }}
        """)
        ing_box_lay = QVBoxLayout(ing_box)
        ing_box_lay.setContentsMargins(14, 12, 14, 12)
        ing_box_lay.setSpacing(10)

        ing_head = QHBoxLayout()
        lbl_receta = QLabel("RECETA / INGREDIENTES")
        lbl_receta.setStyleSheet(
            f"font-size: 13px; font-weight: 900; color: {COLOR_BROWN}; border: none; background: transparent;"
        )
        btn_all = QPushButton("Marcar todos")
        btn_none = QPushButton("Desmarcar")
        for b in (btn_all, btn_none):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: #FFFFFF;
                    color: {COLOR_BROWN};
                    border: 1px solid {COLOR_BORDER};
                    border-radius: 6px;
                    padding: 3px 9px;
                    font-size: 11px;
                    font-weight: 700;
                }}
                QPushButton:hover {{ background: {COLOR_CREAM}; border-color: {COLOR_ORANGE}; }}
            """)
        btn_all.clicked.connect(lambda: self._marcar_todos(True))
        btn_none.clicked.connect(lambda: self._marcar_todos(False))
        ing_head.addWidget(lbl_receta)
        ing_head.addStretch()
        ing_head.addWidget(btn_all)
        ing_head.addWidget(btn_none)
        ing_box_lay.addLayout(ing_head)

        lbl_hint = QLabel(
            "Los marcados aparecerán preseleccionados en la venta. "
            "Usá ✕ para eliminar cualquier ingrediente del catálogo."
        )
        lbl_hint.setStyleSheet(
            f"font-size: 11px; color: {COLOR_BROWN_MUTED}; border: none; background: transparent;"
        )
        lbl_hint.setWordWrap(True)
        ing_box_lay.addWidget(lbl_hint)

        self.ing_grid = QGridLayout()
        self.ing_grid.setSpacing(8)
        ing_box_lay.addLayout(self.ing_grid)

        # Input para crear ingrediente nuevo (Enter agrega sin cerrar el modal)
        new_ing_layout = QHBoxLayout()
        new_ing_layout.setSpacing(8)
        self.edit_new_ing = QLineEdit()
        self.edit_new_ing.setPlaceholderText("Nombre del nuevo ingrediente (Enter para agregar)...")
        self.edit_new_ing.returnPressed.connect(self._add_new_ingredient)

        btn_add_ing = QPushButton("+ Agregar")
        btn_add_ing.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_ing.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add_ing.clicked.connect(self._add_new_ingredient)
        btn_add_ing.setAutoDefault(False)
        btn_add_ing.setDefault(False)

        new_ing_layout.addWidget(self.edit_new_ing, stretch=1)
        new_ing_layout.addWidget(btn_add_ing)
        ing_box_lay.addLayout(new_ing_layout)

        main_lay.addWidget(ing_box)
        scroll.setWidget(form_widget)
        root.addWidget(scroll, stretch=1)

        # Botones guardar / cancelar
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        btn_save = buttons.button(QDialogButtonBox.StandardButton.Save)
        btn_cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        btn_save.setText("Guardar producto")
        btn_cancel.setText("Cancelar")
        btn_save.setStyleSheet(BTN_PRIMARY_QSS)
        btn_cancel.setStyleSheet(BTN_SECONDARY_QSS)
        btn_save.setAutoDefault(False)
        btn_save.setDefault(False)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.ing_checkboxes = {}
        self._cargar_categorias()
        self._reconstruir_ingredientes(checked_ids=set())

        if product_id:
            self._load_product()

    # ------------------------------------------------------------------
    def _cargar_categorias(self, select_id=None):
        self.combo_categoria.clear()
        conn = get_connection()
        cats = conn.execute("SELECT id, nombre FROM categories ORDER BY nombre").fetchall()
        conn.close()
        for c in cats:
            self.combo_categoria.addItem(c["nombre"], c["id"])
        if select_id is not None:
            idx = self.combo_categoria.findData(select_id)
            if idx >= 0:
                self.combo_categoria.setCurrentIndex(idx)

    def _agregar_categoria(self):
        nombre, ok = QInputDialog.getText(self, "Nueva categoría", "Nombre de la categoría:")
        if not ok:
            return
        nombre = nombre.strip().upper()
        if not nombre:
            return
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO categories (nombre) VALUES (?)", (nombre,))
            cid = cur.lastrowid
            conn.commit()
            self._cargar_categorias(select_id=cid)
            self.ingredientes_modificados.emit()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo crear la categoría: {e}")
        finally:
            conn.close()

    # ------------------------------------------------------------------
    def _reconstruir_ingredientes(self, checked_ids=None):
        if checked_ids is None:
            checked_ids = {iid for iid, cb in self.ing_checkboxes.items() if cb.isChecked()}

        while self.ing_grid.count():
            item = self.ing_grid.takeAt(0)
            w = item.widget() if item else None
            if w is not None:
                w.deleteLater()

        conn = get_connection()
        filas = conn.execute("SELECT id, nombre FROM ingredients ORDER BY nombre COLLATE NOCASE").fetchall()
        conn.close()

        self.ing_checkboxes = {}
        cols = 3
        for i, ing in enumerate(filas):
            chip = QFrame()
            chip.setStyleSheet(f"""
                QFrame {{
                    background: #FFFFFF;
                    border: 1px solid {COLOR_BORDER};
                    border-radius: 7px;
                }}
            """)
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(7, 4, 4, 4)
            cl.setSpacing(4)

            cb = QCheckBox(ing["nombre"])
            cb.setChecked(ing["id"] in checked_ids)
            cb.setStyleSheet(f"color: {COLOR_BROWN}; font-size: 12px; font-weight: 600; border: none;")

            btn_del = QPushButton("✕")
            btn_del.setFixedSize(20, 20)
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setToolTip(f"Eliminar \"{ing['nombre']}\" del catálogo")
            btn_del.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {COLOR_BROWN_MUTED};
                    border: none;
                    border-radius: 4px;
                    font-size: 11px;
                    font-weight: 900;
                    padding: 0;
                }}
                QPushButton:hover {{ background: {COLOR_PELIGRO_SOFT}; color: {COLOR_PELIGRO}; }}
            """)
            btn_del.clicked.connect(
                lambda _, iid=ing["id"], nom=ing["nombre"]: self._delete_ingredient(iid, nom)
            )

            cl.addWidget(cb, stretch=1)
            cl.addWidget(btn_del)
            self.ing_checkboxes[ing["id"]] = cb
            self.ing_grid.addWidget(chip, i // cols, i % cols)

    def _marcar_todos(self, estado):
        for cb in self.ing_checkboxes.values():
            cb.setChecked(estado)

    def _add_new_ingredient(self):
        nombre = self.edit_new_ing.text().strip()
        if not nombre:
            return
        checked_ids = {iid for iid, cb in self.ing_checkboxes.items() if cb.isChecked()}
        conn = get_connection()
        cur = conn.cursor()
        try:
            existe = cur.execute(
                "SELECT id FROM ingredients WHERE LOWER(nombre)=LOWER(?)", (nombre,)
            ).fetchone()
            if existe:
                checked_ids.add(existe["id"])
                self.edit_new_ing.clear()
                self._reconstruir_ingredientes(checked_ids)
                return
            cur.execute("INSERT INTO ingredients (nombre) VALUES (?)", (nombre,))
            ing_id = cur.lastrowid
            conn.commit()
            checked_ids.add(ing_id)
            self.edit_new_ing.clear()
            self._reconstruir_ingredientes(checked_ids)
            self.ingredientes_modificados.emit()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo crear el ingrediente: {e}")
        finally:
            conn.close()

    def _delete_ingredient(self, ing_id, nombre):
        reply = QMessageBox.question(
            self,
            "Eliminar ingrediente",
            f"¿Eliminar \"{nombre}\" del catálogo?\n"
            "Se quitará de los productos que lo usen (las ventas anteriores conservan su monto).",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            checked_ids = {
                iid for iid, cb in self.ing_checkboxes.items()
                if cb.isChecked() and iid != ing_id
            }
            delete_ingredient_safely(ing_id)
            self._reconstruir_ingredientes(checked_ids)
            self.ingredientes_modificados.emit()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo eliminar: {e}")

    # ------------------------------------------------------------------
    def _auto_marcar_combo_por_categoria(self, cat_texto: str):
        if self.product_id is None:
            up = (cat_texto or "").upper()
            if "COMBO" in up or "PROMO" in up:
                self.check_combo_doble.setChecked(True)

    def _load_product(self):
        conn = get_connection()
        cur = conn.cursor()
        p = cur.execute("SELECT * FROM products WHERE id=?", (self.product_id,)).fetchone()
        if not p:
            conn.close()
            return

        self.edit_nombre.setText(p["nombre"] or "")
        idx = self.combo_categoria.findData(p["category_id"])
        if idx >= 0:
            self.combo_categoria.setCurrentIndex(idx)
        self.edit_precio_papas.setValue(p["precio_con_papas"] or 0)
        self.edit_precio_nachos.setValue(p["precio_con_nachos"] or 0)
        self.spin_puntos.setValue(p["puntos"] or 0)
        self.edit_descripcion.setText(p["descripcion"] or "")
        self.check_activo.setChecked(bool(p["activo"]))
        self.check_proteina.setChecked(bool(p["tiene_opcion_proteina"]))
        es_cd = p["es_combo_doble"] if "es_combo_doble" in p.keys() else 0
        self.check_combo_doble.setChecked(bool(es_cd))
        cant_c = p["cantidad_items_combo"] if "cantidad_items_combo" in p.keys() and p["cantidad_items_combo"] else 2
        self.spin_combo_cant.setValue(max(2, min(20, int(cant_c))))
        self.spin_combo_cant.setEnabled(bool(es_cd))

        rec_ings = cur.execute(
            "SELECT ingredient_id FROM product_ingredients WHERE product_id=?", (self.product_id,)
        ).fetchall()
        rec_ids = {r["ingredient_id"] for r in rec_ings}
        conn.close()

        for ing_id, cb in self.ing_checkboxes.items():
            cb.setChecked(ing_id in rec_ids)

    # ------------------------------------------------------------------
    def _save(self):
        nombre = self.edit_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Error", "El nombre es obligatorio.")
            return

        cat_id = self.combo_categoria.currentData()
        precio_papas = int(self.edit_precio_papas.value())
        precio_nachos = int(self.edit_precio_nachos.value())
        puntos = self.spin_puntos.value()
        descripcion = self.edit_descripcion.toPlainText().strip()
        activo = 1 if self.check_activo.isChecked() else 0
        proteina = 1 if self.check_proteina.isChecked() else 0
        combo_doble = 1 if self.check_combo_doble.isChecked() else 0
        cant_combo = int(self.spin_combo_cant.value()) if combo_doble else 2

        conn = get_connection()
        cur = conn.cursor()
        try:
            if self.product_id:
                cur.execute(
                    """
                    UPDATE products
                    SET nombre=?, category_id=?, precio_con_papas=?, precio_con_nachos=?,
                        puntos=?, descripcion=?, activo=?, tiene_opcion_proteina=?,
                        es_combo_doble=?, cantidad_items_combo=?
                    WHERE id=?
                    """,
                    (nombre, cat_id, precio_papas, precio_nachos, puntos,
                     descripcion, activo, proteina, combo_doble, cant_combo, self.product_id),
                )
                cur.execute("DELETE FROM product_ingredients WHERE product_id=?", (self.product_id,))
            else:
                cur.execute(
                    """
                    INSERT INTO products
                        (nombre, category_id, precio_con_papas, precio_con_nachos, puntos,
                         descripcion, activo, tiene_opcion_proteina, es_combo_doble, cantidad_items_combo)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                    """,
                    (nombre, cat_id, precio_papas, precio_nachos, puntos,
                     descripcion, activo, proteina, combo_doble, cant_combo),
                )
                self.product_id = cur.lastrowid

            for ing_id, cb in self.ing_checkboxes.items():
                if cb.isChecked():
                    cur.execute(
                        "INSERT OR IGNORE INTO product_ingredients (product_id, ingredient_id) VALUES (?,?)",
                        (self.product_id, ing_id),
                    )

            conn.commit()
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.warning(self, "Error", f"No se pudo guardar el producto: {e}")
        finally:
            conn.close()
