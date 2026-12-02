"""Controles de seguridad: hash de contraseñas, JWT, roles verificados en la API,
límite de peticiones y registro de auditoría."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from datetime import timedelta

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config as cfg
from app.db import ahora, iso, obtener_conexion

# ---------------------------------------------------------------------
# Control 1 · Contraseñas con hash PBKDF2-SHA256 + sal aleatoria
# ---------------------------------------------------------------------
ALGORITMO = "pbkdf2_sha256"


def crear_hash(password: str, iteraciones: int | None = None) -> str:
    iteraciones = iteraciones or cfg.config.password_iteraciones
    sal = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), sal, iteraciones)
    return f"{ALGORITMO}${iteraciones}${base64.b64encode(sal).decode()}${base64.b64encode(digest).decode()}"


def verificar_password(password: str, almacenado: str) -> bool:
    if "$" not in almacenado and ":" in almacenado:
        # Formato del kit de seguridad del equipo: "sal_hex:derivada_hex" con 600 000 iteraciones.
        try:
            sal_hex, derivada_hex = almacenado.split(":", 1)
            digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(sal_hex), 600_000)
            return hmac.compare_digest(digest, bytes.fromhex(derivada_hex))
        except ValueError:
            return False
    try:
        algoritmo, iteraciones, sal_b64, hash_b64 = almacenado.split("$")
        if algoritmo != ALGORITMO:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.b64decode(sal_b64), int(iteraciones)
        )
        return hmac.compare_digest(digest, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


def validar_politica_password(password: str) -> None:
    if len(password) < 10 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise HTTPException(
            422,
            "La contraseña debe tener al menos 10 caracteres, con letras y números.",
        )


# ---------------------------------------------------------------------
# Control 2 · JWT + rol verificado contra la base en cada petición
# ---------------------------------------------------------------------
_bearer = HTTPBearer(auto_error=False)


def crear_token(usuario: dict) -> str:
    if not cfg.config.jwt_secret:
        raise RuntimeError("JWT_SECRET no está configurado en el entorno.")
    ahora_utc = int(time.time())
    carga = {
        "sub": str(usuario["id"]),
        "usuario": usuario["usuario"],
        "rol": usuario["rol"],
        "iat": ahora_utc,
        "exp": ahora_utc + int(timedelta(minutes=cfg.config.jwt_minutos).total_seconds()),
    }
    return jwt.encode(carga, cfg.config.jwt_secret, algorithm="HS256")


def usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    conn: sqlite3.Connection = Depends(obtener_conexion),
) -> dict:
    if credenciales is None or credenciales.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Debe iniciar sesión.",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        carga = jwt.decode(credenciales.credentials, cfg.config.jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "La sesión expiró.")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido.")
    fila = conn.execute(
        "SELECT id, usuario, nombre, rol, activo FROM usuarios WHERE id = ?", (int(carga["sub"]),)
    ).fetchone()
    if not fila or not fila["activo"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario inactivo o inexistente.")
    # El rol se toma de la base, no del token: si gerencia cambia el rol, aplica de inmediato.
    return dict(fila)


def requiere_rol(*roles: str):
    def _verificar(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario["rol"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No autorizado para su rol.")
        return usuario
    return _verificar


solo_asesor_o_admin = requiere_rol("asesor", "gerencia")
solo_cliente = requiere_rol("cliente")
solo_admin = requiere_rol("gerencia")


# ---------------------------------------------------------------------
# Control extra · Límite de peticiones (ventana deslizante en memoria)
# ---------------------------------------------------------------------
class LimitadorPeticiones:
    def __init__(self) -> None:
        self._eventos: dict[tuple[str, str], deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def permitir(self, clave: str, cubeta: str, limite: int, ventana_seg: int = 60) -> bool:
        ahora_s = time.monotonic()
        with self._lock:
            cola = self._eventos[(clave, cubeta)]
            while cola and ahora_s - cola[0] > ventana_seg:
                cola.popleft()
            if len(cola) >= limite:
                return False
            cola.append(ahora_s)
            return True

    def reiniciar(self) -> None:
        with self._lock:
            self._eventos.clear()


limitador = LimitadorPeticiones()


def ip_cliente(request: Request) -> str:
    return request.client.host if request.client else "desconocida"


def limite(cubeta: str):
    def _dep(request: Request) -> None:
        tope = {
            "login": cfg.config.limite_login_min,
            "publico": cfg.config.limite_publico_min,
        }.get(cubeta, cfg.config.limite_general_min)
        if not limitador.permitir(ip_cliente(request), cubeta, tope):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Demasiadas peticiones. Intente de nuevo en un minuto.",
                headers={"Retry-After": "60"},
            )
    return _dep


# ---------------------------------------------------------------------
# Control 6 · Auditoría: usuario y hora de cada cambio
# ---------------------------------------------------------------------
def auditar(
    conn: sqlite3.Connection,
    accion: str,
    usuario: dict | None = None,
    entidad: str | None = None,
    entidad_id: str | int | None = None,
    detalle: dict | None = None,
    ip: str | None = None,
    nombre_usuario: str | None = None,
    campo: str | None = None,
    valor_anterior=None,
    valor_nuevo=None,
) -> None:
    conn.execute(
        "INSERT INTO auditoria (fecha, usuario_id, usuario, accion, entidad, entidad_id, campo, valor_anterior, "
        "valor_nuevo, detalle, ip) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            iso(ahora()),
            usuario["id"] if usuario else None,
            usuario["usuario"] if usuario else (nombre_usuario or "publico"),
            accion,
            entidad,
            str(entidad_id) if entidad_id is not None else None,
            campo,
            None if valor_anterior is None else str(valor_anterior),
            None if valor_nuevo is None else str(valor_nuevo),
            json.dumps(detalle, ensure_ascii=False, default=str) if detalle else None,
            ip,
        ),
    )


# ---------------------------------------------------------------------
# Lectura para Power BI: clave de solo lectura por encabezado
# ---------------------------------------------------------------------
def verificar_clave_powerbi(request: Request) -> None:
    esperada = cfg.config.powerbi_api_key
    recibida = request.headers.get("X-PowerBI-Token") or request.headers.get("X-API-Key", "")
    if not esperada or not hmac.compare_digest(recibida.encode(), esperada.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token de Power BI inválido (encabezado X-PowerBI-Token).")
