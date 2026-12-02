"""Crea la base SQLite (db/schema.sql) y carga los 9 CSV de la carpeta data/.

    python scripts/cargar_csv.py            # crea la base solo si no existe
    python scripts/cargar_csv.py --reiniciar  # la borra y la vuelve a crear
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.carga import inicializar  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reiniciar", action="store_true", help="Borra y recrea la base")
    args = parser.parse_args()
    inicializar(reiniciar=args.reiniciar)
