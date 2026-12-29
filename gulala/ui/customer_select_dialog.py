from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialogButtonBox,
    QAbstractItemView,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.connection import get_connection
from config import BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, COLOR_BROWN


class CustomerSelectDialog(QDialog):
    """
    Diálogo para asociar un cliente a la venta.
    Permite buscar por DNI o nombre, y crear uno nuevo seleccionándolo automáticamente.
    """

    cliente_creado = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Asociar cliente")
        self.setMinimumWidth(620)
        self.setModal(True)

        self.selected_id = None
        self.selected_name = "Consumidor final"

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        lbl = QLabel("Buscar cliente por DNI o nombre (opcional):")
        lbl.setStyleSheet(f"font-weight: 800; color: {COLOR_BROWN}; font-size: 13px;")
        layout.addWidget(lbl)

        self.edit_buscar = QLineEdit()
        self.edit_buscar.setPlaceholderText("Ingresar DNI o nombre...")
        self.edit_buscar.textChanged.connect(self._buscar)
        layout.addWidget(self.edit_buscar)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Nombre", "DNI", "WhatsApp", "Puntos"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.table.doubleClicked.connect(lambda _: self._accept())
        layout.addWidget(self.table)

        btn_crear = QPushButton("+ Crear cliente nuevo")
        btn_crear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_crear.setStyleSheet(BTN_PRIMARY_QSS)
        btn_crear.clicked.connect(self._crear_cliente)
        layout.addWidget(btn_crear)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Asociar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar / Consumidor final")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet(BTN_PRIMARY_QSS)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet(BTN_SECONDARY_QSS)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        self.btn_ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        layout.addWidget(buttons)

        self._buscar()

    # ------------------------------------------------------------------
    def _buscar(self, select_id=None):
        texto = self.edit_buscar.text().strip()
        conn = get_connection()
        cur = conn.cursor()
        if texto:
            rows = cur.execute(
                """
                SELECT id, nombre, dni, whatsapp, puntos_acumulados
                FROM customers
                WHERE COALESCE(dni, '') LIKE ? OR nombre LIKE ?
                ORDER BY nombre
                LIMIT 50
                """,
                (f"%{texto}%", f"%{texto}%"),
            ).fetchall()
        else:
            rows = cur.execute(
                "SELECT id, nombre, dni, whatsapp, puntos_acumulados FROM customers ORDER BY nombre LIMIT 50"
            ).fetchall()
        conn.close()

        self.table.setRowCount(len(rows))
        fila_a_seleccionar = -1
        for i, r in enumerate(rows):
            item_nombre = QTableWidgetItem(r["nombre"] or "")
            item_nombre.setData(Qt.ItemDataRole.UserRole, r["id"])
            self.table.setItem(i, 0, item_nombre)
            self.table.setItem(i, 1, QTableWidgetItem(r["dni"] or "Sin DNI"))
            self.table.setItem(i, 2, QTableWidgetItem(r["whatsapp"] or "—"))
            pts_txt = str(r["puntos_acumulados"] or 0) if (r["dni"] or "").strip() else "— (sin DNI)"
            pts_item = QTableWidgetItem(pts_txt)
            pts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 3, pts_item)
            if select_id is not None and r["id"] == select_id:
                fila_a_seleccionar = i

        if fila_a_seleccionar >= 0:
            self.table.selectRow(fila_a_seleccionar)

    def _on_select(self):
        row = self.table.currentRow()
        if row < 0:
            self.selected_id = None
            self.btn_ok.setEnabled(False)
            return
        item = self.table.item(row, 0)
        self.selected_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.selected_name = item.text() if item else "Consumidor final"
        self.btn_ok.setEnabled(self.selected_id is not None)

    def _crear_cliente(self):
        from ui.customer_dialog import CustomerDialog
        dlg = CustomerDialog(self)
        if dlg.exec():
            self.cliente_creado.emit()
            self.edit_buscar.clear()
            self._buscar(select_id=dlg.saved_customer_id)

    def _accept(self):
        if self.selected_id:
            self.accept()
        else:
            self.reject()
