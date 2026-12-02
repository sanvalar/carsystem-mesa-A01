"""Relacionamiento: recordatorios de cotización y seguimiento posventa vía Make.

Reglas de gobierno de datos:
  - Solo con autorización de seguimiento comercial, separada de la Ley 1581 y vigente.
  - Máximo dos mensajes por cotización (recordatorio + posventa).
  - Cada mensaje lleva un enlace de baja; la baja revoca el consentimiento y cancela lo pendiente.
  - Variante A/B del recordatorio alterna por cotización para medir conversión.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import sqlite3
from datetime import datetime, timedelta

from app import config as cfg
from app.db import ahora, conexion, iso
from app.security import auditar
from app.services.notificaciones import enviar_make, formatear_cop

log = logging.getLogger("carsystem.seguimientos")

MAX_MENSAJES_POR_COTIZACION = 2

TEXTOS_RECORDATORIO = {
    "A": "Hola {nombre}, su cotización {codigo} de {producto} sigue disponible hasta {vigencia}. "
         "¿Le ayudamos a confirmar el pedido?",
    "B": "Hola {nombre}, apartamos la información de su cotización {codigo} ({producto}, total {total}). "
         "Si la confirma antes de {vigencia}, la despachamos en la siguiente ruta.",
}
TEXTO_POSVENTA = ("Hola {nombre}, ¿cómo le fue con {producto}? Si necesita otra referencia para su vehículo, "
                  "cotícela aquí: {enlace}")


def tiene_consentimiento_seguimiento(conn: sqlite3.Connection, cliente_id: str) -> bool:
    fila = conn.execute(
        "SELECT otorgado, revocado_en FROM consentimientos WHERE cliente_id = ? AND tipo = 'seguimiento_comercial' "
        "ORDER BY id DESC LIMIT 1",
        (cliente_id,),
    ).fetchone()
    return bool(fila and fila["otorgado"] and not fila["revocado_en"])


def _mensajes_usados(conn, cotizacion_id: int) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM seguimientos WHERE cotizacion_id = ? AND estado IN ('programado','enviado')",
        (cotizacion_id,),
    ).fetchone()[0]


def programar(conn: sqlite3.Connection, cotizacion_id: int, cliente_id: str, tipo: str,
              minutos: float | None = None) -> int | None:
    if not tiene_consentimiento_seguimiento(conn, cliente_id):
        return None
    if _mensajes_usados(conn, cotizacion_id) >= MAX_MENSAJES_POR_COTIZACION:
        return None
    if minutos is None:
        minutos = cfg.config.seguimiento_minutos if tipo == "recordatorio" else cfg.config.posventa_minutos
    variante = "A" if cotizacion_id % 2 == 0 else "B"
    momento = ahora()
    cur = conn.execute(
        "INSERT INTO seguimientos (cotizacion_id, cliente_id, tipo, variante, programado_para, estado, token_baja, creado_en) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (cotizacion_id, cliente_id, tipo, variante, iso(momento + timedelta(minutes=minutos)), "programado",
         secrets.token_urlsafe(24), iso(momento)),
    )
    return cur.lastrowid


def cancelar_pendientes(conn: sqlite3.Connection, cotizacion_id: int, tipo: str | None = None, nota: str = "") -> int:
    sql = "UPDATE seguimientos SET estado = 'cancelado', nota = ? WHERE cotizacion_id = ? AND estado = 'programado'"
    params: list = [nota, cotizacion_id]
    if tipo:
        sql += " AND tipo = ?"
        params.append(tipo)
    return conn.execute(sql, params).rowcount


def procesar_vencidos(conn: sqlite3.Connection, momento: datetime | None = None) -> dict:
    """Envía a Make los seguimientos cuya hora llegó. Devuelve un resumen."""
    momento = momento or ahora()
    pendientes = conn.execute(
        "SELECT s.*, c.codigo, c.estado AS estado_cot, c.total, c.vigencia_hasta, c.sku, "
        "       p.producto, cl.nombre, cl.email, cl.telefono "
        "FROM seguimientos s JOIN cotizaciones c ON c.id = s.cotizacion_id "
        "JOIN productos p ON p.sku = c.sku JOIN clientes cl ON cl.cliente_id = s.cliente_id "
        "WHERE s.estado = 'programado' AND s.programado_para <= ? ORDER BY s.programado_para",
        (iso(momento),),
    ).fetchall()
    resumen = {"enviados": 0, "cancelados": 0, "fallidos": 0}
    for s in pendientes:
        motivo_cancelar = None
        if not tiene_consentimiento_seguimiento(conn, s["cliente_id"]):
            motivo_cancelar = "Sin autorización de seguimiento vigente"
        elif s["tipo"] == "recordatorio" and s["estado_cot"] != "Enviada":
            motivo_cancelar = f"La cotización ya está {s['estado_cot']}"
        elif s["tipo"] == "posventa" and s["estado_cot"] != "Ganada":
            motivo_cancelar = "La cotización no fue ganada"
        elif conn.execute(
            "SELECT COUNT(*) FROM seguimientos WHERE cotizacion_id = ? AND estado = 'enviado'", (s["cotizacion_id"],)
        ).fetchone()[0] >= MAX_MENSAJES_POR_COTIZACION:
            motivo_cancelar = "Tope de dos mensajes alcanzado"
        if motivo_cancelar:
            conn.execute("UPDATE seguimientos SET estado = 'cancelado', nota = ? WHERE id = ?", (motivo_cancelar, s["id"]))
            conn.commit()
            resumen["cancelados"] += 1
            continue

        nombre = s["nombre"].split()[0]
        enlace_baja = f"{cfg.config.url_publica}/api/seguimiento/baja/{s['token_baja']}"
        if s["tipo"] == "recordatorio":
            texto = TEXTOS_RECORDATORIO[s["variante"]].format(
                nombre=nombre, codigo=s["codigo"], producto=s["producto"].lower(),
                vigencia=s["vigencia_hasta"], total=formatear_cop(s["total"]))
        else:
            texto = TEXTO_POSVENTA.format(nombre=nombre, producto=s["producto"].lower(),
                                          enlace=f"{cfg.config.url_publica}/?c=POSVENTA")
        texto += f"\nSi no desea recibir más mensajes: {enlace_baja}"
        ok = enviar_make(
            conn, s["tipo"],
            {"seguimiento_id": s["id"], "cotizacion": s["codigo"], "variante": s["variante"], "cliente": s["nombre"],
             "correo": s["email"], "telefono": s["telefono"], "mensaje": texto, "enlace_baja": enlace_baja},
            cotizacion_id=s["cotizacion_id"], cliente_id=s["cliente_id"],
        )
        if ok:
            conn.execute("UPDATE seguimientos SET estado = 'enviado', enviado_en = ? WHERE id = ?", (iso(ahora()), s["id"]))
            resumen["enviados"] += 1
        else:
            conn.execute("UPDATE seguimientos SET estado = 'fallido', nota = ? WHERE id = ?",
                         ("Make no disponible: contactar manualmente (contingencia)", s["id"]))
            resumen["fallidos"] += 1
        auditar(conn, f"seguimiento_{s['tipo']}", None, "seguimiento", s["id"],
                {"resultado": "enviado" if ok else "fallido", "variante": s["variante"]}, nombre_usuario="sistema")
        conn.commit()
    return resumen


def dar_de_baja(conn: sqlite3.Connection, token: str, ip: str | None) -> bool:
    s = conn.execute("SELECT * FROM seguimientos WHERE token_baja = ?", (token,)).fetchone()
    if not s:
        return False
    momento = iso(ahora())
    conn.execute(
        "UPDATE consentimientos SET revocado_en = ? WHERE cliente_id = ? AND tipo = 'seguimiento_comercial' "
        "AND revocado_en IS NULL", (momento, s["cliente_id"]))
    conn.execute(
        "UPDATE seguimientos SET estado = 'cancelado', nota = 'Baja solicitada por el cliente' "
        "WHERE cliente_id = ? AND estado = 'programado'", (s["cliente_id"],))
    auditar(conn, "baja_seguimiento", None, "cliente", s["cliente_id"], None, ip, nombre_usuario="publico")
    conn.commit()
    return True


async def bucle_seguimientos(parar: asyncio.Event) -> None:
    """Tarea de fondo que revisa los seguimientos pendientes cada SEGUIMIENTO_INTERVALO_SEG."""
    while not parar.is_set():
        try:
            def _tick():
                with conexion() as conn:
                    return procesar_vencidos(conn)
            r = await asyncio.to_thread(_tick)
            if any(r.values()):
                log.info("Seguimientos procesados: %s", r)
        except Exception:
            log.exception("Error procesando seguimientos")
        try:
            await asyncio.wait_for(parar.wait(), timeout=cfg.config.seguimiento_intervalo_seg)
        except asyncio.TimeoutError:
            pass
