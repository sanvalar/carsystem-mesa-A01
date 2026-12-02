"""Paso 6.1 - Crea una base SQLite de practica con el inventario del caso."""
import sqlite3, csv
import sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent.parent   # carpeta kit-seguridad
DB = BASE / "carsystem.db"

con = sqlite3.connect(DB)
con.execute("DROP TABLE IF EXISTS inventario")
con.execute("""CREATE TABLE inventario (
    sku TEXT PRIMARY KEY,
    producto TEXT NOT NULL,
    stock_registrado INTEGER NOT NULL CHECK (stock_registrado >= 0),
    stock_fisico INTEGER NOT NULL CHECK (stock_fisico >= 0))""")
with open(BASE / "datos" / "inventario.csv", encoding="utf-8-sig") as f:
    for fila in csv.DictReader(f):
        con.execute("INSERT INTO inventario VALUES (?, ?, ?, ?)",
                    (fila["sku"], fila["producto"], int(fila["stock_registrado"]), int(fila["stock_fisico"])))
con.commit()
n, reg, fis = con.execute("SELECT COUNT(*), SUM(stock_registrado), SUM(stock_fisico) FROM inventario").fetchone()
print(f"Referencias: {n} | Registradas: {reg} | Físicas: {fis}")
print("Cuadra con el caso (12, 284, 127):", (n, reg, fis) == (12, 284, 127))
con.close()
