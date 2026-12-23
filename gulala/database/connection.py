import sqlite3
import os
import sys
import shutil
import glob
from datetime import datetime

# Asegurar que config sea importable tanto desde paquete como directo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (  # noqa: E402
    DB_PATH, DATA_DIR, BACKUPS_DIR, PDF_BACKUP_DIR,
    BUNDLED_DB_PATH, DEFAULT_LOGO_PATH, LOGO_PATH, IS_FROZEN,
)


def bootstrap_user_data():
    """
    Prepara la carpeta persistente de datos de la aplicación de escritorio.
    En la primera ejecución del ejecutable independiente, copia la base de datos
    inicial empaquetada (con todos los datos existentes) y el logo por defecto
    para que la app conserve lo anterior y guarde todos los datos nuevos ahí.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(BACKUPS_DIR, exist_ok=True)
    os.makedirs(PDF_BACKUP_DIR, exist_ok=True)

    primera_vez = not os.path.exists(DB_PATH)
    if primera_vez and os.path.exists(BUNDLED_DB_PATH):
        shutil.copy2(BUNDLED_DB_PATH, DB_PATH)

    if IS_FROZEN and primera_vez and not os.path.exists(LOGO_PATH) and os.path.exists(DEFAULT_LOGO_PATH):
        try:
            shutil.copy2(DEFAULT_LOGO_PATH, LOGO_PATH)
        except Exception:
            pass


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def init_db():
    bootstrap_user_data()
    conn = get_connection()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    except Exception:
        pass
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    CREATE TABLE IF NOT EXISTS delivery_zones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        km_desde REAL NOT NULL,
        km_hasta REAL NOT NULL,
        precio INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE
    );
    CREATE TABLE IF NOT EXISTS ingredients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE
    );
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        category_id INTEGER NOT NULL,
        precio_con_papas INTEGER NOT NULL,
        precio_con_nachos INTEGER NOT NULL,
        tiene_opcion_proteina INTEGER DEFAULT 1,
        descripcion TEXT,
        activo INTEGER DEFAULT 1,
        FOREIGN KEY (category_id) REFERENCES categories(id)
    );
    CREATE TABLE IF NOT EXISTS product_ingredients (
        product_id INTEGER NOT NULL,
        ingredient_id INTEGER NOT NULL,
        PRIMARY KEY (product_id, ingredient_id),
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
        FOREIGN KEY (ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS combo_sides (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        precio INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS combo_drinks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        precio INTEGER NOT NULL,
        categoria TEXT DEFAULT 'GASEOSAS'
    );
    CREATE TABLE IF NOT EXISTS extras (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        precio INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS order_item_extras (
        order_item_id INTEGER NOT NULL,
        extra_id INTEGER NOT NULL,
        PRIMARY KEY (order_item_id, extra_id),
        FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
        FOREIGN KEY (extra_id) REFERENCES extras(id)
    );
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        dni TEXT NOT NULL UNIQUE,
        whatsapp TEXT,
        puntos_acumulados INTEGER DEFAULT 0,
        creado_en TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        numero INTEGER NOT NULL,
        fecha TEXT NOT NULL,
        creado_en TEXT NOT NULL,
        customer_id INTEGER,
        customer_name TEXT,
        subtotal INTEGER DEFAULT 0,
        descuento INTEGER DEFAULT 0,
        km_delivery REAL DEFAULT 0,
        costo_delivery INTEGER DEFAULT 0,
        observaciones TEXT,
        medio_pago TEXT,
        total INTEGER DEFAULT 0,
        estado TEXT DEFAULT 'pagada',
        impreso_ticket INTEGER DEFAULT 0,
        impreso_comanda INTEGER DEFAULT 0,
        FOREIGN KEY (customer_id) REFERENCES customers(id)
    );
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER,
        nombre_snapshot TEXT NOT NULL,
        precio_snapshot INTEGER NOT NULL,
        puntos_snapshot INTEGER DEFAULT 0,
        opcion_proteina TEXT,
        qty INTEGER DEFAULT 1,
        es_manual INTEGER DEFAULT 0,
        nota_cocina TEXT,
        total_linea INTEGER NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS order_item_exclusions (
        order_item_id INTEGER NOT NULL,
        ingredient_id INTEGER NOT NULL,
        PRIMARY KEY (order_item_id, ingredient_id),
        FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
        FOREIGN KEY (ingredient_id) REFERENCES ingredients(id)
    );
    CREATE TABLE IF NOT EXISTS order_item_additions (
        order_item_id INTEGER NOT NULL,
        ingredient_id INTEGER NOT NULL,
        PRIMARY KEY (order_item_id, ingredient_id),
        FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
        FOREIGN KEY (ingredient_id) REFERENCES ingredients(id)
    );
    CREATE TABLE IF NOT EXISTS order_item_side (
        order_item_id INTEGER NOT NULL,
        side_id INTEGER NOT NULL,
        PRIMARY KEY (order_item_id, side_id),
        FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
        FOREIGN KEY (side_id) REFERENCES combo_sides(id)
    );
    CREATE TABLE IF NOT EXISTS order_item_drink (
        order_item_id INTEGER NOT NULL,
        drink_id INTEGER NOT NULL,
        PRIMARY KEY (order_item_id, drink_id),
        FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
        FOREIGN KEY (drink_id) REFERENCES combo_drinks(id)
    );
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipo TEXT NOT NULL,
        fuente TEXT,
        order_id INTEGER,
        fecha TEXT NOT NULL,
        creado_en TEXT NOT NULL,
        categoria TEXT,
        descripcion TEXT,
        monto INTEGER NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id)
    );
    """)
    conn.commit()

    # Migración: agregar columna puntos si la tabla ya existía sin ella
    try:
        cols = [row[1] for row in cur.execute("PRAGMA table_info(products)").fetchall()]
        if "puntos" not in cols:
            cur.execute("ALTER TABLE products ADD COLUMN puntos INTEGER DEFAULT 0")
            conn.commit()
    except Exception:
        pass

    # Migración: categoría de bebidas (GASEOSAS / OTROS)
    try:
        cols = [row[1] for row in cur.execute("PRAGMA table_info(combo_drinks)").fetchall()]
        if "categoria" not in cols:
            cur.execute("ALTER TABLE combo_drinks ADD COLUMN categoria TEXT DEFAULT 'GASEOSAS'")
            conn.commit()
    except Exception:
        pass

    conn.close()
    try:
        crear_backup_automatico()
    except Exception:
        pass


def exportar_backup(destino_path: str) -> str:
    """Genera una copia de seguridad consistente de la base de datos usando la API de respaldo de SQLite."""
    destino_abs = os.path.abspath(destino_path)
    os.makedirs(os.path.dirname(destino_abs), exist_ok=True)
    src = get_connection()
    dst = sqlite3.connect(destino_abs)
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()
    return destino_abs


def crear_backup_automatico(max_backups: int = 14):
    """Guarda un respaldo automático diario en BACKUPS_DIR y conserva los últimos max_backups."""
    if not os.path.exists(DB_PATH):
        return None
    os.makedirs(BACKUPS_DIR, exist_ok=True)
    hoy = datetime.now().strftime("%Y-%m-%d")
    ruta_hoy = os.path.join(BACKUPS_DIR, f"gulala_auto_{hoy}.db")
    if not os.path.exists(ruta_hoy):
        exportar_backup(ruta_hoy)
    archivos = sorted(glob.glob(os.path.join(BACKUPS_DIR, "gulala_auto_*.db")))
    while len(archivos) > max_backups:
        viejo = archivos.pop(0)
        try:
            os.remove(viejo)
        except OSError:
            pass
    return ruta_hoy


def restaurar_backup(origen_path: str):
    """
    Valida y restaura una copia de seguridad .db sobre la base activa,
    guardando antes un respaldo preventivo automático.
    """
    if not os.path.exists(origen_path):
        raise FileNotFoundError("El archivo de respaldo seleccionado no existe.")

    check_conn = sqlite3.connect(origen_path)
    try:
        tablas = {
            r[0]
            for r in check_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    finally:
        check_conn.close()

    requeridas = {"products", "orders", "customers", "settings"}
    faltantes = requeridas - tablas
    if faltantes:
        raise ValueError(
            "El archivo seleccionado no parece ser un respaldo válido de GULALA "
            f"(faltan tablas: {', '.join(sorted(faltantes))})."
        )

    os.makedirs(BACKUPS_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if os.path.exists(DB_PATH):
        exportar_backup(os.path.join(BACKUPS_DIR, f"gulala_pre_restauracion_{ts}.db"))

    src = sqlite3.connect(origen_path)
    dst = get_connection()
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()

    init_db()


def obtener_resumen_datos() -> dict:
    """Devuelve estadísticas y rutas actuales de la base de datos persistente."""
    info = {
        "db_path": DB_PATH,
        "data_dir": DATA_DIR,
        "backups_dir": BACKUPS_DIR,
        "pdf_dir": PDF_BACKUP_DIR,
        "db_size_bytes": os.path.getsize(DB_PATH) if os.path.exists(DB_PATH) else 0,
        "orders": 0,
        "customers": 0,
        "products": 0,
        "auto_backups": 0,
    }
    try:
        conn = get_connection()
        cur = conn.cursor()
        info["orders"] = cur.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        info["customers"] = cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        info["products"] = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        conn.close()
    except Exception:
        pass
    try:
        if os.path.exists(BACKUPS_DIR):
            info["auto_backups"] = len(glob.glob(os.path.join(BACKUPS_DIR, "*.db")))
    except Exception:
        pass
    return info


def get_db_fingerprint():
    """
    Devuelve una tupla liviana que cambia cuando se agregan, editan o eliminan
    registros en las tablas principales. Permite auto-refrescar vistas sin parpadeo.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        tables = (
            "products", "product_ingredients", "ingredients", "categories",
            "extras", "combo_sides", "combo_drinks", "customers",
            "orders", "delivery_zones",
        )
        parts = []
        for t in tables:
            cnt = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            parts.append(cnt)
        # Detectar también cambios de texto/precio/puntos/logo
        cust_sum = cur.execute(
            "SELECT IFNULL(SUM(puntos_acumulados), 0), IFNULL(GROUP_CONCAT(nombre), '') FROM customers"
        ).fetchone()
        prod_sum = cur.execute(
            "SELECT IFNULL(SUM(precio_con_papas + precio_con_nachos + activo + IFNULL(puntos, 0)), 0), "
            "IFNULL(GROUP_CONCAT(nombre), '') FROM products"
        ).fetchone()
        ord_sum = cur.execute(
            "SELECT IFNULL(MAX(id), 0), IFNULL(SUM(total), 0) FROM orders"
        ).fetchone()
        ing_names = cur.execute(
            "SELECT IFNULL(GROUP_CONCAT(nombre), '') FROM ingredients"
        ).fetchone()[0]
        ext_sum = cur.execute(
            "SELECT IFNULL(SUM(precio), 0), IFNULL(GROUP_CONCAT(nombre), '') FROM extras"
        ).fetchone()
        side_sum = cur.execute(
            "SELECT IFNULL(SUM(precio), 0), IFNULL(GROUP_CONCAT(nombre), '') FROM combo_sides"
        ).fetchone()
        drink_sum = cur.execute(
            "SELECT IFNULL(SUM(precio), 0), IFNULL(GROUP_CONCAT(nombre || IFNULL(categoria,'')), '') FROM combo_drinks"
        ).fetchone()
        zone_sum = cur.execute(
            "SELECT IFNULL(SUM(precio + km_desde + km_hasta), 0) FROM delivery_zones"
        ).fetchone()[0]
        set_len = cur.execute(
            "SELECT IFNULL(SUM(LENGTH(IFNULL(value,''))), 0) FROM settings"
        ).fetchone()[0]
        return (
            tuple(parts),
            cust_sum[0], cust_sum[1],
            prod_sum[0], prod_sum[1],
            ord_sum[0], ord_sum[1],
            ing_names,
            ext_sum[0], ext_sum[1],
            side_sum[0], side_sum[1],
            drink_sum[0], drink_sum[1],
            zone_sum,
            set_len,
        )
    finally:
        conn.close()


def delete_ingredient_safely(ingredient_id: int):
    """Elimina un ingrediente y sus referencias en recetas e historial de forma segura."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM product_ingredients WHERE ingredient_id=?", (ingredient_id,))
        cur.execute("DELETE FROM order_item_exclusions WHERE ingredient_id=?", (ingredient_id,))
        cur.execute("DELETE FROM order_item_additions WHERE ingredient_id=?", (ingredient_id,))
        cur.execute("DELETE FROM ingredients WHERE id=?", (ingredient_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_extra_safely(extra_id: int):
    """Elimina un extra y sus vínculos en órdenes históricas (preservando montos/snapshots)."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM order_item_extras WHERE extra_id=?", (extra_id,))
        cur.execute("DELETE FROM extras WHERE id=?", (extra_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_side_safely(side_id: int):
    """Elimina un acompañamiento y sus vínculos en órdenes históricas."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM order_item_side WHERE side_id=?", (side_id,))
        cur.execute("DELETE FROM combo_sides WHERE id=?", (side_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_drink_safely(drink_id: int):
    """Elimina una bebida y sus vínculos en órdenes históricas."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM order_item_drink WHERE drink_id=?", (drink_id,))
        cur.execute("DELETE FROM combo_drinks WHERE id=?", (drink_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
