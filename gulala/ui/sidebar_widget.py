from PyQt6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QFrame, QLabel
from PyQt6.QtCore import pyqtSignal, Qt, QSize
from PyQt6.QtGui import QIcon

from config import (
    COLOR_ORANGE, COLOR_YELLOW, COLOR_YELLOW_SOFT,
    COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER, COLOR_BROWN, COLOR_BROWN_MUTED,
    get_icon_path,
)


class SidebarWidget(QWidget):
    """Sidebar izquierdo colapsable con los íconos personalizados de GULALA."""

    nav_clicked = pyqtSignal(str)

    ANCHO_ABIERTO = 236
    ANCHO_COLAPSADO = 74

    def __init__(self):
        super().__init__()
        self._colapsado = False
        self.setFixedWidth(self.ANCHO_ABIERTO)
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#Sidebar {{
                background: {COLOR_CREAM_LIGHT};
                border-right: 1px solid {COLOR_BORDER};
            }}
            QPushButton {{
                text-align: left;
                padding: 8px 14px;
                border: 1px solid transparent;
                border-left: 4px solid transparent;
                background: transparent;
                font-size: 14px;
                font-weight: 800;
                color: {COLOR_BROWN};
                border-radius: 10px;
            }}
            QPushButton:hover {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
                border-color: {COLOR_BORDER};
            }}
            QPushButton[active="true"] {{
                background: {COLOR_ORANGE};
                color: #FFFFFF;
                border-color: {COLOR_ORANGE};
                border-left: 4px solid {COLOR_YELLOW};
            }}
            QPushButton[collapsed="true"] {{
                text-align: center;
                padding: 8px 0;
                border-left: none;
            }}
            QPushButton#BtnToggle {{
                font-size: 17px;
                font-weight: 800;
                color: {COLOR_BROWN};
                border: none;
                border-radius: 8px;
                padding: 8px 12px;
            }}
            QPushButton#BtnToggle:hover {{
                background: {COLOR_YELLOW_SOFT};
                color: {COLOR_BROWN};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(6)

        self.btn_toggle = QPushButton("☰")
        self.btn_toggle.setObjectName("BtnToggle")
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setToolTip("Contraer / expandir menú")
        self.btn_toggle.clicked.connect(self._toggle)
        layout.addWidget(self.btn_toggle)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"QFrame {{ background: {COLOR_BORDER}; border: none; }}")
        layout.addWidget(sep)
        layout.addSpacing(4)

        self._botones_nav = {}
        self._crear_boton(layout, "ventas", "ventas", "🌯", "VENTAS")
        self._crear_boton(layout, "dashboard", "mas_burritos", "📊", "VENTAS DEL TURNO")
        self._crear_boton(layout, "clientes", "clientes", "👥", "CLIENTES")
        self._crear_boton(layout, "productos", "productos", "📦", "PRODUCTOS")
        self._crear_boton(layout, "historial", "historial", "🕘", "HISTORIAL")

        layout.addStretch()

        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"QFrame {{ background: {COLOR_BORDER}; border: none; }}")
        layout.addWidget(sep2)

        self._ajustes_icon_path = get_icon_path("ajustes")
        self.btn_ajustes = QPushButton("  AJUSTES" if self._ajustes_icon_path else "⚙  AJUSTES")
        if self._ajustes_icon_path:
            self.btn_ajustes.setIcon(QIcon(self._ajustes_icon_path))
            self.btn_ajustes.setIconSize(QSize(32, 32))
        self.btn_ajustes.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ajustes.setToolTip("AJUSTES")
        self.btn_ajustes.clicked.connect(lambda: self._set_active("ajustes"))
        layout.addWidget(self.btn_ajustes)

        self.lbl_version = QLabel("GULALA POS • Auto-sync")
        self.lbl_version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_version.setStyleSheet(
            f"font-size: 10px; font-weight: 700; color: {COLOR_BROWN_MUTED}; padding-top: 4px; background: transparent;"
        )
        layout.addWidget(self.lbl_version)

        self._set_active("ventas")

    # ------------------------------------------------------------------
    def _crear_boton(self, layout, name, icon_name, fallback_emoji, texto):
        path = get_icon_path(icon_name)
        btn = QPushButton(f"  {texto}" if path else f"{fallback_emoji}  {texto}")
        if path:
            btn.setIcon(QIcon(path))
            btn.setIconSize(QSize(32, 32))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(texto)
        btn.clicked.connect(lambda: self._set_active(name))
        layout.addWidget(btn)
        self._botones_nav[name] = (btn, bool(path), fallback_emoji, texto)

    # ------------------------------------------------------------------
    def _toggle(self):
        self._colapsado = not self._colapsado
        self.setFixedWidth(self.ANCHO_COLAPSADO if self._colapsado else self.ANCHO_ABIERTO)
        self.lbl_version.setVisible(not self._colapsado)

        for btn, has_icon, emoji, texto in self._botones_nav.values():
            if self._colapsado:
                btn.setText("" if has_icon else emoji)
                btn.setIconSize(QSize(34, 34))
            else:
                btn.setText(f"  {texto}" if has_icon else f"{emoji}  {texto}")
                btn.setIconSize(QSize(32, 32))
            btn.setProperty("collapsed", "true" if self._colapsado else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if self._colapsado:
            self.btn_ajustes.setText("" if self._ajustes_icon_path else "⚙")
            self.btn_ajustes.setIconSize(QSize(34, 34))
        else:
            self.btn_ajustes.setText("  AJUSTES" if self._ajustes_icon_path else "⚙  AJUSTES")
            self.btn_ajustes.setIconSize(QSize(32, 32))
        self.btn_ajustes.setProperty("collapsed", "true" if self._colapsado else "false")
        self.btn_ajustes.style().unpolish(self.btn_ajustes)
        self.btn_ajustes.style().polish(self.btn_ajustes)

        self.updateGeometry()
        ventana = self.window()
        if ventana is not None:
            ventana.updateGeometry()
            if ventana.layout() is not None:
                ventana.layout().activate()

    # ------------------------------------------------------------------
    def _set_active(self, name):
        for n, (btn, _, _, _) in self._botones_nav.items():
            self._marcar(btn, n == name)
        self._marcar(self.btn_ajustes, name == "ajustes")
        self.nav_clicked.emit(name)

    @staticmethod
    def _marcar(btn, activo):
        btn.setProperty("active", "true" if activo else "false")
        btn.style().unpolish(btn)
        btn.style().polish(btn)
