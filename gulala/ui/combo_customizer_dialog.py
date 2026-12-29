from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QScrollArea, QWidget, QGridLayout, QCheckBox, QMessageBox, QFrame,
    QRadioButton, QButtonGroup, QPushButton,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication

from database.connection import get_connection
from ui.product_customizer_dialog import ProductCustomizerDialog, _OPCION_QSS
from config import (
    COLOR_ORANGE, COLOR_ORANGE_HOVER, COLOR_YELLOW, COLOR_YELLOW_SOFT,
    COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ACCENT_QSS,
    format_money,
)


class ComboCustomizerDialog(QDialog):
    """
    Ventana para armar un Combo o Promo de 2 burritos:
    - Permite seleccionar Burrito 1 y Burrito 2 desde el menú de burritos activos.
    - Ofrece abrir una ventana independiente de personalización (ProductCustomizerDialog)
      para cada parte del combo (Burrito 1 y Burrito 2), o abrirlas en secuencia (1 -> 2).
    - Configura acompañamiento, bebida, extras del combo, cantidad y nota general.
    """

    def __init__(self, parent=None, combo_product_id=None, default_burrito_1_id=None):
        super().__init__(parent)
        self.combo_product_id = combo_product_id
        self.default_burrito_1_id = default_burrito_1_id
        self.setWindowTitle("Armar Combo / Promo (2 Burritos)")
        self.setModal(True)

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            w = min(760, max(540, avail.width() - 60))
            h = min(760, max(500, avail.height() - 70))
            self.resize(w, h)
            self.move(
                avail.x() + (avail.width() - w) // 2,
                avail.y() + (avail.height() - h) // 2,
            )
        else:
            self.resize(740, 740)
        self.setStyleSheet(_OPCION_QSS)

        self.combo_product = None
        self.burritos = []  # lista de dicts de burritos activos
        self.sides = {}
        self.drinks = {}
        self.extras = {}
        self._partes = {1: None, 2: None}  # dict con result_data de cada parte personalizada
        self._cargar_datos()

        if not self.burritos:
            QMessageBox.warning(
                self,
                "Sin burritos",
                "No hay burritos activos en el menú para armar el combo.",
            )
            self.reject()
            return

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        # ---------- Encabezado ----------
        header = QFrame()
        header.setStyleSheet(
            f"QFrame {{ background: {COLOR_BROWN}; border-bottom: 4px solid {COLOR_ORANGE}; border-radius: 10px; }}"
        )
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 12, 10, 12)
        col = QVBoxLayout()
        col.setSpacing(1)
        titulo_combo = self.combo_product["nombre"] if self.combo_product else "COMBO / PROMO X2 BURRITOS"
        lbl_nombre = QLabel(titulo_combo)
        lbl_nombre.setStyleSheet(
            f"color: {COLOR_YELLOW}; font-size: 20px; font-weight: 900; background: transparent; border: none;"
        )
        lbl_sub = QLabel("Elegí los 2 burritos y abrí la ventana de personalización para cada parte")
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

        # ---------- Precio ----------
        self.lbl_precio = QLabel()
        self.lbl_precio.setStyleSheet(
            f"font-size: 16px; font-weight: 900; color: {COLOR_ORANGE}; padding-left: 2px;"
        )
        root.addWidget(self.lbl_precio)

        # ---------- Cuerpo scrollable ----------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: #FFF8F2; border: none; }")
        inner = QWidget()
        inner.setStyleSheet("background: #FFF8F2;")
        inner_lay = QVBoxLayout(inner)
        inner_lay.setContentsMargins(2, 2, 8, 2)
        inner_lay.setSpacing(12)

        # ---------- Tarjetas de Burrito 1 y Burrito 2 ----------
        sec_bur = self._seccion(inner_lay, "SELECCIÓN Y PERSONALIZACIÓN DE LOS 2 BURRITOS")

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)

        self.combos_burrito = {}
        self.lbls_resumen = {}
        self.lbls_estado = {}

        for num in (1, 2):
            card = QFrame()
            card.setStyleSheet(f"""
                QFrame {{
                    background: #FFFFFF;
                    border: 1.5px solid {COLOR_BORDER_STRONG};
                    border-radius: 10px;
                }}
                QLabel {{ border: none; background: transparent; }}
            """)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(8)

            top_c = QHBoxLayout()
            lbl_p = QLabel(f"BURRITO {num}")
            lbl_p.setStyleSheet(f"font-size: 13px; font-weight: 900; color: {COLOR_BROWN};")
            lbl_est = QLabel("Receta estándar")
            lbl_est.setStyleSheet(
                f"font-size: 10px; font-weight: 800; color: {COLOR_BROWN_MUTED}; "
                f"background: {COLOR_CREAM_LIGHT}; padding: 2px 8px; border-radius: 8px;"
            )
            top_c.addWidget(lbl_p)
            top_c.addStretch()
            top_c.addWidget(lbl_est)
            cl.addLayout(top_c)

            cb = QComboBox()
            for b in self.burritos:
                cb.addItem(b["nombre"], b["id"])
            if num == 1 and self.default_burrito_1_id is not None:
                idx = cb.findData(self.default_burrito_1_id)
                if idx >= 0:
                    cb.setCurrentIndex(idx)
            elif num == 2 and len(self.burritos) > 1:
                cb.setCurrentIndex(1)
            cb.currentIndexChanged.connect(lambda _i, n=num: self._on_burrito_cambiado(n))
            cl.addWidget(cb)

            btn_pers = QPushButton(f"🌯  Personalizar Burrito {num}")
            btn_pers.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_pers.setStyleSheet(BTN_PRIMARY_QSS)
            btn_pers.clicked.connect(lambda _c=False, n=num: self._personalizar_parte(n))
            cl.addWidget(btn_pers)

            lbl_res = QLabel("Con todos sus ingredientes (sin cambios).")
            lbl_res.setWordWrap(True)
            lbl_res.setStyleSheet(
                f"font-size: 11px; color: {COLOR_BROWN_MUTED}; background: {COLOR_CREAM_LIGHT}; "
                f"border-radius: 6px; padding: 6px 8px;"
            )
            cl.addWidget(lbl_res)

            self.combos_burrito[num] = cb
            self.lbls_resumen[num] = lbl_res
            self.lbls_estado[num] = lbl_est
            cards_row.addWidget(card, stretch=1)

        sec_bur.addLayout(cards_row)

        btn_ambos = QPushButton("🌯🌯  Abrir ventana de personalización para Burrito 1 y luego Burrito 2")
        btn_ambos.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ambos.setStyleSheet(BTN_ACCENT_QSS)
        btn_ambos.clicked.connect(self._personalizar_ambos_en_secuencia)
        sec_bur.addWidget(btn_ambos)

        # ----- ACOMPAÑAMIENTO DEL COMBO -----
        self.side_group = None
        if self.sides:
            sec_side = self._seccion(inner_lay, "ACOMPAÑAMIENTO DEL COMBO")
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

        # ----- EXTRAS DEL COMBO -----
        self.extra_checks = {}
        if self.extras:
            sec_extra = self._seccion(inner_lay, "EXTRAS ADICIONALES DEL COMBO")
            grid_extra = QGridLayout()
            grid_extra.setHorizontalSpacing(10)
            grid_extra.setVerticalSpacing(8)
            for i, (eid, e) in enumerate(self.extras.items()):
                txt = f"{e['nombre'].upper()} (+{format_money(e['precio'])})"
                cb = QCheckBox(txt)
                self.extra_checks[eid] = cb
                grid_extra.addWidget(cb, i // 2, i % 2)
            sec_extra.addLayout(grid_extra)

        # ----- BEBIDA DEL COMBO -----
        self.drink_group = QButtonGroup(self)
        if self.drinks:
            sec_beb = self._seccion(inner_lay, "BEBIDA")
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

        # ---------- Cantidad (+/-) + nota general ----------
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
        self.edit_nota.setPlaceholderText("Nota general del combo (opcional)...")

        linea.addWidget(lbl_qty)
        linea.addWidget(btn_menos)
        linea.addWidget(self.lbl_qty_valor)
        linea.addWidget(btn_mas)
        linea.addSpacing(10)
        linea.addWidget(self.edit_nota, stretch=1)
        root.addLayout(linea)

        # ---------- Botones CANCELAR / CONFIRMAR ----------
        pie = QHBoxLayout()
        pie.setSpacing(10)
        btn_cancel = QPushButton("CANCELAR")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setFixedHeight(44)
        btn_cancel.setStyleSheet(BTN_SECONDARY_QSS)
        btn_cancel.clicked.connect(self.reject)

        btn_ok = QPushButton("CONFIRMAR COMBO")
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

        self._actualizar_resumen_parte(1)
        self._actualizar_resumen_parte(2)
        self._actualizar_precio()

    # ------------------------------------------------------------------
    def _cargar_datos(self):
        conn = get_connection()
        cur = conn.cursor()

        if self.combo_product_id is not None:
            r = cur.execute(
                """
                SELECT p.id, p.nombre, p.precio_con_papas, p.precio_con_nachos,
                       p.tiene_opcion_proteina, p.descripcion
                FROM products p WHERE p.id=?
                """,
                (self.combo_product_id,),
            ).fetchone()
            self.combo_product = dict(r) if r else None

        # Burritos seleccionables (productos activos que NO son combos/promos dobles)
        rows_b = cur.execute(
            """
            SELECT p.id, p.nombre, p.precio_con_papas, p.precio_con_nachos,
                   p.tiene_opcion_proteina, c.nombre AS categoria,
                   IFNULL(p.es_combo_doble, 0) AS es_combo_doble
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.activo = 1
            ORDER BY p.nombre COLLATE NOCASE
            """
        ).fetchall()
        for r in rows_b:
            cat_up = (r["categoria"] or "").upper()
            nom_up = (r["nombre"] or "").upper()
            es_combo = (
                bool(r["es_combo_doble"])
                or "COMBO" in cat_up
                or "PROMO" in cat_up
                or (self.combo_product_id is not None and r["id"] == self.combo_product_id)
            )
            if not es_combo:
                self.burritos.append(dict(r))

        # Si por alguna razón no quedaron otros productos, permitir todos los activos
        if not self.burritos:
            self.burritos = [dict(r) for r in rows_b]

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

    def _burrito_por_id(self, pid: int):
        for b in self.burritos:
            if b["id"] == pid:
                return b
        return self.burritos[0] if self.burritos else None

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
    def _on_burrito_cambiado(self, num: int):
        # Si cambia de burrito, limpiar la personalización anterior de esa parte
        self._partes[num] = None
        self._actualizar_resumen_parte(num)
        self._actualizar_precio()

    def _personalizar_parte(self, num: int) -> bool:
        pid = self.combos_burrito[num].currentData()
        if pid is None:
            return False
        dlg = ProductCustomizerDialog(
            self,
            product_id=pid,
            is_combo=False,
            modo_parte_combo=True,
            titulo_parte=f"BURRITO {num} DE 2",
            estado_previo=self._partes[num],
        )
        if dlg.exec():
            self._partes[num] = dlg.result_data
            self._actualizar_resumen_parte(num)
            self._actualizar_precio()
            return True
        return False

    def _personalizar_ambos_en_secuencia(self):
        if self._personalizar_parte(1):
            self._personalizar_parte(2)

    def _descripcion_parte(self, num: int) -> str:
        pid = self.combos_burrito[num].currentData()
        b = self._burrito_por_id(pid)
        datos = self._partes[num]
        if not datos:
            prot = " (Carne)" if (b and b.get("tiene_opcion_proteina")) else ""
            return f"B{num}: {b['nombre'] if b else ''}{prot}"

        partes = [f"B{num}: {datos['nombre']}"]
        if datos.get("opcion_proteina"):
            partes[0] += f" ({datos['opcion_proteina']})"
        if datos.get("excluded_ingredient_names"):
            partes.append(f"Sin: {', '.join(datos['excluded_ingredient_names'])}")
        for ex in datos.get("extras") or []:
            partes.append(f"+Extra: {ex['nombre']}")
        if datos.get("nota_cocina"):
            partes.append(f"Nota: {datos['nota_cocina']}")
        return " | ".join(partes)

    def _actualizar_resumen_parte(self, num: int):
        datos = self._partes[num]
        if datos:
            self.lbls_estado[num].setText("✓ Personalizado")
            self.lbls_estado[num].setStyleSheet(
                f"font-size: 10px; font-weight: 800; color: #FFFFFF; "
                f"background: {COLOR_ORANGE}; padding: 2px 8px; border-radius: 8px;"
            )
            self.lbls_resumen[num].setText(self._descripcion_parte(num))
        else:
            self.lbls_estado[num].setText("Receta estándar")
            self.lbls_estado[num].setStyleSheet(
                f"font-size: 10px; font-weight: 800; color: {COLOR_BROWN_MUTED}; "
                f"background: {COLOR_CREAM_LIGHT}; padding: 2px 8px; border-radius: 8px;"
            )
            self.lbls_resumen[num].setText(
                f"{self._descripcion_parte(num)} — Con todos sus ingredientes."
            )

    def _extras_de_partes(self):
        lista = []
        for num in (1, 2):
            datos = self._partes[num]
            if datos and datos.get("extras"):
                lista.extend(datos["extras"])
        return lista

    def _calcular_precio_unitario(self):
        side_id = self.side_group.checkedId() if self.side_group else -1
        usa_papas = True
        recargo_nachos = 0
        if side_id > 0 and side_id in self.sides:
            side = self.sides[side_id]
            if "papa" not in side["nombre"].lower():
                usa_papas = False
                nachos_std = next(
                    (s["precio"] for s in self.sides.values()
                     if s["nombre"].strip().lower() == "nachos"),
                    None,
                )
                if nachos_std is not None and side["precio"] > nachos_std:
                    recargo_nachos = side["precio"] - nachos_std

        if self.combo_product is not None:
            base = (
                self.combo_product["precio_con_papas"]
                if usa_papas
                else self.combo_product["precio_con_nachos"] + recargo_nachos
            )
        else:
            b1 = self._burrito_por_id(self.combos_burrito[1].currentData())
            b2 = self._burrito_por_id(self.combos_burrito[2].currentData())
            key = "precio_con_papas" if usa_papas else "precio_con_nachos"
            base = (b1[key] if b1 else 0) + (b2[key] if b2 else 0) + recargo_nachos

        drink_id = self.drink_group.checkedId() if self.drink_group else -1
        if drink_id > 0 and drink_id in self.drinks:
            base += self.drinks[drink_id]["precio"]

        for ex in self._extras_de_partes():
            base += ex["precio"]

        for eid, cb in self.extra_checks.items():
            if cb.isChecked() and eid in self.extras:
                base += self.extras[eid]["precio"]

        return base

    def _actualizar_precio(self):
        unit = self._calcular_precio_unitario()
        if self._qty > 1:
            self.lbl_precio.setText(
                f"Unitario combo: {format_money(unit)}   •   Subtotal ({self._qty}): {format_money(unit * self._qty)}"
            )
        else:
            self.lbl_precio.setText(f"Precio del combo: {format_money(unit)}")

    # ------------------------------------------------------------------
    def _accept(self):
        b1 = self._burrito_por_id(self.combos_burrito[1].currentData())
        b2 = self._burrito_por_id(self.combos_burrito[2].currentData())
        if not b1 or not b2:
            QMessageBox.warning(self, "Error", "Seleccioná los dos burritos del combo.")
            return

        qty = self._qty
        side_id = self.side_group.checkedId() if self.side_group else -1
        side_nombre = self.sides[side_id]["nombre"] if side_id in self.sides else None

        drink_id = self.drink_group.checkedId() if self.drink_group else -1
        drink_nombre = None
        drink_precio = 0
        if drink_id in self.drinks:
            drink_nombre = self.drinks[drink_id]["nombre"]
            drink_precio = self.drinks[drink_id]["precio"]

        extras_combo = [
            {"id": eid, "nombre": self.extras[eid]["nombre"], "precio": self.extras[eid]["precio"]}
            for eid, cb in self.extra_checks.items() if cb.isChecked() and eid in self.extras
        ]

        lineas_nota = [self._descripcion_parte(1), self._descripcion_parte(2)]
        nota_extra = self.edit_nota.text().strip()
        if nota_extra:
            lineas_nota.append(f"Obs.: {nota_extra}")
        nota_final = "\n".join(lineas_nota)

        if self.combo_product is not None:
            nombre_combo = f"{self.combo_product['nombre']} ({b1['nombre']} + {b2['nombre']})"
            prod_id = self.combo_product["id"]
        else:
            nombre_combo = f"COMBO X2 ({b1['nombre']} + {b2['nombre']})"
            prod_id = b1["id"]

        precio_unit = self._calcular_precio_unitario()

        self.result_data = {
            "product_id": prod_id,
            "nombre": nombre_combo,
            "precio_unitario": precio_unit,
            "qty": qty,
            "es_manual": 0,
            "opcion_proteina": None,
            "excluded_ingredient_ids": [],
            "excluded_ingredient_names": [],
            "added_ingredient_ids": [],
            "added_ingredient_names": [],
            "extras": extras_combo,
            "side_id": side_id,
            "side_nombre": side_nombre,
            "drink_id": drink_id,
            "drink_nombre": drink_nombre,
            "drink_precio": drink_precio,
            "nota_cocina": nota_final,
            "line_total": precio_unit * qty,
            "tipo": "combo",
        }
        self.accept()
