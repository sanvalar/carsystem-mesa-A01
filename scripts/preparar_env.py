"""Crea .env a partir de .env.example y genera secretos aleatorios si faltan.
Nunca sobrescribe valores que el equipo ya configuró."""
import re
import secrets
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENV = RAIZ / ".env"
EJEMPLO = RAIZ / ".env.example"

def _clave_prueba() -> str:
    return secrets.token_urlsafe(10) + "7a"   # ≥ 10 caracteres, letras y números


GENERAR = {
    "SECRET_KEY": lambda: secrets.token_hex(32),
    "POWERBI_TOKEN": lambda: secrets.token_hex(16),
    "CLAVE_CLIENTE": _clave_prueba,
    "CLAVE_ASESOR": _clave_prueba,
    "CLAVE_GERENCIA": _clave_prueba,
}


def main() -> None:
    if not ENV.exists():
        shutil.copy(EJEMPLO, ENV)
        print("[env] Se creó .env a partir de .env.example")
    texto = ENV.read_text(encoding="utf-8")
    cambios = []
    for clave, generador in GENERAR.items():
        patron = re.compile(rf"^{clave}=[ \t]*$", re.MULTILINE)
        if patron.search(texto):
            texto = patron.sub(f"{clave}={generador()}", texto)
            cambios.append(clave)
        elif not re.search(rf"^{clave}=", texto, re.MULTILINE):
            texto += f"\n{clave}={generador()}\n"
            cambios.append(clave)
    if cambios:
        ENV.write_text(texto, encoding="utf-8")
        print(f"[env] Valores generados al azar en .env: {', '.join(cambios)}")
        if any(c.startswith("CLAVE_") for c in cambios):
            print("[env] Las contraseñas de los usuarios de prueba quedaron en .env (CLAVE_*).")
            print("[env] Entréguelas SOLO en el formulario docente; nunca en el repositorio.")
    else:
        print("[env] .env listo (se conservan los valores existentes)")


if __name__ == "__main__":
    main()
