import os
import sys

IS_FROZEN = getattr(sys, "frozen", False)

if IS_FROZEN:
    # Recursos de solo lectura empaquetados dentro del ejecutable
    BUNDLE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    EXE_DIR = os.path.dirname(os.path.abspath(sys.executable))
    # Carpeta persistente de datos del usuario (siempre escribible y separada del .exe)
    if os.environ.get("GULALA_DATA_DIR"):
        DATA_DIR = os.path.abspath(os.environ["GULALA_DATA_DIR"])
    elif os.path.exists(os.path.join(EXE_DIR, "portable.flag")):
        DATA_DIR = os.path.join(EXE_DIR, "datos_gulala")
    else:
        local_appdata = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        DATA_DIR = os.path.join(local_appdata, "GULALA")
else:
    BUNDLE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_DIR = BUNDLE_DIR
    DATA_DIR = os.path.abspath(os.environ["GULALA_DATA_DIR"]) if os.environ.get("GULALA_DATA_DIR") else BUNDLE_DIR

BASE_DIR = BUNDLE_DIR
RESOURCES_DIR = os.path.join(BUNDLE_DIR, "resources")
ICONS_DIR = os.path.join(RESOURCES_DIR, "icons")
DEFAULT_LOGO_PATH = os.path.join(RESOURCES_DIR, "logo_gulala.png")
APP_ICON_PATH = os.path.join(RESOURCES_DIR, "gulala.ico")
BUNDLED_DB_PATH = os.path.join(BUNDLE_DIR, "seed_data", "gulala.db")

DB_PATH = os.path.join(DATA_DIR, "gulala.db")
LOGO_PATH = os.path.join(DATA_DIR, "logo_gulala.png") if IS_FROZEN else DEFAULT_LOGO_PATH
PDF_BACKUP_DIR = os.path.join(DATA_DIR, "respaldos_pdf")
BACKUPS_DIR = os.path.join(DATA_DIR, "backups")
SHIFTS_ARCHIVE_DIR = os.path.join(DATA_DIR, "turnos_guardados")


def get_icon_path(name: str) -> str:
    """Devuelve la ruta al ícono PNG personalizado de GULALA (o cadena vacía si no existe)."""
    path = os.path.join(ICONS_DIR, f"{name}.png")
    return path if os.path.exists(path) else ""

APP_NAME = "GULALA"
APP_SLOGAN = "Hace caso a tu antojo"

# ============================================================
# PALETA DE COLORES MARCA — GULALA
# Orange: #EC6426 | Yellow: #F8A91F | Cream: #FDE3CF | Brown: #632713
# ============================================================
COLOR_ORANGE = "#EC6426"
COLOR_ORANGE_HOVER = "#D14F16"
COLOR_YELLOW = "#F8A91F"
COLOR_YELLOW_HOVER = "#E09210"
COLOR_YELLOW_SOFT = "#FEF0D1"
COLOR_CREAM = "#FDE3CF"
COLOR_CREAM_LIGHT = "#FEF3E9"
COLOR_BG = "#FFF8F2"
COLOR_SURFACE = "#FFFFFF"
COLOR_BORDER = "#F3C7A3"
COLOR_BORDER_STRONG = "#E8A776"
COLOR_BROWN = "#632713"
COLOR_BROWN_MUTED = "#8F5139"
COLOR_BROWN_DARK = "#4A1C0D"

# Alias de compatibilidad
COLOR_PRIMARIO = COLOR_ORANGE
COLOR_PRIMARIO_HOVER = COLOR_ORANGE_HOVER
COLOR_PRIMARIO_SOFT = "rgba(236, 100, 38, 0.12)"
COLOR_PRIMARIO_CLARO = COLOR_YELLOW
COLOR_NARANJA_MEDIO = COLOR_YELLOW
COLOR_NARANJA_SUAVE = COLOR_BORDER
COLOR_NARANJA_MUY_SUAVE = COLOR_CREAM

# Colores semánticos armonizados
COLOR_EXITO = COLOR_ORANGE
COLOR_EXITO_SOFT = COLOR_PRIMARIO_SOFT
COLOR_PELIGRO = "#B91C1C"
COLOR_PELIGRO_HOVER = "#991B1B"
COLOR_PELIGRO_SOFT = "#FEE2E2"
COLOR_ADVERTENCIA = COLOR_YELLOW

# Tarifas de delivery por km (tramos hasta 10 km)
DELIVERY_ZONES = [
    (0.0, 1.5, 1500),
    (1.6, 2.5, 2000),
    (2.6, 3.5, 2500),
    (3.6, 4.5, 3000),
    (4.6, 5.5, 3500),
    (5.6, 6.5, 4500),
    (6.6, 7.5, 5000),
    (7.6, 8.5, 5500),
    (8.6, 9.5, 6000),
    (9.6, 10.0, 6500),
]

MAX_DELIVERY_KM = 10.0

# Colores para tarjetas de burritos (armonía Orange / Yellow / Brown)
BURRITO_COLORS = {
    "CHAYERO": "#EC6426",
    "CHIMUELO": "#D9571C",
    "MEXICANO": "#F8A91F",
    "ORTEGA": "#8B3A18",
    "MERO MERO": "#632713",
}

BURRITO_COLORS_HOVER = {
    "CHAYERO": "#D14F16",
    "CHIMUELO": "#B84412",
    "MEXICANO": "#E09210",
    "ORTEGA": "#6F2D12",
    "MERO MERO": "#4A1C0D",
}

BURRITO_TEXT_COLORS = {
    "MEXICANO": COLOR_BROWN,
}

# Paleta cíclica para productos nuevos agregados desde PRODUCTOS
CARD_PALETTE = [
    ("#EC6426", "#D14F16", "#FFFFFF"),
    ("#632713", "#4A1C0D", "#FDE3CF"),
    ("#F8A91F", "#E09210", "#632713"),
    ("#C94A18", "#A93B10", "#FFFFFF"),
    ("#8B3A18", "#6F2D12", "#FFF8F2"),
]


def get_product_card_colors(nombre: str, index: int = 0):
    """Devuelve (bg, hover, fg) consistente para una tarjeta de producto."""
    key = (nombre or "").strip().upper()
    if key in BURRITO_COLORS:
        return (
            BURRITO_COLORS[key],
            BURRITO_COLORS_HOVER.get(key, COLOR_ORANGE_HOVER),
            BURRITO_TEXT_COLORS.get(key, "#FFFFFF"),
        )
    return CARD_PALETTE[index % len(CARD_PALETTE)]


def format_money(amount):
    """Formatea dinero al estilo $15.500 (puntos como miles)."""
    try:
        n = int(round(float(amount)))
    except (TypeError, ValueError):
        n = 0
    return f"${n:,}".replace(",", ".")


# Estilos reutilizables de botones
BTN_PRIMARY_QSS = f"""
    QPushButton {{
        background: {COLOR_ORANGE};
        color: #FFFFFF;
        font-weight: 700;
        padding: 8px 16px;
        border-radius: 8px;
        border: none;
        font-size: 13px;
    }}
    QPushButton:hover {{ background: {COLOR_ORANGE_HOVER}; }}
    QPushButton:disabled {{ background: {COLOR_BORDER}; color: {COLOR_BROWN_MUTED}; }}
"""

BTN_SECONDARY_QSS = f"""
    QPushButton {{
        background: {COLOR_CREAM};
        color: {COLOR_BROWN};
        font-weight: 700;
        padding: 7px 14px;
        border-radius: 8px;
        border: 1px solid {COLOR_BORDER_STRONG};
        font-size: 12px;
    }}
    QPushButton:hover {{ background: {COLOR_YELLOW_SOFT}; border-color: {COLOR_YELLOW}; }}
"""

BTN_ACCENT_QSS = f"""
    QPushButton {{
        background: {COLOR_YELLOW};
        color: {COLOR_BROWN};
        font-weight: 800;
        padding: 8px 16px;
        border-radius: 8px;
        border: none;
        font-size: 13px;
    }}
    QPushButton:hover {{ background: {COLOR_YELLOW_HOVER}; }}
"""

BTN_DANGER_OUTLINE_QSS = f"""
    QPushButton {{
        background: transparent;
        color: {COLOR_PELIGRO};
        font-weight: 700;
        padding: 6px 12px;
        border-radius: 8px;
        border: 1px solid #FCA5A5;
        font-size: 12px;
    }}
    QPushButton:hover {{ background: {COLOR_PELIGRO_SOFT}; border-color: {COLOR_PELIGRO}; }}
"""

BTN_ICON_EDIT_QSS = f"""
    QPushButton {{
        background: {COLOR_CREAM_LIGHT};
        color: {COLOR_BROWN};
        border: 1px solid {COLOR_BORDER};
        border-radius: 6px;
        font-size: 13px;
        padding: 3px 7px;
    }}
    QPushButton:hover {{ background: {COLOR_YELLOW_SOFT}; border-color: {COLOR_YELLOW}; }}
"""

BTN_ICON_DEL_QSS = f"""
    QPushButton {{
        background: #FFF5F5;
        color: {COLOR_PELIGRO};
        border: 1px solid #FECACA;
        border-radius: 6px;
        font-size: 13px;
        padding: 3px 7px;
    }}
    QPushButton:hover {{ background: {COLOR_PELIGRO_SOFT}; border-color: {COLOR_PELIGRO}; }}
"""
