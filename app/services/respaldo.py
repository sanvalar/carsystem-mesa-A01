"""Control 7 · Respaldo y restauración de SQLite (API de backup en caliente)."""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from app import config as cfg


def crear_respaldo(destino_dir: Path | None = None) -> Path:
    destino_dir = destino_dir or cfg.config.respaldos_dir
    destino_dir.mkdir(parents=True, exist_ok=True)
    base = f"carsystem_{datetime.now():%Y%m%d_%H%M%S}"
    destino = destino_dir / f"{base}.db"
    n = 2
    while destino.exists():  # dos respaldos en el mismo segundo
        destino = destino_dir / f"{base}_{n}.db"
        n += 1
    origen = sqlite3.connect(cfg.config.database_path)
    copia = sqlite3.connect(destino)
    try:
        origen.backup(copia)
    finally:
        copia.close()
        origen.close()
    return destino


def listar_respaldos() -> list[dict]:
    d = cfg.config.respaldos_dir
    if not d.exists():
        return []
    return [{"archivo": p.name, "bytes": p.stat().st_size,
             "fecha": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")}
            for p in sorted(d.glob("carsystem_*.db"), reverse=True)]


def restaurar(archivo: Path) -> None:
    """Restaura con la API detenida. Verifica integridad antes de reemplazar."""
    if not archivo.exists():
        raise FileNotFoundError(archivo)
    prueba = sqlite3.connect(archivo)
    try:
        estado = prueba.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        prueba.close()
    if estado != "ok":
        raise RuntimeError(f"El respaldo no pasó la verificación de integridad: {estado}")
    destino = cfg.config.database_path
    if destino.exists():
        crear_respaldo(cfg.config.respaldos_dir / "antes_de_restaurar")
    for sufijo in ("-wal", "-shm"):
        try:
            Path(str(destino) + sufijo).unlink(missing_ok=True)
        except OSError:
            pass
    shutil.copy(archivo, destino)
