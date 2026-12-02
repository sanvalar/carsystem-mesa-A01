"""
Módulo de seguridad de Carsystem (controles 1, 2, 4 y 6).
Solo usa la biblioteca estándar de Python + FastAPI.

Cómo lo usa el equipo de la API:
    from seguridad import crear_hash, verificar_clave, crear_token, usuario_actual, requiere_rol, registrar_auditoria, requiere_token_powerbi
"""
import base64, hashlib, hmac, json, os, secrets, sqlite3, time

from fastapi import Depends, Header, HTTPException

# ---------- Control 4: claves en variables de entorno ----------
SECRET_KEY = os.getenv("SECRET_KEY")
POWERBI_TOKEN = os.getenv("POWERBI_TOKEN")
DURACION_TOKEN_SEG = 8 * 60 * 60   # la sesión dura 8 horas


def _clave_secreta() -> bytes:
    clave = SECRET_KEY or os.getenv("SECRET_KEY")
    if not clave:
        raise RuntimeError("Falta SECRET_KEY en el archivo .env")
    return clave.encode()


# ---------- Control 1: contraseñas con hash ----------
ITERACIONES = 600_000


def crear_hash(clave: str) -> str:
    sal = secrets.token_bytes(16)
    derivada = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES)
    return f"{sal.hex()}:{derivada.hex()}"


def verificar_clave(clave: str, hash_guardado: str) -> bool:
    try:
        sal_hex, derivada_hex = hash_guardado.split(":", 1)
        sal, esperada = bytes.fromhex(sal_hex), bytes.fromhex(derivada_hex)
    except ValueError:
        return False
    derivada = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES)
    return hmac.compare_digest(derivada, esperada)


# ---------- Sesión: token firmado ----------
def crear_token(correo: str, rol: str) -> str:
    datos = json.dumps({"correo": correo, "rol": rol, "exp": int(time.time()) + DURACION_TOKEN_SEG}).encode()
    cuerpo = base64.urlsafe_b64encode(datos).decode()
    firma = hmac.new(_clave_secreta(), cuerpo.encode(), hashlib.sha256).hexdigest()
    return f"{cuerpo}.{firma}"


def leer_token(token: str) -> dict:
    try:
        cuerpo, firma = token.split(".", 1)
    except ValueError:
        raise HTTPException(401, "Token inválido")
    esperada = hmac.new(_clave_secreta(), cuerpo.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(firma, esperada):
        raise HTTPException(401, "Token inválido")
    datos = json.loads(base64.urlsafe_b64decode(cuerpo))
    if datos["exp"] < time.time():
        raise HTTPException(401, "La sesión expiró, vuelva a iniciar sesión")
    return datos


def usuario_actual(authorization: str = Header(default="")) -> dict:
    """Lee el encabezado 'Authorization: Bearer <token>'."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Debe iniciar sesión")
    return leer_token(authorization.removeprefix("Bearer "))


# ---------- Control 2: rol verificado en la API ----------
def requiere_rol(*roles):
    def verificar(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario["rol"] not in roles:
            raise HTTPException(403, "No autorizado para su rol")
        return usuario
    return verificar


# ---------- Control 6: usuario y hora de cada cambio ----------
def registrar_auditoria(con: sqlite3.Connection, tabla: str, registro_id, campo: str,
                        anterior, nuevo, usuario: str) -> None:
    con.execute(
        "INSERT INTO auditoria (tabla, registro_id, campo, valor_anterior, valor_nuevo, usuario) VALUES (?, ?, ?, ?, ?, ?)",
        (tabla, str(registro_id), campo, None if anterior is None else str(anterior), str(nuevo), usuario))


# ---------- Power BI: endpoint de solo lectura con token ----------
def requiere_token_powerbi(x_powerbi_token: str = Header(default="")) -> None:
    esperado = POWERBI_TOKEN or os.getenv("POWERBI_TOKEN")
    if not esperado or not hmac.compare_digest(x_powerbi_token, esperado):
        raise HTTPException(401, "Token de Power BI inválido")
