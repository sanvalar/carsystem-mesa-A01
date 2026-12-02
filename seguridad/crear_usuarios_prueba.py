"""
Crea un usuario de prueba por rol, con contraseña hasheada.
Las contraseñas se leen del .env (CLAVE_CLIENTE, CLAVE_ASESOR, CLAVE_GERENCIA): nunca van en el repositorio.
Uso: python seguridad/crear_usuarios_prueba.py [ruta_base.db]
"""
import os, sqlite3, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from seguridad import crear_hash

BASE = Path(__file__).resolve().parent.parent
try:
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env")
except ImportError:
    pass

DB = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "carsystem.db"
USUARIOS = [
    ("cliente.prueba@carsystem.test", "cliente", "CLAVE_CLIENTE"),
    ("asesor.prueba@carsystem.test", "asesor", "CLAVE_ASESOR"),
    ("gerencia.prueba@carsystem.test", "gerencia", "CLAVE_GERENCIA"),
]
DEBILES = {"1234", "12345678", "admin", "password", "carsystem", "clave"}

con = sqlite3.connect(DB)
con.executescript((Path(__file__).parent / "esquema_seguridad.sql").read_text(encoding="utf-8"))
for correo, rol, variable in USUARIOS:
    clave = os.getenv(variable)
    if not clave or len(clave) < 10 or clave.lower() in DEBILES:
        sys.exit(f"Falta {variable} en .env o es débil (mínimo 10 caracteres, nada como 1234 o admin)")
    con.execute("INSERT OR REPLACE INTO usuarios (correo, password_hash, rol) VALUES (?, ?, ?)",
                (correo, crear_hash(clave), rol))
con.commit()
for correo, rol, h in con.execute("SELECT correo, rol, password_hash FROM usuarios"):
    print(f"{rol:9} {correo:32} {h[:40]}...")
con.close()
print("Usuarios de prueba creados con hash. Sus contraseñas van SOLO en el formulario docente.")
