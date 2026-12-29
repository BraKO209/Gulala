from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QSizePolicy,
)
from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QFont, QPen, QBrush

from database.connection import (
    get_connection,
    obtener_turno_actual,
    obtener_datos_cierre_caja,
)
from config import (
    COLOR_ORANGE, COLOR_YELLOW, COLOR_CREAM, COLOR_CREAM_LIGHT,
    COLOR_BORDER, COLOR_BORDER_STRONG, COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ACCENT_QSS,
    format_money,
)
from ui.cash_closure_dialog import CashClosureDialog


BAR_PALETTE = [
    "#EC6426",  # Orange GULALA
    "#F8A91F",  # Yellow GULALA
    "#632713",  # Brown GULALA
    "#D9571C",  # Burnt Orange
    "#8B3A18",  # Warm Cocoa
    "#E09210",  # Deep Gold
    "#B9471A",  # Terracotta
]


class TopProductsChartWidget(QWidget):
    """Gráfica nativa de barras horizontales con los productos más vendidos del turno."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []  # lista de dicts: nombre, unidades, total_monto
        self._modo = "unidades"  # unidades | monto
        self.setMinimumHeight(290)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, productos: list, modo: str = "unidades"):
        self._modo = modo
        if modo == "monto":
            ordenados = sorted(
                productos,
                key=lambda p: (int(p.get("total_monto") or 0), int(p.get("unidades") or 0)),
                reverse=True,
            )
        else:
            ordenados = sorted(
                productos,
                key=lambda p: (int(p.get("unidades") or 0), int(p.get("total_monto") or 0)),
                reverse=True,
            )
        self._items = ordenados[:10]
        min_h = max(250, len(self._items) * 44 + 44)
        self.setMinimumHeight(min_h)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        p.fillRect(rect, QColor("#FFFFFF"))

        if not self._items:
            p.setPen(QColor(COLOR_BROWN_MUTED))
            f = QFont("Segoe UI", 12, QFont.Weight.Bold)
            p.setFont(f)
            p.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                "Todavía no hay ventas registradas en este turno.\n"
                "Cuando realices ventas, aquí verás la gráfica de lo más vendido.",
            )
            p.end()
            return

        vals = [
            int(it["total_monto"] or 0) if self._modo == "monto" else int(it["unidades"] or 0)
            for it in self._items
        ]
        max_val = max(vals) or 1
        total_val = sum(vals) or 1

        pad_left = 16
        pad_right = 16
        pad_top = 14
        row_h = max(38, min(52, int((rect.height() - 24) / max(1, len(self._items)))))
        label_w = min(210, max(130, int(rect.width() * 0.28)))
        value_w = 145
        bar_area_x = pad_left + label_w + 10
        bar_area_w = max(80, rect.width() - bar_area_x - value_w - pad_right)

        font_rank = QFont("Segoe UI", 9, QFont.Weight.Black)
        font_name = QFont("Segoe UI", 10, QFont.Weight.Bold)
        font_val = QFont("Segoe UI", 9, QFont.Weight.Bold)

        for idx, (it, val) in enumerate(zip(self._items, vals)):
            y = pad_top + idx * row_h
            bar_h = min(26, row_h - 12)
            bar_y = y + (row_h - bar_h) / 2.0

            # Fondo de fila alternado suave
            if idx % 2 == 1:
                p.fillRect(QRectF(8, y, rect.width() - 16, row_h), QColor("#FFF8F2"))

            # Badge de ranking (#1, #2...)
            badge_rect = QRectF(pad_left, bar_y + 1, 26, bar_h - 2)
            badge_color = QColor(COLOR_ORANGE if idx == 0 else COLOR_YELLOW if idx == 1 else COLOR_CREAM)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(badge_color))
            p.drawRoundedRect(badge_rect, 6, 6)

            p.setFont(font_rank)
            p.setPen(QColor("#FFFFFF" if idx == 0 else COLOR_BROWN))
            p.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, f"#{idx + 1}")

            # Nombre del producto
            name_rect = QRectF(pad_left + 32, y, label_w - 34, row_h)
            p.setFont(font_name)
            p.setPen(QColor(COLOR_BROWN))
            fm = p.fontMetrics()
            elided = fm.elidedText(str(it["nombre"]), Qt.TextElideMode.ElideRight, int(name_rect.width()))
            p.drawText(name_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

            # Carril de fondo de la barra
            track_rect = QRectF(bar_area_x, bar_y, bar_area_w, bar_h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(COLOR_CREAM_LIGHT)))
            p.drawRoundedRect(track_rect, 7, 7)

            # Barra proporcional
            fill_w = max(8.0, (val / max_val) * bar_area_w)
            fill_rect = QRectF(bar_area_x, bar_y, fill_w, bar_h)
            color_bar = QColor(BAR_PALETTE[idx % len(BAR_PALETTE)])
            p.setBrush(QBrush(color_bar))
            p.drawRoundedRect(fill_rect, 7, 7)

            # Porcentaje dentro de la barra si entra
            pct = (val / total_val) * 100.0
            if fill_w >= 46:
                p.setFont(font_rank)
                txt_fg = QColor(COLOR_BROWN if BAR_PALETTE[idx % len(BAR_PALETTE)] == COLOR_YELLOW else "#FFFFFF")
                p.setPen(txt_fg)
                p.drawText(
                    fill_rect.adjusted(6, 0, -6, 0),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                    f"{pct:.0f}%",
                )

            # Etiqueta numérica a la derecha
            val_rect = QRectF(bar_area_x + bar_area_w + 10, y, value_w - 6, row_h)
            p.setFont(font_val)
            p.setPen(QColor(COLOR_BROWN))
            uds = int(it["unidades"] or 0)
            mto = format_money(it["total_monto"] or 0)
            texto_val = f"{uds} ud{'s' if uds != 1 else ''} • {mto}"
            p.drawText(val_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, texto_val)

        p.end()


class PaymentDistributionBar(QWidget):
    """Barra visual apilada comparando Efectivo, Transferencia y Tarjeta en el turno."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ef = 0
        self._tr = 0
        self._tar = 0
        self.setFixedHeight(64)

    def set_totals(self, efectivo: int, transferencia: int, tarjeta: int):
        self._ef = max(0, int(efectivo or 0))
        self._tr = max(0, int(transferencia or 0))
        self._tar = max(0, int(tarjeta or 0))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect()
        p.fillRect(rect, QColor("#FFFFFF"))

        total = self._ef + self._tr + self._tar
        bar_rect = QRectF(12, 10, rect.width() - 24, 22)

        p.setPen(QPen(QColor(COLOR_BORDER_STRONG), 1))
        p.setBrush(QBrush(QColor(COLOR_CREAM_LIGHT)))
        p.drawRoundedRect(bar_rect, 7, 7)

        if total > 0:
            x = bar_rect.left()
            p.setPen(Qt.PenStyle.NoPen)
            segmentos = [
                (self._ef, COLOR_ORANGE),
                (self._tr, COLOR_YELLOW),
                (self._tar, COLOR_BROWN),
            ]
            for monto, color in segmentos:
                if monto <= 0:
                    continue
                w = (monto / total) * bar_rect.width()
                p.setBrush(QBrush(QColor(color)))
                p.drawRoundedRect(QRectF(x, bar_rect.top(), max(4.0, w), bar_rect.height()), 5, 5)
                x += w

        # Leyenda inferior
        f = QFont("Segoe UI", 9, QFont.Weight.Bold)
        p.setFont(f)
        ley_y = 40
        items_leg = [
            ("Efectivo", self._ef, COLOR_ORANGE),
            ("Transferencia", self._tr, COLOR_YELLOW),
            ("Tarjeta", self._tar, COLOR_BROWN),
        ]
        lx = 12
        for nom, monto, col in items_leg:
            pct = (monto / total * 100.0) if total > 0 else 0.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(col)))
            p.drawRoundedRect(QRectF(lx, ley_y + 3, 10, 10), 3, 3)
            p.setPen(QColor(COLOR_BROWN))
            txt = f"{nom}: {format_money(monto)} ({pct:.0f}%)"
            p.drawText(int(lx + 15), int(ley_y + 12), txt)
            lx += p.fontMetrics().horizontalAdvance(txt) + 28

        p.end()


class SalesDashboardView(QWidget):
    """Dashboard VENTAS DEL TURNO: gráfica de lo más vendido + KPIs + distribución de pagos."""

    turno_cerrado = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._modo_grafica = "unidades"
        self._turnos_opciones = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # ---------- Encabezado ----------
        head = QHBoxLayout()
        title = QLabel("VENTAS DEL TURNO")
        title.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN};")

        lbl_sel = QLabel("Turno:")
        lbl_sel.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLOR_BROWN};")

        self.combo_turno = QComboBox()
        self.combo_turno.setMinimumWidth(260)
        self.combo_turno.currentIndexChanged.connect(self._cargar_dashboard)

        btn_cierre = QPushButton("🧾  Abrir Cierre de Caja")
        btn_cierre.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cierre.setStyleSheet(BTN_ACCENT_QSS)
        btn_cierre.clicked.connect(self._abrir_cierre_caja)

        head.addWidget(title)
        head.addSpacing(14)
        head.addWidget(lbl_sel)
        head.addWidget(self.combo_turno)
        head.addStretch()
        head.addWidget(btn_cierre)
        layout.addLayout(head)

        # ---------- KPIs ----------
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_total = self._crear_kpi("TOTAL DEL TURNO", "$0", "0 ventas", COLOR_BROWN, "#FFFFFF", COLOR_YELLOW)
        self.kpi_unidades = self._crear_kpi("UNIDADES VENDIDAS", "0", "ítems despachados", "#FFFFFF", COLOR_BROWN, COLOR_ORANGE)
        self.kpi_top = self._crear_kpi("⭐ MÁS VENDIDO", "—", "Sin ventas aún", "#FFFFFF", COLOR_BROWN, COLOR_ORANGE)
        self.kpi_pagos = self._crear_kpi("EFECTIVO / TRANSF.", "$0 / $0", "Desglose real", COLOR_CREAM_LIGHT, COLOR_BROWN, COLOR_BROWN)
        for c in (self.kpi_total, self.kpi_unidades, self.kpi_top, self.kpi_pagos):
            kpi_row.addWidget(c, stretch=1)
        layout.addLayout(kpi_row)

        # ---------- Gráfica principal: Lo más vendido del turno ----------
        chart_card = QFrame()
        chart_card.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 1.5px solid {COLOR_BORDER};
                border-radius: 12px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        cc_lay = QVBoxLayout(chart_card)
        cc_lay.setContentsMargins(14, 12, 14, 12)
        cc_lay.setSpacing(8)

        ch_hdr = QHBoxLayout()
        lbl_ch = QLabel("GRÁFICA — LO MÁS VENDIDO DEL TURNO")
        lbl_ch.setStyleSheet(f"font-size: 13px; font-weight: 900; color: {COLOR_BROWN}; letter-spacing: 0.6px;")

        self.btn_modo_uds = QPushButton("Por unidades")
        self.btn_modo_uds.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_modo_uds.clicked.connect(lambda: self._cambiar_modo("unidades"))

        self.btn_modo_mto = QPushButton("Por facturación ($)")
        self.btn_modo_mto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_modo_mto.clicked.connect(lambda: self._cambiar_modo("monto"))

        ch_hdr.addWidget(lbl_ch)
        ch_hdr.addStretch()
        ch_hdr.addWidget(self.btn_modo_uds)
        ch_hdr.addWidget(self.btn_modo_mto)
        cc_lay.addLayout(ch_hdr)

        self.chart_productos = TopProductsChartWidget()
        cc_lay.addWidget(self.chart_productos, stretch=1)
        layout.addWidget(chart_card, stretch=3)

        # ---------- Distribución por medio de pago ----------
        pay_card = QFrame()
        pay_card.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 1.5px solid {COLOR_BORDER};
                border-radius: 12px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        pc_lay = QVBoxLayout(pay_card)
        pc_lay.setContentsMargins(14, 10, 14, 10)
        pc_lay.setSpacing(4)

        lbl_pay = QLabel("DISTRIBUCIÓN DE COBROS DEL TURNO (EFECTIVO / TRANSFERENCIA / TARJETA)")
        lbl_pay.setStyleSheet(f"font-size: 11.5px; font-weight: 900; color: {COLOR_BROWN}; letter-spacing: 0.5px;")
        pc_lay.addWidget(lbl_pay)

        self.pay_bar = PaymentDistributionBar()
        pc_lay.addWidget(self.pay_bar)
        layout.addWidget(pay_card)

        self._datos_actuales = None
        self._actualizar_estilos_modo()
        self.recargar()

    # ------------------------------------------------------------------
    def _crear_kpi(self, titulo, val, sub, bg, fg, accent) -> QFrame:
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {bg};
                border: 1.5px solid {COLOR_BORDER_STRONG};
                border-radius: 10px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(2)

        l_tit = QLabel(titulo)
        l_tit.setStyleSheet(f"font-size: 10px; font-weight: 800; color: {fg}; letter-spacing: 0.6px;")
        l_val = QLabel(val)
        l_val.setStyleSheet(f"font-size: 17px; font-weight: 900; color: {accent};")
        l_sub = QLabel(sub)
        l_sub.setStyleSheet(
            f"font-size: 10.5px; font-weight: 600; color: {COLOR_CREAM if bg == COLOR_BROWN else COLOR_BROWN_MUTED};"
        )
        lay.addWidget(l_tit)
        lay.addWidget(l_val)
        lay.addWidget(l_sub)
        card._lbl_val = l_val
        card._lbl_sub = l_sub
        return card

    def _actualizar_estilos_modo(self):
        if self._modo_grafica == "unidades":
            self.btn_modo_uds.setStyleSheet(BTN_PRIMARY_QSS)
            self.btn_modo_mto.setStyleSheet(BTN_SECONDARY_QSS)
        else:
            self.btn_modo_uds.setStyleSheet(BTN_SECONDARY_QSS)
            self.btn_modo_mto.setStyleSheet(BTN_PRIMARY_QSS)

    def _cambiar_modo(self, modo: str):
        self._modo_grafica = modo
        self._actualizar_estilos_modo()
        if self._datos_actuales is not None:
            self.chart_productos.set_data(self._datos_actuales["productos"], self._modo_grafica)

    # ------------------------------------------------------------------
    def recargar(self):
        prev_key = self.combo_turno.currentData()
        turno_actual = obtener_turno_actual()

        self._turnos_opciones = [
            {
                "shift_key": turno_actual["shift_key"],
                "turno_nombre": turno_actual["nombre"],
                "turno_horario": turno_actual["horario"],
                "fecha_turno": turno_actual["fecha_turno"],
                "es_actual": True,
                "label": f"● Actual: {turno_actual['nombre']} ({turno_actual['horario']})",
            }
        ]

        conn = get_connection()
        rows = conn.execute(
            "SELECT shift_key, turno_nombre, turno_horario, fecha_turno, cantidad_ordenes, total_general "
            "FROM shift_closures ORDER BY id DESC LIMIT 30"
        ).fetchall()
        conn.close()

        for r in rows:
            self._turnos_opciones.append(
                {
                    "shift_key": r["shift_key"],
                    "turno_nombre": r["turno_nombre"],
                    "turno_horario": r["turno_horario"] or "",
                    "fecha_turno": r["fecha_turno"] or "",
                    "es_actual": False,
                    "label": f"{r['fecha_turno']} — {r['turno_nombre']} ({r['cantidad_ordenes']} vtas • {format_money(r['total_general'])})",
                }
            )

        self.combo_turno.blockSignals(True)
        self.combo_turno.clear()
        idx_restore = 0
        for i, opt in enumerate(self._turnos_opciones):
            self.combo_turno.addItem(opt["label"], opt["shift_key"])
            if prev_key and opt["shift_key"] == prev_key:
                idx_restore = i
        self.combo_turno.setCurrentIndex(idx_restore)
        self.combo_turno.blockSignals(False)

        self._cargar_dashboard()

    def _opcion_seleccionada(self):
        idx = self.combo_turno.currentIndex()
        if 0 <= idx < len(self._turnos_opciones):
            return self._turnos_opciones[idx]
        return self._turnos_opciones[0] if self._turnos_opciones else None

    def _cargar_dashboard(self):
        opt = self._opcion_seleccionada()
        if not opt:
            return
        datos = obtener_datos_cierre_caja(
            shift_key=opt["shift_key"],
            turno_nombre=opt["turno_nombre"],
            turno_horario=opt["turno_horario"],
            fecha_turno=opt["fecha_turno"],
        )
        self._datos_actuales = datos

        self.kpi_total._lbl_val.setText(format_money(datos["total_general"]))
        self.kpi_total._lbl_sub.setText(
            f"{datos['cantidad_ordenes']} {'venta' if datos['cantidad_ordenes'] == 1 else 'ventas'} en el turno"
        )

        self.kpi_unidades._lbl_val.setText(str(datos["unidades_totales"]))
        self.kpi_unidades._lbl_sub.setText(f"{len(datos['productos'])} producto(s) distintos")

        if datos["productos"]:
            top = datos["productos"][0]
            self.kpi_top._lbl_val.setText(top["nombre"])
            self.kpi_top._lbl_sub.setText(
                f"{int(top['unidades'])} uds. vendidas ({format_money(top['total_monto'])})"
            )
        else:
            self.kpi_top._lbl_val.setText("—")
            self.kpi_top._lbl_sub.setText("Sin ventas en este turno")

        self.kpi_pagos._lbl_val.setText(
            f"{format_money(datos['total_efectivo'])} / {format_money(datos['total_transferencia'])}"
        )
        self.kpi_pagos._lbl_sub.setText(
            f"Ef. / Transf. ({datos['cant_mixtas']} mixta{'s' if datos['cant_mixtas'] != 1 else ''})"
        )

        self.chart_productos.set_data(datos["productos"], self._modo_grafica)
        self.pay_bar.set_totals(
            datos["total_efectivo"],
            datos["total_transferencia"],
            datos["total_tarjeta"],
        )

    def _abrir_cierre_caja(self):
        opt = self._opcion_seleccionada()
        if not opt:
            return
        dlg = CashClosureDialog(
            self,
            shift_key=opt["shift_key"],
            turno_nombre=opt["turno_nombre"],
            turno_horario=opt["turno_horario"],
            fecha_turno=opt["fecha_turno"],
            es_turno_actual=opt["es_actual"],
        )
        dlg.turno_cerrado.connect(self._on_cierre_hecho)
        dlg.exec()

    def _on_cierre_hecho(self):
        self.recargar()
        self.turno_cerrado.emit()
