from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit,
    QDialogButtonBox, QLabel, QMessageBox,
)

from database.connection import get_connection
from config import BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, COLOR_ORANGE, COLOR_BROWN_MUTED


class CustomerDialog(QDialog):
    """Modal para crear o editar un cliente."""

    def __init__(self, parent=None, customer_id=None):
        super().__init__(parent)
        self.customer_id = customer_id
        self.saved_customer_id = customer_id
        self.setWindowTitle("Nuevo cliente" if customer_id is None else "Editar cliente")
        self.setMinimumWidth(450)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setSpacing(10)

        self.edit_nombre = QLineEdit()
        self.edit_dni = QLineEdit()
        self.edit_whatsapp = QLineEdit()
        self.edit_whatsapp.setPlaceholderText("Ej: +54 9 11 1234-5678")

        self.lbl_puntos = QLabel("0")
        self.lbl_puntos.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {COLOR_ORANGE};")
        self.lbl_puntos_edicion = QLabel(
            "Los puntos se acumulan automáticamente con cada compra."
        )
        self.lbl_puntos_edicion.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")

        form.addRow("Nombre *:", self.edit_nombre)
        form.addRow("DNI *:", self.edit_dni)
        form.addRow("WhatsApp / Teléfono:", self.edit_whatsapp)

        self.spin_puntos = None
        if customer_id is None:
            self.spin_puntos = QLineEdit()
            self.spin_puntos.setPlaceholderText("0")
            form.addRow("Puntos iniciales:", self.spin_puntos)
        else:
            puntos_row = QVBoxLayout()
            puntos_row.addWidget(self.lbl_puntos)
            puntos_row.addWidget(self.lbl_puntos_edicion)
            form.addRow("Puntos acumulados:", puntos_row)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.button(QDialogButtonBox.StandardButton.Save).setStyleSheet(BTN_PRIMARY_QSS)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet(BTN_SECONDARY_QSS)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if customer_id:
            self._load_customer()

    # ------------------------------------------------------------------
    def _load_customer(self):
        conn = get_connection()
        c = conn.execute("SELECT * FROM customers WHERE id=?", (self.customer_id,)).fetchone()
        conn.close()
        if not c:
            return
        self.edit_nombre.setText(c["nombre"] or "")
        self.edit_dni.setText(c["dni"] or "")
        self.edit_whatsapp.setText(c["whatsapp"] or "")
        self.lbl_puntos.setText(str(c["puntos_acumulados"] or 0))

    # ------------------------------------------------------------------
    def _save(self):
        nombre = self.edit_nombre.text().strip()
        dni = self.edit_dni.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Error", "El nombre es obligatorio.")
            return
        if not dni:
            QMessageBox.warning(self, "Error", "El DNI es obligatorio.")
            return

        whatsapp = self.edit_whatsapp.text().strip() or None
        puntos = 0
        if self.spin_puntos is not None:
            try:
                puntos = int(self.spin_puntos.text() or 0)
            except ValueError:
                puntos = 0

        conn = get_connection()
        cur = conn.cursor()
        try:
            if self.customer_id:
                cur.execute(
                    "UPDATE customers SET nombre=?, dni=?, whatsapp=? WHERE id=?",
                    (nombre, dni, whatsapp, self.customer_id),
                )
                self.saved_customer_id = self.customer_id
            else:
                cur.execute(
                    """
                    INSERT INTO customers (nombre, dni, whatsapp, puntos_acumulados, creado_en)
                    VALUES (?,?,?,?, datetime('now','localtime'))
                    """,
                    (nombre, dni, whatsapp, puntos),
                )
                self.saved_customer_id = cur.lastrowid
            conn.commit()
            self.accept()
        except Exception as e:
            conn.rollback()
            if "UNIQUE" in str(e).upper():
                QMessageBox.warning(
                    self, "Error", "Ya existe un cliente con ese DNI. El DNI debe ser único."
                )
            else:
                QMessageBox.warning(self, "Error", f"No se pudo guardar el cliente: {e}")
        finally:
            conn.close()
