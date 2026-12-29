from PyQt6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QVBoxLayout
from PyQt6.QtCore import QTimer

from config import (
    APP_NAME, COLOR_BG, COLOR_CREAM, COLOR_CREAM_LIGHT, COLOR_BORDER,
    COLOR_BORDER_STRONG, COLOR_ORANGE, COLOR_YELLOW, COLOR_YELLOW_SOFT,
    COLOR_BROWN, COLOR_BROWN_MUTED,
)
from database.connection import (
    get_db_fingerprint,
    obtener_turno_actual,
    verificar_y_archivar_turnos_vencidos,
)
from ui.sidebar_widget import SidebarWidget
from ui.header_widget import HeaderWidget
from ui.sales_view import SalesView
from ui.products_view import ProductsView
from ui.customers_view import CustomersView
from ui.settings_view import SettingsView
from ui.sales_history_view import SalesHistoryView
from ui.sales_dashboard_view import SalesDashboardView


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — Sistema de Punto de Venta")
        self.setMinimumSize(860, 540)
        self.resize(1340, 840)
        self._aplicar_tema_general()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------- Header superior ----------
        self.header = HeaderWidget()
        root.addWidget(self.header)

        # ---------- Cuerpo: Sidebar + Vistas ----------
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = SidebarWidget()
        body.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        body.addWidget(self.stack, stretch=1)

        root.addLayout(body, stretch=1)

        # ---------- Vistas ----------
        self.sales_view = SalesView()
        self.dashboard_view = SalesDashboardView()
        self.products_view = ProductsView()
        self.customers_view = CustomersView()
        self.history_view = SalesHistoryView()
        self.settings_view = SettingsView()

        self.views = {
            "ventas": self.sales_view,
            "dashboard": self.dashboard_view,
            "productos": self.products_view,
            "clientes": self.customers_view,
            "historial": self.history_view,
            "ajustes": self.settings_view,
        }
        for widget in self.views.values():
            self.stack.addWidget(widget)

        # ---------- Sincronización automática entre vistas ----------
        self._conectar_senales()

        # ---------- Navegación ----------
        self.sidebar.nav_clicked.connect(self._on_nav)
        self.stack.setCurrentWidget(self.sales_view)

        # ---------- Vigía automático de cambios externos en BD y cambio de turno ----------
        try:
            verificar_y_archivar_turnos_vencidos()
        except Exception:
            pass
        self._ultimo_shift_key = obtener_turno_actual()["shift_key"]
        self._last_fingerprint = self._obtener_fingerprint_seguro()
        self._sync_timer = QTimer(self)
        self._sync_timer.setInterval(3000)  # cada 3s revisa cambios en SQLite y cambio de turno
        self._sync_timer.timeout.connect(self._verificar_cambios_externos)
        self._sync_timer.start()

    # ------------------------------------------------------------------
    def _conectar_senales(self):
        # Cuando se concreta una venta -> actualizar clientes, historial y header
        self.sales_view.venta_realizada.connect(self._on_venta_realizada)
        # Cuando se crea un cliente rápido desde la venta -> actualizar clientes
        self.sales_view.order_panel.clientes_modificados.connect(self._on_clientes_modificados)
        # Cuando se agrega/edita/elimina un cliente -> actualizar panel de venta e historial
        self.customers_view.clientes_modificados.connect(self._on_clientes_modificados)
        # Cuando cambia cualquier producto, ingrediente, extra, acompañamiento o bebida
        self.products_view.catalogo_modificado.connect(self._on_catalogo_modificado)
        # Ajustes -> header, ticket preview y tarifas de delivery en vivo
        self.settings_view.tab_logo.logo_cambiado.connect(self._on_logo_o_ticket_cambiado)
        self.settings_view.tab_ticket.ticket_actualizado.connect(self._on_logo_o_ticket_cambiado)
        self.settings_view.tab_delivery.tarifas_modificadas.connect(
            self.sales_view.order_panel.refrescar_datos
        )
        self.settings_view.tab_shifts.turnos_modificados.connect(self._on_datos_restaurados)
        self.settings_view.tab_data.datos_restaurados.connect(self._on_datos_restaurados)
        self.history_view.historial_modificado.connect(self._on_datos_restaurados)
        self.dashboard_view.turno_cerrado.connect(self._on_datos_restaurados)

    def _on_venta_realizada(self):
        self.header.actualizar_resumen()
        self.customers_view.recargar()
        self.history_view.recargar()
        self.dashboard_view.recargar()
        self._last_fingerprint = self._obtener_fingerprint_seguro()

    def _on_clientes_modificados(self):
        self.customers_view.recargar()
        self.sales_view.order_panel.refrescar_datos()
        self.history_view.recargar()
        self._last_fingerprint = self._obtener_fingerprint_seguro()

    def _on_catalogo_modificado(self):
        self.sales_view.recargar_grilla()
        self._last_fingerprint = self._obtener_fingerprint_seguro()

    def _on_logo_o_ticket_cambiado(self):
        self.header.actualizar_logo()
        self.settings_view.tab_ticket.actualizar_preview()
        self._last_fingerprint = self._obtener_fingerprint_seguro()

    def _on_datos_restaurados(self):
        self._last_fingerprint = self._obtener_fingerprint_seguro()
        self.recargar_todo()

    def _obtener_fingerprint_seguro(self):
        try:
            return get_db_fingerprint()
        except Exception:
            return None

    def _verificar_cambios_externos(self):
        cambio_turno = False
        try:
            archivados = verificar_y_archivar_turnos_vencidos()
            actual_key = obtener_turno_actual()["shift_key"]
            if archivados or actual_key != self._ultimo_shift_key:
                self._ultimo_shift_key = actual_key
                cambio_turno = True
        except Exception:
            pass

        fp = self._obtener_fingerprint_seguro()
        if cambio_turno or (fp is not None and fp != self._last_fingerprint):
            self._last_fingerprint = fp
            self.recargar_todo()

    def recargar_todo(self):
        """Refresca todas las vistas y el encabezado manteniendo filtros y selección."""
        self.header.actualizar_logo()
        self.header.actualizar_resumen()
        self.sales_view.recargar_todo()
        self.dashboard_view.recargar()
        self.customers_view.recargar()
        self.products_view.recargar()
        self.history_view.recargar()
        self.settings_view.recargar()

    # ------------------------------------------------------------------
    def _aplicar_tema_general(self):
        self.setStyleSheet(f"""
            QMainWindow {{ background: {COLOR_BG}; }}
            QWidget {{ font-family: "Segoe UI", Arial, sans-serif; color: {COLOR_BROWN}; }}

            QDialog {{ background: {COLOR_BG}; }}

            QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox, QSpinBox, QTextEdit {{
                background: #FFFFFF;
                border: 1.5px solid {COLOR_BORDER};
                border-radius: 7px;
                padding: 5px 9px;
                font-size: 13px;
                color: {COLOR_BROWN};
            }}
            QCheckBox::indicator {{
                width: 15px;
                height: 15px;
                border: 1.5px solid {COLOR_BORDER_STRONG};
                border-radius: 4px;
                background: #FFFFFF;
            }}
            QCheckBox::indicator:checked {{
                background: {COLOR_ORANGE};
                border-color: {COLOR_ORANGE};
            }}
            QCheckBox::indicator:hover {{
                border-color: {COLOR_ORANGE};
            }}
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus,
            QDoubleSpinBox:focus, QSpinBox:focus, QTextEdit:focus {{
                border-color: {COLOR_ORANGE};
            }}
            QComboBox QAbstractItemView {{
                background: #FFFFFF;
                border: 1px solid {COLOR_BORDER};
                selection-background-color: {COLOR_CREAM};
                selection-color: {COLOR_BROWN};
                color: {COLOR_BROWN};
            }}

            QTableWidget {{
                background: #FFFFFF;
                alternate-background-color: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
                gridline-color: {COLOR_CREAM};
                font-size: 13px;
                color: {COLOR_BROWN};
                selection-background-color: {COLOR_YELLOW_SOFT};
                selection-color: {COLOR_BROWN};
            }}
            QHeaderView::section {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
                font-weight: 800;
                font-size: 12px;
                border: none;
                border-bottom: 2px solid {COLOR_BORDER_STRONG};
                padding: 8px 6px;
            }}

            QTabWidget::pane {{
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
                background: #FFFFFF;
            }}
            QTabBar::tab {{
                background: {COLOR_CREAM_LIGHT};
                border: 1px solid {COLOR_BORDER};
                border-bottom: none;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                padding: 9px 18px;
                margin-right: 4px;
                font-weight: 700;
                color: {COLOR_BROWN_MUTED};
            }}
            QTabBar::tab:selected {{
                background: #FFFFFF;
                color: {COLOR_ORANGE};
                border-top: 3px solid {COLOR_ORANGE};
                border-bottom: 1px solid #FFFFFF;
            }}
            QTabBar::tab:hover:!selected {{
                background: {COLOR_CREAM};
                color: {COLOR_BROWN};
            }}

            QScrollBar:vertical {{ width: 10px; background: transparent; margin: 0; }}
            QScrollBar::handle:vertical {{
                background: {COLOR_BORDER_STRONG};
                border-radius: 5px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {COLOR_ORANGE}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 0; }}
            QScrollBar::handle:horizontal {{
                background: {COLOR_BORDER_STRONG};
                border-radius: 5px;
                min-width: 30px;
            }}
            QScrollBar::handle:horizontal:hover {{ background: {COLOR_ORANGE}; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

            QMessageBox {{ background: {COLOR_BG}; }}
            QMessageBox QLabel {{ color: {COLOR_BROWN}; font-size: 13px; }}
            QToolTip {{
                background: {COLOR_BROWN};
                color: {COLOR_CREAM};
                border: 1px solid {COLOR_YELLOW};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }}
        """)

    # ------------------------------------------------------------------
    def _on_nav(self, name: str):
        if name not in self.views:
            return
        self.stack.setCurrentWidget(self.views[name])
        self.header.actualizar_resumen()

        if name == "ventas":
            self.sales_view.recargar_todo()
            self.header.actualizar_logo()
        elif name == "dashboard":
            self.dashboard_view.recargar()
        elif name == "clientes":
            self.customers_view.recargar()
        elif name == "productos":
            self.products_view.recargar()
        elif name == "historial":
            self.history_view.recargar()
        elif name == "ajustes":
            self.settings_view.recargar()
        self._last_fingerprint = self._obtener_fingerprint_seguro()
