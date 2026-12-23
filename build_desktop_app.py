"""
Script de empaquetado de GULALA como aplicación de escritorio independiente (.exe).
Incluye:
- Todos los íconos y logo oficial de GULALA
- Copia limpia (checkpointed) de la base de datos actual gulala/gulala.db como semilla inicial
- Ejecutable único sin ventana de consola (dist/GULALA.exe)
"""

import os
import shutil
import sqlite3
import subprocess
import sys


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(ROOT_DIR, "gulala")
MAIN_SCRIPT = os.path.join(APP_DIR, "main.py")
RESOURCES_DIR = os.path.join(APP_DIR, "resources")
LOGO_PNG = os.path.join(RESOURCES_DIR, "logo_gulala.png")
ICON_ICO = os.path.join(RESOURCES_DIR, "gulala.ico")
SOURCE_DB = os.path.join(APP_DIR, "gulala.db")

BUILD_DIR = os.path.join(ROOT_DIR, "build")
DIST_DIR = os.path.join(ROOT_DIR, "dist")
SNAPSHOT_DIR = os.path.join(BUILD_DIR, "seed_snapshot")
SNAPSHOT_DB = os.path.join(SNAPSHOT_DIR, "gulala.db")


def asegurar_icono():
    if os.path.exists(ICON_ICO):
        return
    if not os.path.exists(LOGO_PNG):
        raise FileNotFoundError(f"No se encontró el logo en {LOGO_PNG}")
    from PIL import Image

    img = Image.open(LOGO_PNG).convert("RGBA")
    w, h = img.size
    side = max(w, h)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - w) // 2, (side - h) // 2), img)
    canvas.save(
        ICON_ICO,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"[OK] Ícono generado: {ICON_ICO}")


def preparar_snapshot_db():
    """Crea una copia limpia y consistente de gulala.db usando SQLite backup API."""
    if not os.path.exists(SOURCE_DB):
        raise FileNotFoundError(f"No se encontró la base de datos en {SOURCE_DB}")
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
    if os.path.exists(SNAPSHOT_DB):
        os.remove(SNAPSHOT_DB)

    src = sqlite3.connect(SOURCE_DB)
    dst = sqlite3.connect(SNAPSHOT_DB)
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()

    # Verificar conteos en el snapshot
    conn = sqlite3.connect(SNAPSHOT_DB)
    cur = conn.cursor()
    orders = cur.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    customers = cur.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    products = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    conn.close()
    print(
        f"[OK] Snapshot inicial de BD listo ({os.path.getsize(SNAPSHOT_DB):,} bytes): "
        f"{orders} ventas, {customers} clientes, {products} productos"
    )


def compilar_exe():
    excludes = [
        "matplotlib", "numpy", "pandas", "scipy", "seaborn", "IPython", "jupyter",
        "notebook", "jupyterlab", "ipykernel", "fastapi", "uvicorn", "starlette",
        "sqlalchemy", "PIL", "tkinter", "pytest", "pydantic", "cryptography",
        "bs4", "jinja2", "requests", "httpx", "urllib3", "zmq", "tornado",
        "PyQt6.QtWebEngineCore", "PyQt6.QtWebEngineWidgets", "PyQt6.QtQml",
        "PyQt6.QtQuick", "PyQt6.QtMultimedia", "PyQt6.Qt3DCore", "PyQt6.QtBluetooth",
        "PyQt6.QtDesigner", "PyQt6.QtHelp", "PyQt6.QtNetwork", "PyQt6.QtNfc",
        "PyQt6.QtOpenGL", "PyQt6.QtPositioning", "PyQt6.QtRemoteObjects",
        "PyQt6.QtSensors", "PyQt6.QtSerialPort", "PyQt6.QtSql", "PyQt6.QtSvg",
        "PyQt6.QtTest", "PyQt6.QtWebChannel", "PyQt6.QtWebSockets", "PyQt6.QtXml",
    ]

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "GULALA",
        "--icon", ICON_ICO,
        "--paths", APP_DIR,
        "--distpath", DIST_DIR,
        "--workpath", os.path.join(BUILD_DIR, "pyinstaller_work"),
        "--specpath", BUILD_DIR,
        "--add-data", f"{RESOURCES_DIR}{os.pathsep}resources",
        "--add-data", f"{SNAPSHOT_DB}{os.pathsep}seed_data",
        "--hidden-import", "PyQt6.QtPrintSupport",
    ]

    for mod in excludes:
        cmd.extend(["--exclude-module", mod])

    cmd.append(MAIN_SCRIPT)

    print("[INFO] Ejecutando PyInstaller...")
    subprocess.run(cmd, check=True, cwd=ROOT_DIR)

    exe_path = os.path.join(DIST_DIR, "GULALA.exe")
    if not os.path.exists(exe_path):
        raise RuntimeError("PyInstaller terminó sin generar dist/GULALA.exe")
    mb = os.path.getsize(exe_path) / (1024 * 1024)
    print(f"[OK] Ejecutable generado exitosamente: {exe_path} ({mb:.1f} MB)")


def main():
    asegurar_icono()
    preparar_snapshot_db()
    compilar_exe()


if __name__ == "__main__":
    main()
