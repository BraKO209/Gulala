from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QScrollArea, QWidget, QGridLayout, QCheckBox,
    QMessageBox, QFrame, QRadioButton, QButtonGroup, QPushButton,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication

from database.connection import get_connection
from config import (
    COLOR_ORANGE, COLOR_ORANGE_HOVER, COLOR_YELLOW, COLOR_YELLOW_SOFT,
    COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_BROWN, COLOR_BROWN_MUTED, format_money,
)


_OPCION_QSS = f"""
QCheckBox, QRadioButton {{
    font-size: 12px;
    font-weight: 700;
    spacing: 6px;
    padding: 6px 10px;
    border: 1.5px solid {COLOR_BORDER};
    border-radius: 7px;
    background: #FFFFFF;
    color: {COLOR_BROWN};
}}
QCheckBox:hover, QRadioButton:hover {{ border-color: {COLOR_ORANGE}; }}
QCheckBox:checked, QRadioButton:checked {{
    background: {COLOR_CREAM};
    border-color: {COLOR_ORANGE};
    color: {COLOR_BROWN};
}}
QCheckBox::indicator {{
    width: 15px; height: 15px;
    border: 2px solid {COLOR_BORDER_STRONG};
    border-radius: 4px;
    background: #FFFFFF;
}}
QCheckBox::indicator:checked {{ background: {COLOR_ORANGE}; border-color: {COLOR_ORANGE}; }}
QRadioButton::indicator {{
    width: 14px; height: 14px;
    border-radius: 7px;
    border: 2px solid {COLOR_BORDER_STRONG};
    background: #FFFFFF;
}}
QRadioButton::indicator:checked {{ background: {COLOR_ORANGE}; border: 4px solid {COLOR_YELLOW_SOFT}; }}
"""


class ProductCustomizerDialog(QDialog):
    """Modal de personalización de un producto con la paleta de marca GULALA."""

    def __init__(
        self,
        parent=None,
        product_id=None,
        is_combo=False,
        modo_parte_combo=False,
        titulo_parte="",
        estado_previo=None,
    ):
        super().__init__(parent)
        self.product_id = product_id
        self.is_combo = is_combo
        self.modo_parte_combo = modo_parte_combo
        self.titulo_parte = titulo_parte
        self.estado_previo = estado_previo or {}
        self.solicito_combo_doble = False
        self.setWindowTitle(titulo_parte or "Opciones y Complementos")
        self.setModal(True)

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            w = min(660, max(440, avail.width() - 60))
            h = min(740, max(420, avail.height() - 70))
            self.resize(w, h)
            self.move(
                avail.x() + (avail.width() - w) // 2,
                avail.y() + (avail.height() - h) // 2,
            )
        else:
            self.resize(660, 720)
        self.setStyleSheet(_OPCION_QSS)

        self.product = None
        self.ingredientes_receta = []
        self.ing_nombres = {}
        self.sides = {}
        self.drinks = {}
        self.extras = {}
        self._cargar_datos()

        if not self.product:
            QMessageBox.warning(self, "Error", "No se pudo cargar el producto.")
            self.reject()
            return

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        # ---------- Header Brown + Yellow/Orange ----------
        header = QFrame()
        header.setStyleSheet(
            f"QFrame {{ background: {COLOR_BROWN}; border-bottom: 4px solid {COLOR_ORANGE}; border-radius: 10px; }}"
        )
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 12, 10, 12)
        col = QVBoxLayout()
        col.setSpacing(1)
        lbl_nombre = QLabel(
            f"{self.titulo_parte} — {self.product['nombre']}"
            if self.modo_parte_combo and self.titulo_parte
            else self.product["nombre"]
        )
        lbl_nombre.setStyleSheet(
            f"color: {COLOR_YELLOW}; font-size: 20px; font-weight: 900; background: transparent; border: none;"
        )
        lbl_sub = QLabel(
            "Personalizá proteína, ingredientes, extras y nota para esta parte del combo"
            if self.modo_parte_combo
            else "Opciones y Complementos"
        )
        lbl_sub.setStyleSheet(
            f"color: {COLOR_CREAM}; font-size: 12px; font-weight: 600; background: transparent; border: none;"
        )
        col.addWidget(lbl_nombre)
        col.addWidget(lbl_sub)
        hl.addLayout(col)
        hl.addStretch()

        btn_close = QPushButton("✕")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setFixedSize(32, 32)
        btn_close.setStyleSheet(f"""
            QPushButton {{
                color: {COLOR_CREAM};
                background: transparent;
                border: none;
                font-size: 18px;
                font-weight: 800;
            }}
            QPushButton:hover {{ background: rgba(255,255,255,0.16); border-radius: 6px; }}
        """)
        btn_close.clicked.connect(self.reject)
        hl.addWidget(btn_close)
        root.addWidget(header)

        # ---------- Precio unitario ----------
        self.lbl_precio = QLabel()
        self.lbl_precio.setStyleSheet(
            f"font-size: 16px; font-weight: 900; color: {COLOR_ORANGE}; padding-left: 2px;"
        )
        root.addWidget(self.lbl_precio)

        # ---------- Cuerpo scrollable ----------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(f"QScrollArea {{ background: #FFF8F2; border: none; }}")
        inner = QWidget()
        inner.setStyleSheet("background: #FFF8F2;")
        inner_lay = QVBoxLayout(inner)
        inner_lay.setContentsMargins(2, 2, 8, 2)
        inner_lay.setSpacing(14)

        # ----- INGREDIENTES -----
        sec_ing = self._seccion(inner_lay, "INGREDIENTES")

        self.proteina_group = None
        if self.product["tiene_opcion_proteina"] and (not self.is_combo or self.modo_parte_combo):
            self.proteina_group = QButtonGroup(self)
            grid_prot = QGridLayout()
            grid_prot.setHorizontalSpacing(10)
            grid_prot.setVerticalSpacing(8)
            prot_prev = (self.estado_previo.get("opcion_proteina") or "").strip().upper()
            for i, txt in enumerate(["CARNE", "POLLO", "MIXTO", "VEGETARIANO"]):
                rb = QRadioButton(txt)
                self.proteina_group.addButton(rb)
                grid_prot.addWidget(rb, 0, i)
                if prot_prev and txt == prot_prev:
                    rb.setChecked(True)
            if not self.proteina_group.checkedButton() and self.proteina_group.buttons():
                self.proteina_group.buttons()[0].setChecked(True)
            sec_ing.addLayout(grid_prot)

        self.ing_checks = {}
        excl_prev = set(self.estado_previo.get("excluded_ingredient_ids") or [])
        if self.ingredientes_receta:
            grid = QGridLayout()
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(8)
            for i, ing in enumerate(self.ingredientes_receta):
                cb = QCheckBox(ing["nombre"].upper())
                cb.setChecked(ing["id"] not in excl_prev)
                self.ing_checks[ing["id"]] = cb
                grid.addWidget(cb, i // 3, i % 3)
            sec_ing.addLayout(grid)
        else:
            sin_ing = QLabel("Este producto no tiene ingredientes configurados.")
            sin_ing.setStyleSheet(f"color: {COLOR_BROWN_MUTED}; font-size: 12px; font-style: italic;")
            sec_ing.addWidget(sin_ing)

        # ----- ACOMPAÑAMIENTO -----
        self.side_group = None
        if self.sides and not self.modo_parte_combo:
            sec_side = self._seccion(inner_lay, "ACOMPAÑAMIENTO")
            self.side_group = QButtonGroup(self)
            grid_side = QGridLayout()
            grid_side.setHorizontalSpacing(10)
            grid_side.setVerticalSpacing(8)
            for i, (sid, s) in enumerate(self.sides.items()):
                rb = QRadioButton(s["nombre"].upper())
                self.side_group.addButton(rb, sid)
                grid_side.addWidget(rb, i // 3, i % 3)
                if s["nombre"].lower() == "papas":
                    rb.setChecked(True)
            if not self.side_group.checkedButton() and self.side_group.buttons():
                self.side_group.buttons()[0].setChecked(True)
            sec_side.addLayout(grid_side)

        # ----- EXTRAS -----
        self.extra_checks = {}
        ext_prev = {e["id"] for e in (self.estado_previo.get("extras") or []) if isinstance(e, dict) and "id" in e}
        if self.extras:
            sec_extra = self._seccion(inner_lay, "EXTRAS")
            grid_extra = QGridLayout()
            grid_extra.setHorizontalSpacing(10)
            grid_extra.setVerticalSpacing(8)
            for i, (eid, e) in enumerate(self.extras.items()):
                txt = f"{e['nombre'].upper()} (+{format_money(e['precio'])})"
                cb = QCheckBox(txt)
                if eid in ext_prev:
                    cb.setChecked(True)
                self.extra_checks[eid] = cb
                grid_extra.addWidget(cb, i // 2, i % 2)
            sec_extra.addLayout(grid_extra)

        # ----- BEBIDAS -----
        self.drink_group = QButtonGroup(self)
        if self.drinks and not self.modo_parte_combo:
            sec_beb = self._seccion(inner_lay, "BEBIDAS")
            rb_sin = QRadioButton("SIN BEBIDA")
            rb_sin.setChecked(True)
            self.drink_group.addButton(rb_sin, -1)

            por_categoria = {}
            for did, d in self.drinks.items():
                por_categoria.setdefault(d.get("categoria") or "GASEOSAS", []).append((did, d))

            primera = True
            for cat in ["GASEOSAS", "OTROS"] + [c for c in por_categoria if c not in ("GASEOSAS", "OTROS")]:
                if cat not in por_categoria:
                    continue
                sub = QLabel(cat)
                sub.setStyleSheet(
                    f"color: {COLOR_BROWN_MUTED}; font-weight: 800; font-size: 10px; letter-spacing: 1px;"
                )
                sec_beb.addWidget(sub)
                grid_beb = QGridLayout()
                grid_beb.setHorizontalSpacing(10)
                grid_beb.setVerticalSpacing(8)
                idx_pos = 0
                if primera:
                    grid_beb.addWidget(rb_sin, 0, 0)
                    idx_pos = 1
                    primera = False
                for did, d in por_categoria[cat]:
                    rb = QRadioButton(f"{d['nombre'].upper()} (+{format_money(d['precio'])})")
                    self.drink_group.addButton(rb, did)
                    grid_beb.addWidget(rb, idx_pos // 3, idx_pos % 3)
                    idx_pos += 1
                sec_beb.addLayout(grid_beb)

        inner_lay.addStretch()
        scroll.setWidget(inner)
        root.addWidget(scroll, stretch=1)

        # ---------- Cantidad (+/-) + nota ----------
        linea = QHBoxLayout()
        self._qty = 1

        lbl_qty = QLabel("Cantidad:")
        lbl_qty.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {COLOR_BROWN};")

        qty_btn_qss = f"""
            QPushButton {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
                border: 2px solid {COLOR_BORDER_STRONG};
                border-radius: 8px;
                font-size: 18px;
                font-weight: 900;
                min-width: 38px;
                min-height: 34px;
                padding: 0px;
            }}
            QPushButton:hover {{ background: {COLOR_YELLOW_SOFT}; border-color: {COLOR_ORANGE}; }}
            QPushButton:pressed {{ background: {COLOR_YELLOW}; }}
        """

        btn_menos = QPushButton("−")
        btn_menos.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_menos.setStyleSheet(qty_btn_qss)

        self.lbl_qty_valor = QLabel("1")
        self.lbl_qty_valor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_qty_valor.setStyleSheet(
            f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN}; min-width: 34px;"
        )

        btn_mas = QPushButton("+")
        btn_mas.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_mas.setStyleSheet(qty_btn_qss)

        def _cambiar_qty(delta):
            self._qty = max(1, min(99, self._qty + delta))
            self.lbl_qty_valor.setText(str(self._qty))
            self._actualizar_precio()

        btn_menos.clicked.connect(lambda: _cambiar_qty(-1))
        btn_mas.clicked.connect(lambda: _cambiar_qty(1))

        self.edit_nota = QLineEdit()
        self.edit_nota.setPlaceholderText("Nota de cocina para este ítem...")
        if self.estado_previo.get("nota_cocina"):
            self.edit_nota.setText(self.estado_previo["nota_cocina"])

        if not self.modo_parte_combo:
            linea.addWidget(lbl_qty)
            linea.addWidget(btn_menos)
            linea.addWidget(self.lbl_qty_valor)
            linea.addWidget(btn_mas)
            linea.addSpacing(10)
        else:
            lbl_qty.hide()
            btn_menos.hide()
            self.lbl_qty_valor.hide()
            btn_mas.hide()
        linea.addWidget(self.edit_nota, stretch=1)
        root.addLayout(linea)

        # Opción directa para armar un combo/promo de 2 burritos desde la ventana
        if not self.modo_parte_combo:
            btn_combo_2 = QPushButton("🌯🌯  Armar como Combo / Promo (elegir y personalizar 2 o más burritos)")
            btn_combo_2.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_combo_2.setStyleSheet(f"""
                QPushButton {{
                    background: {COLOR_YELLOW_SOFT};
                    color: {COLOR_BROWN};
                    border: 1.5px solid {COLOR_YELLOW};
                    border-radius: 8px;
                    padding: 7px 12px;
                    font-size: 12px;
                    font-weight: 800;
                }}
                QPushButton:hover {{ background: {COLOR_YELLOW}; border-color: {COLOR_ORANGE}; }}
            """)
            btn_combo_2.clicked.connect(self._abrir_como_combo_doble)
            root.addWidget(btn_combo_2)

        # ---------- Botones CANCELAR / CONFIRMAR ----------
        pie = QHBoxLayout()
        pie.setSpacing(10)
        btn_cancel = QPushButton("CANCELAR")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setFixedHeight(44)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: #FFFFFF;
                color: {COLOR_BROWN};
                border: 2px solid {COLOR_BORDER_STRONG};
                font-weight: 800;
                border-radius: 9px;
                font-size: 13px;
            }}
            QPushButton:hover {{ background: {COLOR_CREAM_LIGHT}; border-color: {COLOR_ORANGE}; }}
        """)
        btn_cancel.clicked.connect(self.reject)

        btn_ok = QPushButton("GUARDAR ESTA PARTE" if self.modo_parte_combo else "CONFIRMAR")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setFixedHeight(44)
        btn_ok.setStyleSheet(f"""
            QPushButton {{
                background: {COLOR_ORANGE};
                color: #FFFFFF;
                font-weight: 900;
                border-radius: 9px;
                font-size: 13px;
                border: none;
                border-bottom: 3px solid {COLOR_BROWN};
            }}
            QPushButton:hover {{ background: {COLOR_ORANGE_HOVER}; }}
        """)
        btn_ok.clicked.connect(self._accept)

        pie.addWidget(btn_cancel, stretch=1)
        pie.addWidget(btn_ok, stretch=1)
        root.addLayout(pie)

        if self.side_group:
            self.side_group.idClicked.connect(lambda _: self._actualizar_precio())
        self.drink_group.idClicked.connect(lambda _: self._actualizar_precio())
        for cb in self.extra_checks.values():
            cb.toggled.connect(lambda _: self._actualizar_precio())

        self._actualizar_precio()

    # ------------------------------------------------------------------
    def _cargar_datos(self):
        conn = get_connection()
        cur = conn.cursor()
        self.product = cur.execute(
            """
            SELECT p.id, p.nombre, p.precio_con_papas, p.precio_con_nachos,
                   p.tiene_opcion_proteina, p.descripcion, p.activo
            FROM products p WHERE p.id=?
            """,
            (self.product_id,),
        ).fetchone()
        if not self.product:
            conn.close()
            return

        self.ingredientes_receta = cur.execute(
            """
            SELECT i.id, i.nombre
            FROM ingredients i
            JOIN product_ingredients pi ON pi.ingredient_id = i.id
            WHERE pi.product_id = ?
            ORDER BY i.nombre COLLATE NOCASE
            """,
            (self.product_id,),
        ).fetchall()
        self.ing_nombres = {r["id"]: r["nombre"] for r in self.ingredientes_receta}

        for s in cur.execute("SELECT id, nombre, precio FROM combo_sides ORDER BY precio DESC").fetchall():
            self.sides[s["id"]] = {"nombre": s["nombre"], "precio": s["precio"]}

        cols_beb = [r[1] for r in cur.execute("PRAGMA table_info(combo_drinks)").fetchall()]
        if "categoria" in cols_beb:
            filas_beb = cur.execute("SELECT id, nombre, precio, categoria FROM combo_drinks ORDER BY nombre COLLATE NOCASE").fetchall()
            self.drinks = {d["id"]: {"nombre": d["nombre"], "precio": d["precio"], "categoria": d["categoria"]} for d in filas_beb}
        else:
            filas_beb = cur.execute("SELECT id, nombre, precio FROM combo_drinks ORDER BY nombre COLLATE NOCASE").fetchall()
            self.drinks = {d["id"]: {"nombre": d["nombre"], "precio": d["precio"], "categoria": "GASEOSAS"} for d in filas_beb}

        for e in cur.execute("SELECT id, nombre, precio FROM extras ORDER BY nombre COLLATE NOCASE").fetchall():
            self.extras[e["id"]] = {"nombre": e["nombre"], "precio": e["precio"]}

        conn.close()

    # ------------------------------------------------------------------
    def _chip(self, texto):
        lbl = QLabel(texto)
        lbl.setStyleSheet(f"""
            QLabel {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
                font-weight: 900;
                font-size: 11px;
                letter-spacing: 1px;
                padding: 4px 10px;
                border-radius: 5px;
                border-left: 3px solid {COLOR_ORANGE};
            }}
        """)
        return lbl

    def _seccion(self, parent_lay, titulo):
        cont = QWidget()
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(self._chip(titulo), 0, Qt.AlignmentFlag.AlignLeft)
        parent_lay.addWidget(cont)
        return lay

    # ------------------------------------------------------------------
    def _calcular_precio_unitario(self):
        base = self.product["precio_con_papas"]
        side_id = self.side_group.checkedId() if self.side_group else -1
        if side_id > 0 and side_id in self.sides:
            side = self.sides[side_id]
            if "papa" in side["nombre"].lower():
                base = self.product["precio_con_papas"]
            else:
                base = self.product["precio_con_nachos"]
                nachos_std = next(
                    (s["precio"] for s in self.sides.values()
                     if s["nombre"].strip().lower() == "nachos"),
                    None,
                )
                if nachos_std is not None and side["precio"] > nachos_std:
                    base += side["precio"] - nachos_std

        drink_id = self.drink_group.checkedId() if self.drink_group else -1
        if drink_id > 0 and drink_id in self.drinks:
            base += self.drinks[drink_id]["precio"]

        for eid, cb in self.extra_checks.items():
            if cb.isChecked() and eid in self.extras:
                base += self.extras[eid]["precio"]
        return base

    def _abrir_como_combo_doble(self):
        self.solicito_combo_doble = True
        self.reject()

    def _actualizar_precio(self):
        if self.modo_parte_combo:
            extras_tot = sum(
                self.extras[eid]["precio"]
                for eid, cb in self.extra_checks.items()
                if cb.isChecked() and eid in self.extras
            )
            if extras_tot > 0:
                self.lbl_precio.setText(f"Incluido en el combo  •  Extras de este burrito: +{format_money(extras_tot)}")
            else:
                self.lbl_precio.setText("Incluido en el combo (sin extras adicionales)")
            return

        unit = self._calcular_precio_unitario()
        if self._qty > 1:
            self.lbl_precio.setText(
                f"Unitario: {format_money(unit)}   •   Subtotal ({self._qty}): {format_money(unit * self._qty)}"
            )
        else:
            self.lbl_precio.setText(f"Precio unitario: {format_money(unit)}")

    # ------------------------------------------------------------------
    def _accept(self):
        qty = self._qty
        nota = self.edit_nota.text().strip()

        opcion_proteina = None
        if self.proteina_group:
            rb = self.proteina_group.checkedButton()
            opcion_proteina = rb.text().capitalize() if rb else "Carne"

        excluded_ids = [iid for iid, cb in self.ing_checks.items() if not cb.isChecked()]
        excluded_nombres = [self.ing_nombres[iid] for iid in excluded_ids]

        side_id = self.side_group.checkedId() if self.side_group else -1
        side_nombre = self.sides[side_id]["nombre"] if side_id in self.sides else None

        drink_id = self.drink_group.checkedId() if self.drink_group else -1
        drink_nombre = None
        drink_precio = 0
        if drink_id in self.drinks:
            drink_nombre = self.drinks[drink_id]["nombre"]
            drink_precio = self.drinks[drink_id]["precio"]

        extras_sel = [
            {"id": eid, "nombre": self.extras[eid]["nombre"], "precio": self.extras[eid]["precio"]}
            for eid, cb in self.extra_checks.items() if cb.isChecked() and eid in self.extras
        ]

        precio_unit = self._calcular_precio_unitario()

        self.result_data = {
            "product_id": self.product_id,
            "nombre": self.product["nombre"],
            "precio_unitario": precio_unit,
            "qty": qty,
            "es_manual": 0,
            "opcion_proteina": opcion_proteina,
            "excluded_ingredient_ids": excluded_ids,
            "excluded_ingredient_names": excluded_nombres,
            "added_ingredient_ids": [],
            "added_ingredient_names": [],
            "extras": extras_sel,
            "side_id": side_id,
            "side_nombre": side_nombre,
            "drink_id": drink_id,
            "drink_nombre": drink_nombre,
            "drink_precio": drink_precio,
            "nota_cocina": nota,
            "line_total": precio_unit * qty,
            "tipo": "combo" if self.is_combo else "burrito",
        }
        self.accept()
