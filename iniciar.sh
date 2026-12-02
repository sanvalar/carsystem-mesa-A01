#!/usr/bin/env bash
# Carsystem Conecta (Mesa B-05) · arranque con un solo comando (Linux / macOS)
#   ./iniciar.sh              instala, prepara .env, crea la base (si no existe), carga los CSV,
#                             hace un respaldo inicial y levanta la API
#   ./iniciar.sh --reiniciar  guarda la base actual en respaldos/ y la vuelve a crear desde los CSV
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "No se encontró Python 3 (se requiere 3.10 o superior)."; exit 1
fi
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "Se requiere Python 3.10 o superior."; exit 1; }

echo "[1/5] Entorno virtual e instalación de dependencias"
[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet

echo "[2/5] Variables de entorno (.env)"
python scripts/preparar_env.py

echo "[3/5] Base SQLite (carsystem.db) y carga de los 9 CSV de datos/"
if [ "${1:-}" = "--reiniciar" ]; then
  python scripts/cargar_csv.py --reiniciar
else
  python scripts/cargar_csv.py
fi

echo "[4/5] Respaldo de la base (control 7)"
python scripts/respaldo.py

echo "[5/5] API en marcha (Ctrl+C para detener)"
exec python scripts/servir.py
