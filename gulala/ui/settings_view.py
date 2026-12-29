from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QTabWidget
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon

from config import COLOR_BROWN, get_icon_path
from ui.settings_logo import LogoSettingsWidget
from ui.settings_ticket import TicketEditorWidget
from ui.settings_delivery import DeliverySettingsWidget
from ui.settings_printers import PrintersSettingsWidget
from ui.settings_points import PointsSettingsWidget
from ui.settings_shifts import ShiftsSettingsWidget
from ui.settings_data import DataSettingsWidget


class SettingsView(QWidget):
    """Vista AJUSTES / CONFIGURACIÓN del sistema GULALA."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        title = QLabel("AJUSTES / CONFIGURACIÓN")
        title.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLOR_BROWN};")
        layout.addWidget(title)

        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(24, 24))
        self.tab_logo = LogoSettingsWidget()
        self.tab_ticket = TicketEditorWidget()
        self.tab_printers = PrintersSettingsWidget()
        self.tab_delivery = DeliverySettingsWidget()
        self.tab_points = PointsSettingsWidget()
        self.tab_shifts = ShiftsSettingsWidget()
        self.tab_data = DataSettingsWidget()

        for widget, icon_name, label in (
            (self.tab_logo, "logo_sombrero", "Logo y marca"),
            (self.tab_ticket, "badge_slogan", "Editor de ticket"),
            (self.tab_printers, "peeking", "Impresoras"),
            (self.tab_delivery, "sparkle_point", "Tarifas delivery"),
            (self.tab_points, "mas_burritos", "Reglas de puntos"),
            (self.tab_shifts, "ventas", "Turnos por hora"),
            (self.tab_data, "historial", "Datos y respaldos"),
        ):
            p = get_icon_path(icon_name)
            if p:
                self.tabs.addTab(widget, QIcon(p), label)
            else:
                self.tabs.addTab(widget, label)

        layout.addWidget(self.tabs, stretch=1)

    def recargar(self):
        self.tab_logo.recargar()
        self.tab_ticket.recargar()
        self.tab_delivery.recargar()
        self.tab_points.recargar()
        self.tab_printers.recargar()
        self.tab_shifts.recargar()
        self.tab_data.recargar()
