"""Autenticación con usuario y contraseña (hash PBKDF2) y emisión de JWT."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app import config as cfg
from app.db import ahora, iso, obtener_conexion
from app.schemas import LoginEntrada
from app.security import auditar, crear_token, ip_cliente, limite, usuario_actual, verificar_password

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


@router.post("/login", summary="Inicia sesión y devuelve un JWT", dependencies=[Depends(limite("login"))])
def login(entrada: LoginEntrada, request: Request, conn: sqlite3.Connection = Depends(obtener_conexion)):
    fila = conn.execute(
        "SELECT id, usuario, nombre, rol, password_hash, activo FROM usuarios WHERE usuario = ?", (entrada.usuario,)
    ).fetchone()
    ip = ip_cliente(request)
    if not fila or not fila["activo"] or not verificar_password(entrada.password, fila["password_hash"]):
        auditar(conn, "login_fallido", None, "usuario", entrada.usuario, None, ip, nombre_usuario=entrada.usuario)
        conn.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos.")
    usuario = dict(fila)
    conn.execute("UPDATE usuarios SET ultimo_acceso = ? WHERE id = ?", (iso(ahora()), usuario["id"]))
    auditar(conn, "login", usuario, "usuario", usuario["id"], None, ip)
    conn.commit()
    return {
        "access_token": crear_token(usuario),
        "token_type": "bearer",
        "expira_en_minutos": cfg.config.jwt_minutos,
        "usuario": {"id": usuario["id"], "usuario": usuario["usuario"], "nombre": usuario["nombre"], "rol": usuario["rol"]},
    }


@router.get("/yo", summary="Usuario de la sesión actual")
def yo(usuario: dict = Depends(usuario_actual)):
    return usuario
