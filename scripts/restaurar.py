"""Paso 6.4 / Control 7 · Restaura el respaldo más reciente (o el que se indique).

Detenga la API antes de restaurar.
    python scripts/restaurar.py
    python scripts/restaurar.py respaldos/carsystem_20261201_161923.db
Verifica la integridad del respaldo y guarda la base actual en respaldos/antes_de_restaurar/.
"""
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent.parent   # carpeta kit-seguridad
sys.path.insert(0, str(BASE))

from app import config as cfg  # noqa: E402
from app.services.respaldo import restaurar  # noqa: E402

respaldos = sorted(cfg.config.respaldos_dir.glob("carsystem_*.db"))
if len(sys.argv) < 2 and not respaldos:
    sys.exit("No hay respaldos. Ejecuta primero respaldo.py")
archivo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else respaldos[-1]
restaurar(archivo)
con = sqlite3.connect(cfg.config.database_path)
tablas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
print("Restaurado desde:", archivo.name)
if "inventario" in tablas:   # tabla del ejercicio crear_practica.py / borrar_prueba.py
    print("Referencias:", con.execute("SELECT COUNT(*) FROM inventario").fetchone()[0])
if "productos" in tablas:
    print("Referencias del catálogo MVP:", con.execute("SELECT COUNT(*) FROM productos").fetchone()[0],
          "| Cotizaciones:", con.execute("SELECT COUNT(*) FROM cotizaciones").fetchone()[0])
con.close()
