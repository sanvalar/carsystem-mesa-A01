"""Paso 6.2 / Control 7 · Crea un respaldo de la base en la carpeta respaldos/.

Usa el método backup de SQLite, seguro con la base en uso. La base es carsystem.db (la del MVP).
    python scripts/respaldo.py
"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent.parent   # carpeta kit-seguridad
sys.path.insert(0, str(BASE))

from app import config as cfg  # noqa: E402
from app.services.respaldo import crear_respaldo  # noqa: E402

if not cfg.config.database_path.exists():
    sys.exit(f"No existe {cfg.config.database_path.name}. Ejecute primero iniciar.bat / iniciar.sh.")
destino = crear_respaldo()
print("Respaldo creado:", destino.name)
