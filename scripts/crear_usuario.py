"""Crea un usuario o restablece su contraseña (la contraseña se pide sin mostrarla).

    python scripts/crear_usuario.py --usuario asesor2 --nombre "Asesor 2" --rol asesor
    python scripts/crear_usuario.py --usuario gerencia --restablecer
"""
import argparse
import getpass
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config as cfg  # noqa: E402
from app.db import ahora, iso  # noqa: E402
from app.security import crear_hash  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--usuario", required=True)
    p.add_argument("--nombre", default=None)
    p.add_argument("--rol", choices=["asesor", "gerencia"], default="asesor")
    p.add_argument("--restablecer", action="store_true", help="Cambia la contraseña de un usuario existente")
    a = p.parse_args()

    clave = getpass.getpass("Contraseña (mín. 10, letras y números): ")
    if len(clave) < 10 or not re.search(r"[A-Za-z]", clave) or not re.search(r"\d", clave):
        sys.exit("La contraseña no cumple la política.")
    if clave != getpass.getpass("Repita la contraseña: "):
        sys.exit("Las contraseñas no coinciden.")

    conn = sqlite3.connect(cfg.config.database_path)
    momento = iso(ahora())
    if a.restablecer:
        n = conn.execute("UPDATE usuarios SET password_hash = ?, activo = 1 WHERE usuario = ?",
                         (crear_hash(clave), a.usuario)).rowcount
        if not n:
            sys.exit("El usuario no existe.")
        accion = "password_restablecida_consola"
    else:
        try:
            conn.execute("INSERT INTO usuarios (usuario, nombre, rol, password_hash, creado_en) VALUES (?,?,?,?,?)",
                         (a.usuario, a.nombre or a.usuario, a.rol, crear_hash(clave), momento))
        except sqlite3.IntegrityError:
            sys.exit("El usuario ya existe. Use --restablecer para cambiar la contraseña.")
        accion = "usuario_creado_consola"
    conn.execute("INSERT INTO auditoria (fecha, usuario, accion, entidad, entidad_id) VALUES (?,?,?,?,?)",
                 (momento, "consola", accion, "usuario", a.usuario))
    conn.commit()
    conn.close()
    print("Listo.")


if __name__ == "__main__":
    main()
