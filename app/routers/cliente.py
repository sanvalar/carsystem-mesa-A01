"""Rol cliente: consulta de sus cotizaciones y de sus datos (derechos de la Ley 1581).

El cliente inicia sesión con el mismo correo que usó al cotizar; solo ve lo que corresponde a ese correo.
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Request

from app.db import ahora, iso, obtener_conexion
from app.security import auditar, ip_cliente, solo_cliente

router = APIRouter(prefix="/api", tags=["Cliente"], dependencies=[Depends(solo_cliente)])


def _cliente_id(conn: sqlite3.Connection, usuario: dict) -> str | None:
    fila = conn.execute("SELECT cliente_id FROM clientes WHERE email = ?", (usuario["usuario"].lower(),)).fetchone()
    return fila["cliente_id"] if fila else None


@router.get("/mis-cotizaciones", summary="Cotizaciones del cliente que inició sesión")
def mis_cotizaciones(usuario: dict = Depends(solo_cliente), conn: sqlite3.Connection = Depends(obtener_conexion)):
    cid = _cliente_id(conn, usuario)
    if not cid:
        return {"cliente": None, "cotizaciones": []}
    filas = conn.execute(
        "SELECT c.codigo, c.hora_solicitud, c.sku, p.producto, c.cantidad, c.precio_unitario, c.total, "
        "c.vigencia_hasta, c.estado, c.tipo_respuesta, c.segundos_respuesta "
        "FROM cotizaciones c JOIN productos p ON p.sku = c.sku WHERE c.cliente_id = ? ORDER BY c.id DESC", (cid,))
    salida = []
    for f in filas:
        d = dict(f)
        if d["estado"] == "Pendiente asesor":  # aún sin precio confirmado
            d["precio_unitario"] = d["total"] = d["vigencia_hasta"] = None
        salida.append(d)
    nombre = conn.execute("SELECT nombre FROM clientes WHERE cliente_id = ?", (cid,)).fetchone()[0]
    return {"cliente": {"cliente_id": cid, "nombre": nombre}, "cotizaciones": salida}


@router.get("/mis-datos", summary="Datos personales y autorizaciones registradas (Ley 1581)")
def mis_datos(usuario: dict = Depends(solo_cliente), conn: sqlite3.Connection = Depends(obtener_conexion)):
    cid = _cliente_id(conn, usuario)
    if not cid:
        return {"cliente": None, "consentimientos": []}
    cliente = conn.execute(
        "SELECT cliente_id, nombre, segmento, email, telefono, vehiculo_o_especialidad, fecha_registro "
        "FROM clientes WHERE cliente_id = ?", (cid,)).fetchone()
    consent = conn.execute(
        "SELECT tipo, otorgado, texto_version, fecha, revocado_en FROM consentimientos WHERE cliente_id = ? ORDER BY id",
        (cid,)).fetchall()
    return {"cliente": dict(cliente), "consentimientos": [dict(c) for c in consent]}


@router.post("/mis-datos/revocar-seguimiento", summary="Revoca la autorización de mensajes de seguimiento")
def revocar(request: Request, usuario: dict = Depends(solo_cliente), conn: sqlite3.Connection = Depends(obtener_conexion)):
    cid = _cliente_id(conn, usuario)
    if not cid:
        return {"revocado": False}
    momento = iso(ahora())
    n = conn.execute(
        "UPDATE consentimientos SET revocado_en = ? WHERE cliente_id = ? AND tipo = 'seguimiento_comercial' "
        "AND revocado_en IS NULL", (momento, cid)).rowcount
    conn.execute("UPDATE seguimientos SET estado = 'cancelado', nota = 'Revocado por el cliente' "
                 "WHERE cliente_id = ? AND estado = 'programado'", (cid,))
    auditar(conn, "baja_seguimiento", usuario, "cliente", cid, None, ip_cliente(request),
            campo="seguimiento_comercial", valor_anterior="autorizado", valor_nuevo="revocado")
    conn.commit()
    return {"revocado": n > 0}
