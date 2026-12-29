import sqlite3
import os
import sys
import shutil
import glob
import csv
import re
from datetime import datetime, timedelta

# Asegurar que config sea importable tanto desde paquete como directo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (  # noqa: E402
    DB_PATH, DATA_DIR, BACKUPS_DIR, PDF_BACKUP_DIR, SHIFTS_ARCHIVE_DIR,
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
    os.makedirs(SHIFTS_ARCHIVE_DIR, exist_ok=True)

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
        dni TEXT UNIQUE,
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
    CREATE TABLE IF NOT EXISTS shifts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        hora_inicio TEXT NOT NULL,
        hora_fin TEXT NOT NULL,
        activo INTEGER DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS shift_closures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shift_key TEXT NOT NULL UNIQUE,
        turno_nombre TEXT NOT NULL,
        turno_horario TEXT,
        fecha_turno TEXT NOT NULL,
        cerrado_en TEXT NOT NULL,
        cantidad_ordenes INTEGER DEFAULT 0,
        total_efectivo INTEGER DEFAULT 0,
        total_tarjeta INTEGER DEFAULT 0,
        total_transferencia INTEGER DEFAULT 0,
        total_delivery INTEGER DEFAULT 0,
        total_general INTEGER DEFAULT 0,
        archivo_respaldo TEXT
    );
    """)
    conn.commit()

    # Migración: agregar columnas puntos, es_combo_doble y cantidad_items_combo si la tabla ya existía sin ellas
    try:
        cols = [row[1] for row in cur.execute("PRAGMA table_info(products)").fetchall()]
        if "puntos" not in cols:
            cur.execute("ALTER TABLE products ADD COLUMN puntos INTEGER DEFAULT 0")
        if "es_combo_doble" not in cols:
            cur.execute("ALTER TABLE products ADD COLUMN es_combo_doble INTEGER DEFAULT 0")
        if "cantidad_items_combo" not in cols:
            cur.execute("ALTER TABLE products ADD COLUMN cantidad_items_combo INTEGER DEFAULT 2")
        conn.commit()
    except Exception:
        pass

    # Migración: permitir clientes sin DNI (dni nullable, manteniendo unicidad cuando se ingresa)
    try:
        c_info = cur.execute("PRAGMA table_info(customers)").fetchall()
        dni_col = next((row for row in c_info if row[1] == "dni"), None)
        if dni_col is not None and dni_col[3] == 1:  # notnull == 1
            cur.execute("PRAGMA foreign_keys = OFF")
            cur.execute("""
                CREATE TABLE customers_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    dni TEXT UNIQUE,
                    whatsapp TEXT,
                    puntos_acumulados INTEGER DEFAULT 0,
                    creado_en TEXT NOT NULL
                )
            """)
            cur.execute("""
                INSERT INTO customers_new (id, nombre, dni, whatsapp, puntos_acumulados, creado_en)
                SELECT id, nombre, NULLIF(TRIM(dni), ''), whatsapp, puntos_acumulados, creado_en
                FROM customers
            """)
            cur.execute("DROP TABLE customers")
            cur.execute("ALTER TABLE customers_new RENAME TO customers")
            conn.commit()
            cur.execute("PRAGMA foreign_keys = ON")
    except Exception:
        try:
            conn.rollback()
            cur.execute("PRAGMA foreign_keys = ON")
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

    # Migración: columnas de Llamador, Turno y Pago mixto en orders
    try:
        cols = [row[1] for row in cur.execute("PRAGMA table_info(orders)").fetchall()]
        for col_name, col_def in (
            ("llamador", "TEXT DEFAULT ''"),
            ("turno_nombre", "TEXT DEFAULT ''"),
            ("turno_horario", "TEXT DEFAULT ''"),
            ("shift_key", "TEXT DEFAULT ''"),
            ("monto_efectivo", "INTEGER DEFAULT 0"),
            ("monto_transferencia", "INTEGER DEFAULT 0"),
        ):
            if col_name not in cols:
                cur.execute(f"ALTER TABLE orders ADD COLUMN {col_name} {col_def}")
        # Completar montos históricos que tenían 0 en monto_efectivo/monto_transferencia
        cur.execute(
            """
            UPDATE orders
            SET monto_efectivo = total
            WHERE IFNULL(monto_efectivo, 0) = 0
              AND IFNULL(monto_transferencia, 0) = 0
              AND LOWER(IFNULL(medio_pago, 'efectivo')) = 'efectivo'
              AND IFNULL(total, 0) > 0
            """
        )
        cur.execute(
            """
            UPDATE orders
            SET monto_transferencia = total
            WHERE IFNULL(monto_efectivo, 0) = 0
              AND IFNULL(monto_transferencia, 0) = 0
              AND LOWER(IFNULL(medio_pago, '')) = 'transferencia'
              AND IFNULL(total, 0) > 0
            """
        )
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


def limpiar_historial_ventas(incluir_clientes: bool = False):
    """
    Vacía el historial de ventas (órdenes, ítems y movimientos) y opcionalmente
    también los clientes, conservando intactos productos, ingredientes, extras,
    bebidas, acompañamientos, tarifas de delivery, logo y ajustes.
    Guarda un respaldo preventivo automático antes de limpiar.
    """
    os.makedirs(BACKUPS_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if os.path.exists(DB_PATH):
        try:
            exportar_backup(os.path.join(BACKUPS_DIR, f"gulala_pre_limpieza_{ts}.db"))
        except Exception:
            pass

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM transactions")
        cur.execute("DELETE FROM order_item_extras")
        cur.execute("DELETE FROM order_item_exclusions")
        cur.execute("DELETE FROM order_item_additions")
        cur.execute("DELETE FROM order_item_side")
        cur.execute("DELETE FROM order_item_drink")
        cur.execute("DELETE FROM order_items")
        cur.execute("DELETE FROM orders")
        cur.execute("DELETE FROM shift_closures")
        cur.execute("DELETE FROM settings WHERE key LIKE 'turno_manual_seq_%'")
        cur.execute(
            "DELETE FROM sqlite_sequence WHERE name IN ('orders', 'order_items', 'transactions', 'shift_closures')"
        )
        if incluir_clientes:
            cur.execute("DELETE FROM customers")
            cur.execute("DELETE FROM sqlite_sequence WHERE name = 'customers'")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ======================================================================
# GESTIÓN DE TURNOS POR HORA Y ARCHIVADO AUTOMÁTICO
# ======================================================================

def _hora_a_minutos(hhmm: str) -> int:
    try:
        partes = (hhmm or "00:00").strip().split(":")
        h = max(0, min(23, int(partes[0])))
        m = max(0, min(59, int(partes[1]) if len(partes) > 1 else 0))
        return h * 60 + m
    except Exception:
        return 0


def listar_turnos(solo_activos: bool = False):
    conn = get_connection()
    try:
        q = "SELECT id, nombre, hora_inicio, hora_fin, activo FROM shifts"
        if solo_activos:
            q += " WHERE activo = 1"
        q += " ORDER BY hora_inicio, id"
        return [dict(r) for r in conn.execute(q).fetchall()]
    finally:
        conn.close()


def _resolver_turno_base(ahora: datetime = None) -> dict:
    """Determina qué turno configurado corresponde a la fecha/hora dada (soporta cruce de medianoche)."""
    dt = ahora or datetime.now()
    now_min = dt.hour * 60 + dt.minute
    turnos = listar_turnos(solo_activos=True)

    for t in turnos:
        ini = _hora_a_minutos(t["hora_inicio"])
        fin = _hora_a_minutos(t["hora_fin"])
        if ini == fin:
            fecha_turno = dt.date().isoformat()
            return {
                "id": t["id"],
                "nombre": t["nombre"],
                "horario": f"{t['hora_inicio']} - {t['hora_fin']}",
                "fecha_turno": fecha_turno,
                "base_key": f"{fecha_turno}__T{t['id']}",
            }
        elif ini < fin:
            if ini <= now_min < fin:
                fecha_turno = dt.date().isoformat()
                return {
                    "id": t["id"],
                    "nombre": t["nombre"],
                    "horario": f"{t['hora_inicio']} - {t['hora_fin']}",
                    "fecha_turno": fecha_turno,
                    "base_key": f"{fecha_turno}__T{t['id']}",
                }
        else:
            # Turno que cruza medianoche (ej. 18:00 a 02:00)
            if now_min >= ini:
                fecha_turno = dt.date().isoformat()
                return {
                    "id": t["id"],
                    "nombre": t["nombre"],
                    "horario": f"{t['hora_inicio']} - {t['hora_fin']}",
                    "fecha_turno": fecha_turno,
                    "base_key": f"{fecha_turno}__T{t['id']}",
                }
            if now_min < fin:
                fecha_turno = (dt.date() - timedelta(days=1)).isoformat()
                return {
                    "id": t["id"],
                    "nombre": t["nombre"],
                    "horario": f"{t['hora_inicio']} - {t['hora_fin']}",
                    "fecha_turno": fecha_turno,
                    "base_key": f"{fecha_turno}__T{t['id']}",
                }

    fecha_turno = dt.date().isoformat()
    return {
        "id": None,
        "nombre": "Fuera de turno",
        "horario": "Sin horario activo",
        "fecha_turno": fecha_turno,
        "base_key": f"{fecha_turno}__FUERA",
    }


def obtener_turno_actual(ahora: datetime = None) -> dict:
    """
    Devuelve el turno activo actual con su shift_key único.
    Si el usuario cerró manualmente el turno antes de la hora programada,
    incorpora el sufijo de secuencia (#2, #3...) para iniciar uno nuevo limpio.
    """
    info = _resolver_turno_base(ahora)
    seq_key = f"turno_manual_seq_{info['base_key']}"
    seq = 1
    try:
        conn = get_connection()
        row = conn.execute("SELECT value FROM settings WHERE key=?", (seq_key,)).fetchone()
        conn.close()
        if row and row["value"]:
            seq = max(1, int(row["value"]))
    except Exception:
        seq = 1

    shift_key = info["base_key"] if seq == 1 else f"{info['base_key']}__S{seq}"
    info["shift_key"] = shift_key
    info["seq"] = seq
    return info


def obtener_proximo_numero_comanda(ahora: datetime = None) -> int:
    """Devuelve el próximo número de comanda para el turno actualmente en curso (reinicia en #0001 por turno)."""
    turno = obtener_turno_actual(ahora)
    conn = get_connection()
    try:
        r = conn.execute(
            "SELECT IFNULL(MAX(numero), 0) + 1 FROM orders WHERE shift_key = ?",
            (turno["shift_key"],),
        ).fetchone()
        return int(r[0]) if r else 1
    finally:
        conn.close()


def obtener_max_km_delivery(default: float = 10.0) -> float:
    """Devuelve el km máximo configurado en delivery_zones (dinámico al agregar más tramos)."""
    conn = get_connection()
    try:
        r = conn.execute("SELECT MAX(km_hasta) FROM delivery_zones").fetchone()
        if r and r[0] is not None and float(r[0]) > 0:
            return float(r[0])
        return float(default)
    finally:
        conn.close()


def _exportar_csv_turno(shift_key: str, turno_nombre: str, turno_horario: str, fecha_turno: str, ordenes) -> str:
    """Guarda un archivo CSV legible del turno cerrado dentro de SHIFTS_ARCHIVE_DIR."""
    os.makedirs(SHIFTS_ARCHIVE_DIR, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", turno_nombre or "turno").strip("_") or "turno"
    ts = datetime.now().strftime("%H%M%S")
    nombre_archivo = f"turno_{fecha_turno}_{slug}_{ts}.csv"
    ruta = os.path.join(SHIFTS_ARCHIVE_DIR, nombre_archivo)

    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Turno", turno_nombre, "Horario", turno_horario, "Fecha", fecha_turno])
        w.writerow([])
        w.writerow([
            "Comanda", "Fecha/Hora", "Llamador", "Cliente", "Medio de pago",
            "Monto Efectivo", "Monto Transferencia", "Delivery km",
            "Subtotal", "Delivery", "Total", "Observaciones",
        ])
        total_general = 0
        for o in ordenes:
            ef, tr = _desglose_pago_orden(o)
            w.writerow([
                f"#{int(o['numero']):04d}",
                o["creado_en"] or o["fecha"] or "",
                o["llamador"] or "",
                o["customer_name"] or "Consumidor final",
                o["medio_pago"] or "Efectivo",
                ef,
                tr,
                o["km_delivery"] or 0,
                o["subtotal"] or 0,
                o["costo_delivery"] or 0,
                o["total"] or 0,
                o["observaciones"] or "",
            ])
            total_general += int(o["total"] or 0)
        w.writerow([])
        w.writerow(["TOTAL TURNO", f"{len(ordenes)} ventas", "", "", "", "", "", "", "", "", total_general, ""])
    return ruta


def _desglose_pago_orden(orden) -> tuple:
    """Devuelve (monto_efectivo, monto_transferencia) considerando pagos simples y mixtos."""
    mp = (orden["medio_pago"] or "Efectivo").strip().lower()
    tot = int(orden["total"] or 0)
    ef = int(orden["monto_efectivo"] or 0) if "monto_efectivo" in orden.keys() else 0
    tr = int(orden["monto_transferencia"] or 0) if "monto_transferencia" in orden.keys() else 0
    if ef == 0 and tr == 0 and tot > 0:
        if mp == "efectivo":
            ef = tot
        elif mp == "transferencia":
            tr = tot
    return ef, tr


def obtener_datos_cierre_caja(shift_key: str, turno_nombre: str = "", turno_horario: str = "", fecha_turno: str = "") -> dict:
    """
    Reúne todos los datos de ventas, desglose Efectivo / Transferencia / Tarjeta
    y ranking de productos más vendidos para un turno específico (activo o guardado).
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        ordenes_rows = cur.execute(
            """
            SELECT o.id, o.numero, o.llamador, o.fecha, o.creado_en, o.customer_name,
                   o.medio_pago, o.monto_efectivo, o.monto_transferencia,
                   o.km_delivery, o.costo_delivery, o.subtotal, o.total,
                   o.observaciones, o.turno_nombre, o.turno_horario
            FROM orders o
            WHERE o.shift_key = ? AND o.estado = 'pagada'
            ORDER BY o.numero ASC, o.id ASC
            """,
            (shift_key,),
        ).fetchall()

        ordenes = []
        tot_ef = 0
        tot_tr = 0
        tot_tar = 0
        tot_del = 0
        tot_gen = 0
        cant_mixtas = 0
        cant_ef = 0
        cant_tr = 0
        cant_tar = 0

        for r in ordenes_rows:
            ef, tr = _desglose_pago_orden(r)
            mp = (r["medio_pago"] or "Efectivo").strip()
            tot = int(r["total"] or 0)
            tar = tot if mp.lower() == "tarjeta" else max(0, tot - ef - tr) if mp.lower() not in ("efectivo", "transferencia", "efectivo/transferencia") else 0

            tot_ef += ef
            tot_tr += tr
            tot_tar += tar
            tot_del += int(r["costo_delivery"] or 0)
            tot_gen += tot

            if mp.lower() == "efectivo/transferencia":
                cant_mixtas += 1
            elif mp.lower() == "efectivo":
                cant_ef += 1
            elif mp.lower() == "transferencia":
                cant_tr += 1
            elif mp.lower() == "tarjeta":
                cant_tar += 1

            d = dict(r)
            d["monto_efectivo_calc"] = ef
            d["monto_transferencia_calc"] = tr
            d["monto_tarjeta_calc"] = tar
            ordenes.append(d)

        prod_rows = cur.execute(
            """
            SELECT oi.nombre_snapshot AS nombre,
                   SUM(oi.qty) AS unidades,
                   SUM(oi.total_linea) AS total_monto
            FROM order_items oi
            INNER JOIN orders o ON o.id = oi.order_id
            WHERE o.shift_key = ? AND o.estado = 'pagada'
            GROUP BY oi.nombre_snapshot
            ORDER BY unidades DESC, total_monto DESC, nombre ASC
            """,
            (shift_key,),
        ).fetchall()
        productos = [dict(p) for p in prod_rows]

        unidades_totales = sum(int(p["unidades"] or 0) for p in productos)

        if not turno_nombre and ordenes:
            turno_nombre = ordenes[0].get("turno_nombre") or "Turno"
        if not turno_horario and ordenes:
            turno_horario = ordenes[0].get("turno_horario") or ""
        if not fecha_turno:
            fecha_turno = shift_key.split("__")[0] if "__" in shift_key else datetime.now().date().isoformat()

        return {
            "shift_key": shift_key,
            "turno_nombre": turno_nombre or "Turno actual",
            "turno_horario": turno_horario,
            "fecha_turno": fecha_turno,
            "cantidad_ordenes": len(ordenes),
            "unidades_totales": unidades_totales,
            "total_efectivo": tot_ef,
            "total_transferencia": tot_tr,
            "total_tarjeta": tot_tar,
            "total_delivery": tot_del,
            "total_general": tot_gen,
            "cant_efectivo": cant_ef,
            "cant_transferencia": cant_tr,
            "cant_mixtas": cant_mixtas,
            "cant_tarjeta": cant_tar,
            "ordenes": ordenes,
            "productos": productos,
        }
    finally:
        conn.close()


def _archivar_shift_key(conn, shift_key: str, turno_nombre: str, turno_horario: str, fecha_turno: str, ahora: datetime):
    cur = conn.cursor()
    existe = cur.execute("SELECT id FROM shift_closures WHERE shift_key=?", (shift_key,)).fetchone()
    if existe:
        return None

    ordenes = cur.execute(
        """
        SELECT id, numero, fecha, creado_en, llamador, customer_name,
               medio_pago, monto_efectivo, monto_transferencia,
               km_delivery, subtotal, costo_delivery, total, observaciones
        FROM orders
        WHERE shift_key = ? AND estado = 'pagada'
        ORDER BY numero ASC, id ASC
        """,
        (shift_key,),
    ).fetchall()

    cant = len(ordenes)
    if cant == 0:
        return None

    tot_ef = 0
    tot_tr = 0
    tot_tar = 0
    for o in ordenes:
        ef, tr = _desglose_pago_orden(o)
        tot_ef += ef
        tot_tr += tr
        if (o["medio_pago"] or "").strip().lower() == "tarjeta":
            tot_tar += int(o["total"] or 0)
    tot_del = sum(int(o["costo_delivery"] or 0) for o in ordenes)
    tot_gen = sum(int(o["total"] or 0) for o in ordenes)

    ruta_csv = ""
    try:
        ruta_csv = _exportar_csv_turno(shift_key, turno_nombre, turno_horario, fecha_turno, ordenes)
    except Exception:
        ruta_csv = ""

    cerrado_en = ahora.strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        INSERT INTO shift_closures (
            shift_key, turno_nombre, turno_horario, fecha_turno, cerrado_en,
            cantidad_ordenes, total_efectivo, total_tarjeta, total_transferencia,
            total_delivery, total_general, archivo_respaldo
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            shift_key, turno_nombre, turno_horario, fecha_turno, cerrado_en,
            cant, tot_ef, tot_tar, tot_tr, tot_del, tot_gen, ruta_csv,
        ),
    )
    return {
        "shift_key": shift_key,
        "turno_nombre": turno_nombre,
        "turno_horario": turno_horario,
        "fecha_turno": fecha_turno,
        "cantidad_ordenes": cant,
        "total_general": tot_gen,
        "archivo_respaldo": ruta_csv,
    }


def verificar_y_archivar_turnos_vencidos(ahora: datetime = None) -> list:
    """
    Detecta órdenes de turnos anteriores que aún no fueron archivadas,
    guarda automáticamente su cierre en shift_closures y un archivo CSV
    en turnos_guardados/, dejando el turno actual limpio.
    """
    dt = ahora or datetime.now()
    turno_actual = obtener_turno_actual(dt)
    actual_key = turno_actual["shift_key"]

    conn = get_connection()
    cur = conn.cursor()
    archivados = []
    try:
        # Normalizar órdenes históricas viejas sin shift_key
        sin_key = cur.execute(
            "SELECT DISTINCT fecha FROM orders WHERE (shift_key IS NULL OR shift_key = '') AND estado = 'pagada'"
        ).fetchall()
        for row in sin_key:
            f = row["fecha"] or dt.date().isoformat()
            legacy_key = f"{f}__HIST"
            cur.execute(
                """
                UPDATE orders
                SET shift_key = ?,
                    turno_nombre = CASE WHEN IFNULL(turno_nombre,'')='' THEN 'Turno anterior' ELSE turno_nombre END,
                    turno_horario = CASE WHEN IFNULL(turno_horario,'')='' THEN 'Histórico' ELSE turno_horario END
                WHERE fecha = ? AND (shift_key IS NULL OR shift_key = '')
                """,
                (legacy_key, f),
            )

        pendientes = cur.execute(
            """
            SELECT o.shift_key,
                   COALESCE(NULLIF(MAX(o.turno_nombre), ''), 'Turno anterior') AS turno_nombre,
                   COALESCE(NULLIF(MAX(o.turno_horario), ''), '') AS turno_horario,
                   MIN(o.fecha) AS fecha_turno
            FROM orders o
            LEFT JOIN shift_closures sc ON sc.shift_key = o.shift_key
            WHERE o.estado = 'pagada'
              AND o.shift_key != ?
              AND sc.id IS NULL
            GROUP BY o.shift_key
            ORDER BY MIN(o.id) ASC
            """,
            (actual_key,),
        ).fetchall()

        for p in pendientes:
            fecha_t = p["shift_key"].split("__")[0] if "__" in p["shift_key"] else (p["fecha_turno"] or dt.date().isoformat())
            res = _archivar_shift_key(
                conn,
                p["shift_key"],
                p["turno_nombre"],
                p["turno_horario"],
                fecha_t,
                dt,
            )
            if res:
                archivados.append(res)

        conn.commit()
        return archivados
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def cerrar_turno_actual_manual(ahora: datetime = None):
    """Archiva manualmente el turno actual y reinicia el contador para un nuevo turno limpio."""
    dt = ahora or datetime.now()
    turno = obtener_turno_actual(dt)
    conn = get_connection()
    try:
        res = _archivar_shift_key(
            conn,
            turno["shift_key"],
            turno["nombre"],
            turno["horario"],
            turno["fecha_turno"],
            dt,
        )
        seq_key = f"turno_manual_seq_{turno['base_key']}"
        nuevo_seq = str(turno["seq"] + 1)
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (seq_key, nuevo_seq),
        )
        conn.commit()
        return res
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def eliminar_ordenes_por_id(order_ids, descontar_puntos: bool = True) -> int:
    """
    Elimina una o más órdenes específicas del historial (con sus ítems y movimientos),
    descontando opcionalmente los puntos ganados por esas ventas al cliente asociado.
    Guarda un respaldo preventivo automático antes de eliminar.
    """
    ids = sorted({int(oid) for oid in (order_ids or []) if oid is not None})
    if not ids:
        return 0

    os.makedirs(BACKUPS_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if os.path.exists(DB_PATH):
        try:
            exportar_backup(os.path.join(BACKUPS_DIR, f"gulala_pre_borrado_{ts}.db"))
        except Exception:
            pass

    placeholders = ",".join("?" for _ in ids)
    conn = get_connection()
    cur = conn.cursor()
    try:
        if descontar_puntos:
            rows = cur.execute(
                f"""
                SELECT o.customer_id, IFNULL(SUM(oi.qty * 10), 0) AS pts
                FROM orders o
                INNER JOIN customers c ON c.id = o.customer_id
                LEFT JOIN order_items oi ON oi.order_id = o.id
                WHERE o.id IN ({placeholders})
                  AND o.customer_id IS NOT NULL
                  AND TRIM(COALESCE(c.dni, '')) != ''
                GROUP BY o.customer_id
                """,
                ids,
            ).fetchall()
            for r in rows:
                pts = int(r["pts"] or 0)
                if pts > 0:
                    cur.execute(
                        "UPDATE customers SET puntos_acumulados = MAX(0, puntos_acumulados - ?) WHERE id=?",
                        (pts, r["customer_id"]),
                    )

        cur.execute(f"DELETE FROM transactions WHERE order_id IN ({placeholders})", ids)
        cur.execute(
            f"DELETE FROM order_item_extras WHERE order_item_id IN "
            f"(SELECT id FROM order_items WHERE order_id IN ({placeholders}))",
            ids,
        )
        cur.execute(
            f"DELETE FROM order_item_exclusions WHERE order_item_id IN "
            f"(SELECT id FROM order_items WHERE order_id IN ({placeholders}))",
            ids,
        )
        cur.execute(
            f"DELETE FROM order_item_additions WHERE order_item_id IN "
            f"(SELECT id FROM order_items WHERE order_id IN ({placeholders}))",
            ids,
        )
        cur.execute(
            f"DELETE FROM order_item_side WHERE order_item_id IN "
            f"(SELECT id FROM order_items WHERE order_id IN ({placeholders}))",
            ids,
        )
        cur.execute(
            f"DELETE FROM order_item_drink WHERE order_item_id IN "
            f"(SELECT id FROM order_items WHERE order_id IN ({placeholders}))",
            ids,
        )
        cur.execute(f"DELETE FROM order_items WHERE order_id IN ({placeholders})", ids)
        cur.execute(f"DELETE FROM orders WHERE id IN ({placeholders})", ids)
        eliminadas = cur.rowcount

        # Si ya no quedan órdenes, reiniciar secuencia a #0001
        restantes = cur.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if restantes == 0:
            cur.execute(
                "DELETE FROM sqlite_sequence WHERE name IN ('orders', 'order_items', 'transactions')"
            )

        conn.commit()
        return eliminadas
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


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
            "orders", "delivery_zones", "shifts", "shift_closures",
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
