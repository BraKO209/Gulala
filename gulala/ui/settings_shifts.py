import os

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTimeEdit, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMessageBox, QFrame,
)
from PyQt6.QtCore import Qt, QTime, pyqtSignal

from database.connection import (
    get_connection, listar_turnos, obtener_turno_actual,
    verificar_y_archivar_turnos_vencidos,
)
from config import (
    SHIFTS_ARCHIVE_DIR,
    COLOR_ORANGE, COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_BROWN, COLOR_BROWN_MUTED,
    BTN_PRIMARY_QSS, BTN_SECONDARY_QSS, BTN_ICON_EDIT_QSS, BTN_ICON_DEL_QSS,
)


class ShiftsSettingsWidget(QWidget):
    """Configuración de turnos por horario con guardado y reinicio automático del historial."""

    turnos_modificados = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._editing_id = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        info = QLabel(
            "Definí los turnos de atención por horario (formato 24 hs). Al finalizar un turno "
            "y comenzar el siguiente, el historial del turno se guarda automáticamente en "
            "«Turnos guardados» (y en formato CSV) y las comandas vuelven a comenzar desde #0001. "
            "Si la hora de fin es menor a la de inicio (ej. 18:00 a 02:00), el turno continúa tras la medianoche."
        )
        info.setWordWrap(True)
        info.setStyleSheet(f"font-size: 12px; color: {COLOR_BROWN_MUTED};")
        layout.addWidget(info)

        # Banner de turno activo en vivo
        banner = QFrame()
        banner.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM};
                border: 1.5px solid {COLOR_ORANGE};
                border-radius: 10px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        b_lay = QHBoxLayout(banner)
        b_lay.setContentsMargins(14, 8, 14, 8)
        self.lbl_turno_activo = QLabel()
        self.lbl_turno_activo.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {COLOR_BROWN};")

        btn_carpeta = QPushButton("Abrir turnos guardados (CSV)")
        btn_carpeta.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_carpeta.setStyleSheet(BTN_SECONDARY_QSS)
        btn_carpeta.clicked.connect(self._abrir_carpeta_turnos)

        b_lay.addWidget(self.lbl_turno_activo, stretch=1)
        b_lay.addWidget(btn_carpeta)
        layout.addWidget(banner)

        # Formulario de alta / edición
        form_frame = QFrame()
        form_frame.setStyleSheet(f"""
            QFrame {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
            }}
            QLabel {{ border: none; background: transparent; font-weight: 700; color: {COLOR_BROWN}; font-size: 12px; }}
        """)
        fl = QHBoxLayout(form_frame)
        fl.setContentsMargins(12, 10, 12, 10)
        fl.setSpacing(10)

        self.edit_nombre = QLineEdit()
        self.edit_nombre.setPlaceholderText("Ej: Turno Mañana, Turno Noche...")
        self.edit_nombre.setMinimumWidth(180)

        self.time_inicio = QTimeEdit()
        self.time_inicio.setDisplayFormat("HH:mm")
        self.time_inicio.setTime(QTime(10, 0))
        self.time_inicio.setFixedWidth(86)

        self.time_fin = QTimeEdit()
        self.time_fin.setDisplayFormat("HH:mm")
        self.time_fin.setTime(QTime(16, 0))
        self.time_fin.setFixedWidth(86)

        self.btn_guardar = QPushButton("+ Agregar turno")
        self.btn_guardar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_guardar.setStyleSheet(BTN_PRIMARY_QSS)
        self.btn_guardar.clicked.connect(self._guardar_turno)

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancelar.setStyleSheet(BTN_SECONDARY_QSS)
        self.btn_cancelar.clicked.connect(self._cancelar_edicion)
        self.btn_cancelar.setVisible(False)

        fl.addWidget(QLabel("Nombre:"))
        fl.addWidget(self.edit_nombre, stretch=1)
        fl.addWidget(QLabel("Desde:"))
        fl.addWidget(self.time_inicio)
        fl.addWidget(QLabel("Hasta:"))
        fl.addWidget(self.time_fin)
        fl.addWidget(self.btn_guardar)
        fl.addWidget(self.btn_cancelar)
        layout.addWidget(form_frame)

        # Tabla de turnos configurados
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Turno", "Hora inicio", "Hora fin", "Modalidad", "Acciones"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 110)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, stretch=1)

        self.recargar()

    # ------------------------------------------------------------------
    def recargar(self):
        turno = obtener_turno_actual()
        self.lbl_turno_activo.setText(
            f"Turno activo ahora: {turno['nombre']}  ({turno['horario']})"
        )

        turnos = listar_turnos(solo_activos=False)
        self.table.setRowCount(len(turnos))
        for i, t in enumerate(turnos):
            self.table.setItem(i, 0, QTableWidgetItem(t["nombre"]))

            it_ini = QTableWidgetItem(t["hora_inicio"])
            it_ini.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 1, it_ini)

            it_fin = QTableWidgetItem(t["hora_fin"])
            it_fin.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 2, it_fin)

            cruza = t["hora_inicio"] > t["hora_fin"]
            mod_txt = "Cruza medianoche" if cruza else "Mismo día"
            it_mod = QTableWidgetItem(mod_txt)
            it_mod.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 3, it_mod)

            box = QWidget()
            box.setStyleSheet("background: transparent;")
            bl = QHBoxLayout(box)
            bl.setContentsMargins(4, 2, 4, 2)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)

            btn_ed = QPushButton("✎")
            btn_ed.setToolTip("Editar turno")
            btn_ed.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_ed.setStyleSheet(BTN_ICON_EDIT_QSS)
            btn_ed.setFixedSize(34, 26)
            btn_ed.clicked.connect(lambda _c=False, row=t: self._iniciar_edicion(row))

            btn_del = QPushButton("🗑")
            btn_del.setToolTip("Eliminar turno")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setStyleSheet(BTN_ICON_DEL_QSS)
            btn_del.setFixedSize(34, 26)
            btn_del.clicked.connect(lambda _c=False, sid=t["id"], nom=t["nombre"]: self._eliminar_turno(sid, nom))

            bl.addWidget(btn_ed)
            bl.addWidget(btn_del)
            self.table.setCellWidget(i, 4, box)

    def _iniciar_edicion(self, turno: dict):
        self._editing_id = turno["id"]
        self.edit_nombre.setText(turno["nombre"])
        self.time_inicio.setTime(QTime.fromString(turno["hora_inicio"], "HH:mm"))
        self.time_fin.setTime(QTime.fromString(turno["hora_fin"], "HH:mm"))
        self.btn_guardar.setText("Guardar cambios")
        self.btn_cancelar.setVisible(True)
        self.edit_nombre.setFocus()

    def _cancelar_edicion(self):
        self._editing_id = None
        self.edit_nombre.clear()
        self.time_inicio.setTime(QTime(10, 0))
        self.time_fin.setTime(QTime(16, 0))
        self.btn_guardar.setText("+ Agregar turno")
        self.btn_cancelar.setVisible(False)

    def _guardar_turno(self):
        nombre = self.edit_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Falta nombre", "Ingresá un nombre para el turno (ej: Turno Mediodía).")
            return
        h_ini = self.time_inicio.time().toString("HH:mm")
        h_fin = self.time_fin.time().toString("HH:mm")
        if h_ini == h_fin:
            QMessageBox.warning(
                self, "Horario inválido",
                "La hora de inicio y la hora de fin no pueden ser exactamente iguales.",
            )
            return

        conn = get_connection()
        cur = conn.cursor()
        if self._editing_id is not None:
            cur.execute(
                "UPDATE shifts SET nombre=?, hora_inicio=?, hora_fin=? WHERE id=?",
                (nombre, h_ini, h_fin, self._editing_id),
            )
        else:
            cur.execute(
                "INSERT INTO shifts (nombre, hora_inicio, hora_fin, activo) VALUES (?,?,?,1)",
                (nombre, h_ini, h_fin),
            )
        conn.commit()
        conn.close()

        self._cancelar_edicion()
        try:
            verificar_y_archivar_turnos_vencidos()
        except Exception:
            pass
        self.recargar()
        self.turnos_modificados.emit()

    def _eliminar_turno(self, shift_id: int, nombre: str):
        resp = QMessageBox.question(
            self,
            "Eliminar turno",
            f"¿Seguro que querés eliminar el turno «{nombre}»?\n"
            "(Los turnos ya guardados en el historial no se borran.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        conn.execute("DELETE FROM shifts WHERE id=?", (shift_id,))
        conn.commit()
        conn.close()

        if self._editing_id == shift_id:
            self._cancelar_edicion()
        self.recargar()
        self.turnos_modificados.emit()

    def _abrir_carpeta_turnos(self):
        os.makedirs(SHIFTS_ARCHIVE_DIR, exist_ok=True)
        try:
            os.startfile(SHIFTS_ARCHIVE_DIR)
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"No se pudo abrir la carpeta:\n{exc}")
