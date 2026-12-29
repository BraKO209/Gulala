from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QMessageBox, QDialog,
    QDialogButtonBox, QDoubleSpinBox, QFormLayout,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import get_connection, obtener_max_km_delivery
from config import (
    COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ICON_EDIT_QSS, BTN_ICON_DEL_QSS,
    format_money,
)


class DeliverySettingsWidget(QWidget):
    """Gestión de tarifas de delivery por kilómetros (tramos ilimitados)."""

    tarifas_modificadas = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.lbl_title = QLabel("Tarifas de delivery por km")
        self.lbl_title.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {COLOR_BROWN};")
        layout.addWidget(self.lbl_title)

        lbl_info = QLabel(
            "Podés agregar tantos tramos de kilómetros como necesites (incluso más allá de 10 km). "
            "El límite máximo en Ventas se ajusta automáticamente al tramo más alto configurado."
        )
        lbl_info.setWordWrap(True)
        lbl_info.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        layout.addWidget(lbl_info)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Desde (km)", "Hasta (km)", "Precio ($)", "Acciones"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, stretch=1)

        btns = QHBoxLayout()
        btn_add = QPushButton("+ Agregar tramo")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(BTN_PRIMARY_QSS)
        btn_add.clicked.connect(self._agregar_tramo)
        btns.addWidget(btn_add)
        btns.addStretch()
        layout.addLayout(btns)

        self.recargar()

    # ------------------------------------------------------------------
    def recargar(self):
        self._cargar_tramos()

    def _cargar_tramos(self):
        conn = get_connection()
        filas = conn.execute(
            "SELECT id, km_desde, km_hasta, precio FROM delivery_zones ORDER BY km_desde, km_hasta"
        ).fetchall()
        conn.close()

        max_km = max((float(f["km_hasta"]) for f in filas), default=0.0)
        if filas:
            self.lbl_title.setText(
                f"Tarifas de delivery por km — {len(filas)} tramos (cobertura actual hasta {max_km:g} km)"
            )
        else:
            self.lbl_title.setText("Tarifas de delivery por km (sin tramos cargados)")

        self.table.clearContents()
        self.table.setRowCount(0)
        self.table.setRowCount(len(filas))
        for i, f in enumerate(filas):
            for col, val in ((0, f"{f['km_desde']:g}"), (1, f"{f['km_hasta']:g}")):
                it = QTableWidgetItem(val)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, col, it)

            it_p = QTableWidgetItem(format_money(f["precio"]))
            it_p.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(i, 2, it_p)

            btn_edit = QPushButton("✏️")
            btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_edit.setStyleSheet(BTN_ICON_EDIT_QSS)
            btn_edit.clicked.connect(lambda _, fid=f["id"]: self._editar_tramo(fid))

            btn_del = QPushButton("🗑️")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setStyleSheet(BTN_ICON_DEL_QSS)
            btn_del.clicked.connect(lambda _, fid=f["id"]: self._borrar_tramo(fid))

            actions_widget = QWidget()
            actions_widget.setStyleSheet("background: transparent;")
            lay = QHBoxLayout(actions_widget)
            lay.setContentsMargins(4, 2, 4, 2)
            lay.setSpacing(6)
            lay.addWidget(btn_edit)
            lay.addWidget(btn_del)
            lay.addStretch()
            self.table.setCellWidget(i, 3, actions_widget)

    # ------------------------------------------------------------------
    def _agregar_tramo(self):
        dlg = TrampoDialog(self)
        if dlg.exec():
            self._cargar_tramos()
            self.tarifas_modificadas.emit()

    def _editar_tramo(self, tramo_id):
        dlg = TrampoDialog(self, tramo_id)
        if dlg.exec():
            self._cargar_tramos()
            self.tarifas_modificadas.emit()

    def _borrar_tramo(self, tramo_id):
        conn = get_connection()
        conn.execute("DELETE FROM delivery_zones WHERE id=?", (tramo_id,))
        conn.commit()
        conn.close()
        self._cargar_tramos()
        self.tarifas_modificadas.emit()


class TrampoDialog(QDialog):
    def __init__(self, parent=None, tramo_id=None):
        super().__init__(parent)
        self.tramo_id = tramo_id
        self.setWindowTitle("Nuevo tramo de delivery" if tramo_id is None else "Editar tramo")
        self.setMinimumWidth(360)
        self.setModal(True)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.spin_desde = QDoubleSpinBox()
        self.spin_desde.setRange(0.0, 200.0)
        self.spin_desde.setSingleStep(0.5)
        self.spin_desde.setDecimals(1)

        self.spin_hasta = QDoubleSpinBox()
        self.spin_hasta.setRange(0.1, 200.0)
        self.spin_hasta.setSingleStep(0.5)
        self.spin_hasta.setDecimals(1)

        self.spin_precio = QDoubleSpinBox()
        self.spin_precio.setRange(0, 999999)
        self.spin_precio.setSingleStep(500)
        self.spin_precio.setDecimals(0)
        self.spin_precio.setPrefix("$ ")

        form.addRow("Desde (km):", self.spin_desde)
        form.addRow("Hasta (km):", self.spin_hasta)
        form.addRow("Precio ($):", self.spin_precio)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Guardar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet(BTN_PRIMARY_QSS)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet(BTN_SECONDARY_QSS)
        buttons.accepted.connect(self._guardar)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if tramo_id:
            self._cargar(tramo_id)
        else:
            # Sugerir automáticamente el siguiente tramo a continuación del último configurado
            max_km = obtener_max_km_delivery(default=0.0)
            if max_km > 0:
                self.spin_desde.setValue(round(max_km + 0.1, 1))
                self.spin_hasta.setValue(round(max_km + 1.0, 1))
            else:
                self.spin_desde.setValue(0.0)
                self.spin_hasta.setValue(1.5)

    def _cargar(self, tramo_id):
        conn = get_connection()
        r = conn.execute(
            "SELECT km_desde, km_hasta, precio FROM delivery_zones WHERE id=?", (tramo_id,)
        ).fetchone()
        conn.close()
        if r:
            self.spin_desde.setValue(r["km_desde"])
            self.spin_hasta.setValue(r["km_hasta"])
            self.spin_precio.setValue(r["precio"])

    def _guardar(self):
        desde = round(self.spin_desde.value(), 1)
        hasta = round(self.spin_hasta.value(), 1)
        precio = int(self.spin_precio.value())
        if desde >= hasta:
            QMessageBox.warning(self, "Error", "El 'Desde' debe ser menor que el 'Hasta'.")
            return

        conn = get_connection()
        cur = conn.cursor()
        if self.tramo_id:
            cur.execute(
                "UPDATE delivery_zones SET km_desde=?, km_hasta=?, precio=? WHERE id=?",
                (desde, hasta, precio, self.tramo_id),
            )
        else:
            cur.execute(
                "INSERT INTO delivery_zones (km_desde, km_hasta, precio) VALUES (?,?,?)",
                (desde, hasta, precio),
            )
        conn.commit()
        conn.close()
        self.accept()
