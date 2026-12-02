"""Acceso a SQLite. Solo la API usa este módulo: ninguna pantalla toca la base.

Todas las consultas del proyecto usan parámetros (?) — nunca concatenación de texto.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator

from app import config as cfg


def conectar() -> sqlite3.Connection:
    ruta = cfg.config.database_path
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def obtener_conexion() -> Iterator[sqlite3.Connection]:
    """Dependencia de FastAPI: una conexión por petición."""
    conn = conectar()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def conexion() -> Iterator[sqlite3.Connection]:
    conn = conectar()
    try:
        yield conn
    finally:
        conn.close()


def ahora() -> datetime:
    """Hora local de Colombia sin tzinfo (formato de almacenamiento)."""
    return datetime.now(cfg.config.zona_horaria).replace(tzinfo=None, microsecond=0)


def iso(dt: datetime | None) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def parse(texto: str | None) -> datetime | None:
    if not texto:
        return None
    return datetime.fromisoformat(texto)


def filas(cursor_o_lista) -> list[dict]:
    return [dict(f) for f in cursor_o_lista]


def fila(f) -> dict | None:
    return dict(f) if f else None


def obtener_parametros(conn: sqlite3.Connection) -> dict:
    """Parámetros de negocio tipados (margen, vigencia, metas…)."""
    salida: dict = {}
    for r in conn.execute("SELECT clave, valor, tipo FROM parametros"):
        if r["tipo"] == "numero":
            salida[r["clave"]] = float(r["valor"])
        else:
            salida[r["clave"]] = r["valor"]
    return salida
