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
    COLOR_BROWN, COLOR_BROWN_MUTED, COLOR_PELIGRO, COLOR_PELIGRO_SOFT,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ACCENT_QSS,
    format_money,
)


class ComboCustomizerDialog(QDialog):
    """
    Ventana flexible para armar Combos o Promos de 2, 3 o más burritos / productos:
    - Inicia con la cantidad configurada en el producto (por defecto 2) y permite agregar
      más partes dinámicamente (+ Agregar otro burrito / producto) o quitar las excedentes.
    - Cada parte tiene su propio botón para abrir una ventana independiente de personalización
      (ProductCustomizerDialog), o se pueden recorrer todas en secuencia (1 -> N).
    """

    def __init__(self, parent=None, combo_product_id=None, default_burrito_1_id=None):
        super().__init__(parent)
        self.combo_product_id = combo_product_id
        self.default_burrito_1_id = default_burrito_1_id
        self.setWindowTitle("Armar Combo / Promo")
        self.setModal(True)

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            w = min(800, max(560, avail.width() - 60))
            h = min(780, max(520, avail.height() - 70))
            self.resize(w, h)
            self.move(
                avail.x() + (avail.width() - w) // 2,
                avail.y() + (avail.height() - h) // 2,
            )
        else:
            self.resize(780, 760)
        self.setStyleSheet(_OPCION_QSS)

        self.combo_product = None
        self.burritos = []
        self.sides = {}
        self.drinks = {}
        self.extras = {}
        self._slots = []  # lista de dicts: {"product_id": int, "custom": dict|None}
        self._cargar_datos()

        if not self.burritos:
            QMessageBox.warning(
                self,
                "Sin productos",
                "No hay burritos o productos activos en el menú para armar el combo.",
            )
            self.reject()
            return

        self._cantidad_incluida = 2
        if self.combo_product and self.combo_product.get("cantidad_items_combo"):
            self._cantidad_incluida = max(2, int(self.combo_product["cantidad_items_combo"]))

        # Inicializar las partes del combo
        for i in range(self._cantidad_incluida):
            if i == 0 and self.default_burrito_1_id is not None:
                pid = self.default_burrito_1_id
            else:
                pid = self.burritos[i % len(self.burritos)]["id"]
            self._slots.append({"product_id": pid, "custom": None})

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
        titulo_combo = self.combo_product["nombre"] if self.combo_product else "COMBO / PROMO PERSONALIZADO"
        lbl_nombre = QLabel(titulo_combo)
        lbl_nombre.setStyleSheet(
            f"color: {COLOR_YELLOW}; font-size: 20px; font-weight: 900; background: transparent; border: none;"
        )
        lbl_sub = QLabel(
            "Elegí los burritos o productos del combo y personalizá cada parte en su propia ventana"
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

        # ---------- Partes del combo (dinámicas: 2, 3, 4...) ----------
        sec_bur = self._seccion(inner_lay, "BURRITOS / PRODUCTOS DEL COMBO")

        self.slots_grid_widget = QWidget()
        self.slots_grid_widget.setStyleSheet("background: transparent;")
        self.slots_grid = QGridLayout(self.slots_grid_widget)
        self.slots_grid.setContentsMargins(0, 0, 0, 0)
        self.slots_grid.setSpacing(10)
        sec_bur.addWidget(self.slots_grid_widget)

        acciones_slots = QHBoxLayout()
        acciones_slots.setSpacing(8)

        self.btn_agregar_parte = QPushButton("+ Agregar otro burrito / producto")
        self.btn_agregar_parte.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_agregar_parte.setStyleSheet(BTN_SECONDARY_QSS)
        self.btn_agregar_parte.clicked.connect(self._agregar_parte)

        self.btn_personalizar_todos = QPushButton("🌯🌯  Personalizar todas las partes seguidas")
        self.btn_personalizar_todos.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_personalizar_todos.setStyleSheet(BTN_ACCENT_QSS)
        self.btn_personalizar_todos.clicked.connect(self._personalizar_todas_en_secuencia)

        acciones_slots.addWidget(self.btn_agregar_parte)
        acciones_slots.addWidget(self.btn_personalizar_todos, stretch=1)
        sec_bur.addLayout(acciones_slots)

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

        self._reconstruir_tarjetas_partes()
        self._actualizar_precio()

    # ------------------------------------------------------------------
    def _cargar_datos(self):
        conn = get_connection()
        cur = conn.cursor()

        if self.combo_product_id is not None:
            cols_p = [r[1] for r in cur.execute("PRAGMA table_info(products)").fetchall()]
            cant_expr = "IFNULL(p.cantidad_items_combo, 2)" if "cantidad_items_combo" in cols_p else "2"
            r = cur.execute(
                f"""
                SELECT p.id, p.nombre, p.precio_con_papas, p.precio_con_nachos,
                       p.tiene_opcion_proteina, p.descripcion,
                       {cant_expr} AS cantidad_items_combo
                FROM products p WHERE p.id=?
                """,
                (self.combo_product_id,),
            ).fetchone()
            self.combo_product = dict(r) if r else None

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
            es_combo = (
                bool(r["es_combo_doble"])
                or "COMBO" in cat_up
                or "PROMO" in cat_up
                or (self.combo_product_id is not None and r["id"] == self.combo_product_id)
            )
            if not es_combo:
                self.burritos.append(dict(r))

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
    def _reconstruir_tarjetas_partes(self):
        while self.slots_grid.count():
            item = self.slots_grid.takeAt(0)
            w = item.widget() if item else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        total_partes = len(self._slots)
        self.btn_personalizar_todos.setText(
            f"🌯🌯  Personalizar todas las partes en secuencia (1 → {total_partes})"
        )

        for idx, slot in enumerate(self._slots):
            num = idx + 1
            es_adicional = self.combo_product is not None and idx >= self._cantidad_incluida

            card = QFrame()
            borde = COLOR_ORANGE if slot["custom"] else COLOR_BORDER_STRONG
            card.setStyleSheet(f"""
                QFrame {{
                    background: #FFFFFF;
                    border: 1.5px solid {borde};
                    border-radius: 10px;
                }}
                QLabel {{ border: none; background: transparent; }}
            """)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(11, 9, 11, 9)
            cl.setSpacing(7)

            top_c = QHBoxLayout()
            etq = f"PARTE {num} (EXTRA)" if es_adicional else f"BURRITO / PRODUCTO {num}"
            lbl_p = QLabel(etq)
            lbl_p.setStyleSheet(f"font-size: 12.5px; font-weight: 900; color: {COLOR_BROWN};")

            lbl_est = QLabel("✓ Personalizado" if slot["custom"] else "Receta estándar")
            if slot["custom"]:
                lbl_est.setStyleSheet(
                    f"font-size: 10px; font-weight: 800; color: #FFFFFF; "
                    f"background: {COLOR_ORANGE}; padding: 2px 8px; border-radius: 8px;"
                )
            else:
                lbl_est.setStyleSheet(
                    f"font-size: 10px; font-weight: 800; color: {COLOR_BROWN_MUTED}; "
                    f"background: {COLOR_CREAM_LIGHT}; padding: 2px 8px; border-radius: 8px;"
                )

            top_c.addWidget(lbl_p)
            top_c.addStretch()
            top_c.addWidget(lbl_est)

            # Permitir quitar partes cuando hay más de 2
            if total_partes > 2:
                btn_rm = QPushButton("✕")
                btn_rm.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_rm.setFixedSize(24, 24)
                btn_rm.setToolTip(f"Quitar parte {num}")
                btn_rm.setStyleSheet(f"""
                    QPushButton {{
                        background: #FFF5F5; color: {COLOR_PELIGRO};
                        border: 1px solid #FECACA; border-radius: 6px;
                        font-size: 11px; font-weight: 900; padding: 0;
                    }}
                    QPushButton:hover {{ background: {COLOR_PELIGRO_SOFT}; border-color: {COLOR_PELIGRO}; }}
                """)
                btn_rm.clicked.connect(lambda _c=False, i=idx: self._quitar_parte(i))
                top_c.addWidget(btn_rm)

            cl.addLayout(top_c)

            cb = QComboBox()
            for b in self.burritos:
                cb.addItem(b["nombre"], b["id"])
            pos = cb.findData(slot["product_id"])
            if pos >= 0:
                cb.setCurrentIndex(pos)
            cb.currentIndexChanged.connect(lambda _pos, i=idx, combo_box=cb: self._on_burrito_cambiado(i, combo_box))
            cl.addWidget(cb)

            btn_pers = QPushButton(f"🌯  Personalizar Parte {num}")
            btn_pers.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_pers.setStyleSheet(BTN_PRIMARY_QSS)
            btn_pers.clicked.connect(lambda _c=False, i=idx: self._personalizar_parte(i))
            cl.addWidget(btn_pers)

            desc = self._descripcion_parte(idx)
            if not slot["custom"]:
                desc += " — Con todos sus ingredientes."
            lbl_res = QLabel(desc)
            lbl_res.setWordWrap(True)
            lbl_res.setStyleSheet(
                f"font-size: 11px; color: {COLOR_BROWN_MUTED}; background: {COLOR_CREAM_LIGHT}; "
                f"border-radius: 6px; padding: 6px 8px;"
            )
            cl.addWidget(lbl_res)

            self.slots_grid.addWidget(card, idx // 2, idx % 2)

    def _agregar_parte(self):
        if len(self._slots) >= 20:
            QMessageBox.information(self, "Límite alcanzado", "Se pueden agregar hasta 20 partes por combo.")
            return
        next_b = self.burritos[len(self._slots) % len(self.burritos)]
        self._slots.append({"product_id": next_b["id"], "custom": None})
        self._reconstruir_tarjetas_partes()
        self._actualizar_precio()

    def _quitar_parte(self, idx: int):
        if len(self._slots) <= 2 or not (0 <= idx < len(self._slots)):
            return
        del self._slots[idx]
        self._reconstruir_tarjetas_partes()
        self._actualizar_precio()

    def _on_burrito_cambiado(self, idx: int, cb: QComboBox):
        if 0 <= idx < len(self._slots):
            self._slots[idx]["product_id"] = cb.currentData()
            self._slots[idx]["custom"] = None
            self._reconstruir_tarjetas_partes()
            self._actualizar_precio()

    def _personalizar_parte(self, idx: int) -> bool:
        if not (0 <= idx < len(self._slots)):
            return False
        slot = self._slots[idx]
        pid = slot["product_id"]
        if pid is None:
            return False
        total = len(self._slots)
        dlg = ProductCustomizerDialog(
            self,
            product_id=pid,
            is_combo=False,
            modo_parte_combo=True,
            titulo_parte=f"PARTE {idx + 1} DE {total}",
            estado_previo=slot["custom"],
        )
        if dlg.exec():
            slot["custom"] = dlg.result_data
            self._reconstruir_tarjetas_partes()
            self._actualizar_precio()
            return True
        return False

    def _personalizar_todas_en_secuencia(self):
        for idx in range(len(self._slots)):
            if not self._personalizar_parte(idx):
                break

    def _descripcion_parte(self, idx: int) -> str:
        num = idx + 1
        slot = self._slots[idx]
        b = self._burrito_por_id(slot["product_id"])
        datos = slot["custom"]
        pref = f"B{num}"
        if not datos:
            prot = " (Carne)" if (b and b.get("tiene_opcion_proteina")) else ""
            return f"{pref}: {b['nombre'] if b else ''}{prot}"

        partes = [f"{pref}: {datos['nombre']}"]
        if datos.get("opcion_proteina"):
            partes[0] += f" ({datos['opcion_proteina']})"
        if datos.get("excluded_ingredient_names"):
            partes.append(f"Sin: {', '.join(datos['excluded_ingredient_names'])}")
        for ex in datos.get("extras") or []:
            partes.append(f"+Extra: {ex['nombre']}")
        if datos.get("nota_cocina"):
            partes.append(f"Nota: {datos['nota_cocina']}")
        return " | ".join(partes)

    def _extras_de_partes(self):
        lista = []
        for slot in self._slots:
            datos = slot["custom"]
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

        key_precio = "precio_con_papas" if usa_papas else "precio_con_nachos"

        if self.combo_product is not None:
            base = (
                self.combo_product["precio_con_papas"]
                if usa_papas
                else self.combo_product["precio_con_nachos"] + recargo_nachos
            )
            # Si se agregan burritos/productos extra por encima de la cantidad incluida en el combo, sumar su precio
            for idx in range(self._cantidad_incluida, len(self._slots)):
                b = self._burrito_por_id(self._slots[idx]["product_id"])
                if b:
                    base += int(b.get(key_precio) or 0)
        else:
            base = recargo_nachos
            for slot in self._slots:
                b = self._burrito_por_id(slot["product_id"])
                if b:
                    base += int(b.get(key_precio) or 0)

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
        n = len(self._slots)
        if self._qty > 1:
            self.lbl_precio.setText(
                f"Combo ({n} partes) — Unitario: {format_money(unit)}   •   Subtotal ({self._qty}): {format_money(unit * self._qty)}"
            )
        else:
            self.lbl_precio.setText(f"Precio del combo ({n} partes): {format_money(unit)}")

    # ------------------------------------------------------------------
    def _accept(self):
        if not self._slots:
            QMessageBox.warning(self, "Error", "Agregá al menos un burrito o producto al combo.")
            return

        nombres_partes = []
        lineas_nota = []
        for idx, slot in enumerate(self._slots):
            b = self._burrito_por_id(slot["product_id"])
            if b:
                nombres_partes.append(b["nombre"])
            lineas_nota.append(self._descripcion_parte(idx))

        nota_extra = self.edit_nota.text().strip()
        if nota_extra:
            lineas_nota.append(f"Obs.: {nota_extra}")
        nota_final = "\n".join(lineas_nota)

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

        resumen_nom = " + ".join(nombres_partes)
        if self.combo_product is not None:
            nombre_combo = f"{self.combo_product['nombre']} ({resumen_nom})"
            prod_id = self.combo_product["id"]
        else:
            nombre_combo = f"COMBO X{len(self._slots)} ({resumen_nom})"
            prod_id = self._slots[0]["product_id"]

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
