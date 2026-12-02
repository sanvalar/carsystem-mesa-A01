"""Paso 6.3 - Simula que alguien borra datos (borra la referencia FR-101)."""
import sqlite3
import sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent.parent   # carpeta kit-seguridad
DB = BASE / "carsystem.db"

con = sqlite3.connect(DB)
con.execute("DELETE FROM inventario WHERE sku = ?", ("FR-101",))
con.commit()
print("Se borró FR-101. Referencias que quedan:", con.execute("SELECT COUNT(*) FROM inventario").fetchone()[0])
con.close()
