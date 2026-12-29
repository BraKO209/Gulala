import os
from datetime import date

from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame
from PyQt6.QtCore import Qt, QByteArray
from PyQt6.QtGui import QPixmap

from database.connection import get_connection, obtener_turno_actual
from config import (
    APP_NAME, APP_SLOGAN, LOGO_PATH,
    COLOR_ORANGE, COLOR_YELLOW, COLOR_CREAM, COLOR_BROWN, COLOR_BROWN_DARK,
    format_money,
)


class HeaderWidget(QWidget):
    """Barra superior con identidad GULALA: logo mascota, marca, eslogan y resumen del día."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(78)
        self.setObjectName("AppHeader")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#AppHeader {{
                background: {COLOR_BROWN};
                border-bottom: 4px solid {COLOR_ORANGE};
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 8, 20, 8)
        layout.setSpacing(14)

        # Marco redondeado blanco para resaltar el logo sobre fondo marrón
        logo_frame = QFrame()
        logo_frame.setFixedSize(58, 58)
        logo_frame.setStyleSheet(f"""
            QFrame {{
                background: #FFFFFF;
                border: 2px solid {COLOR_YELLOW};
                border-radius: 12px;
            }}
        """)
        lf_lay = QHBoxLayout(logo_frame)
        lf_lay.setContentsMargins(3, 3, 3, 3)

        self.logo_label = QLabel()
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setStyleSheet("QLabel { border: none; background: transparent; }")
        lf_lay.addWidget(self.logo_label)

        # Texto de marca y eslogan
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_col.setContentsMargins(0, 0, 0, 0)

        self.txt_marca = QLabel(APP_NAME)
        self.txt_marca.setStyleSheet(
            f"font-size: 24px; font-weight: 900; color: {COLOR_YELLOW}; letter-spacing: 2px; background: transparent;"
        )
        self.txt_slogan = QLabel(APP_SLOGAN.upper())
        self.txt_slogan.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {COLOR_CREAM}; letter-spacing: 1.8px; background: transparent;"
        )
        brand_col.addWidget(self.txt_marca)
        brand_col.addWidget(self.txt_slogan)

        layout.addWidget(logo_frame)
        layout.addLayout(brand_col)
        layout.addStretch()

        # Resumen en vivo del día (se actualiza automáticamente)
        self.stats_pill = QFrame()
        self.stats_pill.setObjectName("StatsPill")
        self.stats_pill.setStyleSheet(f"""
            QFrame#StatsPill {{
                background: {COLOR_BROWN_DARK};
                border: 1.5px solid rgba(253, 227, 207, 0.32);
                border-radius: 12px;
            }}
            QFrame#StatsPill QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        pill_lay = QHBoxLayout(self.stats_pill)
        pill_lay.setContentsMargins(14, 6, 14, 6)
        pill_lay.setSpacing(14)

        self.lbl_turno = QLabel("Turno")
        self.lbl_turno.setStyleSheet(
            f"font-size: 11.5px; font-weight: 900; color: #FFFFFF; background: {COLOR_ORANGE}; "
            f"padding: 3px 9px; border-radius: 7px;"
        )

        self.lbl_fecha = QLabel()
        self.lbl_fecha.setStyleSheet(
            f"font-size: 12px; font-weight: 700; color: {COLOR_CREAM}; background: transparent;"
        )
        sep1 = QFrame()
        sep1.setFixedSize(1, 22)
        sep1.setStyleSheet("background: rgba(253, 227, 207, 0.25); border: none;")

        self.lbl_comandas_hoy = QLabel("0 ventas turno")
        self.lbl_comandas_hoy.setStyleSheet(
            f"font-size: 12px; font-weight: 800; color: {COLOR_YELLOW}; background: transparent;"
        )
        sep2 = QFrame()
        sep2.setFixedSize(1, 22)
        sep2.setStyleSheet("background: rgba(253, 227, 207, 0.25); border: none;")

        self.lbl_total_hoy = QLabel("$0")
        self.lbl_total_hoy.setStyleSheet(
            "font-size: 14px; font-weight: 900; color: #FFFFFF; background: transparent;"
        )

        pill_lay.addWidget(self.lbl_turno)
        pill_lay.addWidget(self.lbl_fecha)
        pill_lay.addWidget(sep1)
        pill_lay.addWidget(self.lbl_comandas_hoy)
        pill_lay.addWidget(sep2)
        pill_lay.addWidget(self.lbl_total_hoy)
        layout.addWidget(self.stats_pill)

        self._cargar_logo()
        self.actualizar_resumen()

    # ------------------------------------------------------------------
    def _cargar_logo(self):
        pixmap = None
        if os.path.exists(LOGO_PATH):
            pixmap = QPixmap(LOGO_PATH)
        else:
            conn = get_connection()
            row = conn.execute("SELECT value FROM settings WHERE key='logo_bytes'").fetchone()
            conn.close()
            if row and row["value"]:
                pixmap = QPixmap()
                pixmap.loadFromData(QByteArray.fromHex(row["value"].encode()))

        if pixmap and not pixmap.isNull():
            self.logo_label.setPixmap(
                pixmap.scaled(
                    50, 50,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.logo_label.setText("")
        else:
            self.logo_label.setPixmap(QPixmap())
            self.logo_label.setText("🌯")
            self.logo_label.setStyleSheet(
                "QLabel { font-size: 26px; border: none; background: transparent; }"
            )

    def _cargar_nombre_local(self):
        try:
            conn = get_connection()
            row = conn.execute("SELECT value FROM settings WHERE key='nombre_local'").fetchone()
            conn.close()
            if row and row["value"]:
                self.txt_marca.setText(row["value"].upper())
        except Exception:
            pass

    def actualizar_logo(self):
        """Recarga el logo y nombre del local desde archivo/BD."""
        self._cargar_logo()
        self._cargar_nombre_local()

    def actualizar_resumen(self):
        """Actualiza automáticamente el turno activo, fecha, cantidad de ventas y total del turno."""
        hoy = date.today()
        self.lbl_fecha.setText(hoy.strftime("%d/%m/%Y"))
        try:
            turno = obtener_turno_actual()
            self.lbl_turno.setText(f"{turno['nombre']} ({turno['horario']})")
            conn = get_connection()
            row = conn.execute(
                "SELECT COUNT(*), IFNULL(SUM(total), 0) FROM orders WHERE shift_key=? AND estado='pagada'",
                (turno["shift_key"],),
            ).fetchone()
            conn.close()
            cant = row[0] if row else 0
            total = row[1] if row else 0
            etiqueta = "venta turno" if cant == 1 else "ventas turno"
            self.lbl_comandas_hoy.setText(f"{cant} {etiqueta}")
            self.lbl_total_hoy.setText(format_money(total))
        except Exception:
            pass
