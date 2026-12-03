"""Endpoints del asesor: bandeja, cotizaciones, cierre e historial de clientes."""
from __future__ import annotations

import json
import sqlite3

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status

from app.db import obtener_conexion
from app.schemas import BorradorEntrada, CierreEntrada
from app.security import auditar, ip_cliente, solo_asesor_o_admin
from app.services import flujo
from app.services.indicadores import SQL_PUNTO_REORDEN
from app.services.indicadores import reorden as indicadores_reorden

router = APIRouter(prefix="/api", tags=["Asesor"], dependencies=[Depends(solo_asesor_o_admin)])

ORDEN_URGENCIA = "CASE c.urgencia WHEN 'alta' THEN 0 WHEN 'media' THEN 1 WHEN 'baja' THEN 2 ELSE 3 END"


def _decodificar(c: dict) -> dict:
    for campo in ("reglas_aplicadas", "ia_alertas"):
        if c.get(campo):
            try:
                c[campo] = json.loads(c[campo])
            except ValueError:
                pass
    return c


@router.get("/bandeja", summary="Cotizaciones sin existencias pendientes de revisión, por urgencia")
def bandeja(conn: sqlite3.Connection = Depends(obtener_conexion)):
    filas = conn.execute(
        f"SELECT c.*, cl.nombre AS cliente, cl.segmento, cl.email, p.producto, e.stock_disponible, "
        f"e.tiempo_reposicion_dias, s.comentario, s.vehiculo FROM cotizaciones c "
        f"JOIN clientes cl ON cl.cliente_id = c.cliente_id JOIN productos p ON p.sku = c.sku "
        f"JOIN existencias e ON e.sku = c.sku LEFT JOIN solicitudes s ON s.id = c.solicitud_id "
        f"WHERE c.estado = 'Pendiente asesor' ORDER BY {ORDEN_URGENCIA}, c.hora_solicitud").fetchall()
    return [_decodificar(dict(f)) for f in filas]


@router.put("/bandeja/{cot_ref}", summary="Edita el borrador antes de confirmar")
def editar_borrador(cot_ref: str, entrada: BorradorEntrada, request: Request,
                    usuario: dict = Depends(solo_asesor_o_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    cot = flujo.obtener_cotizacion(conn, cot_ref)
    if cot["estado"] != "Pendiente asesor":
        raise HTTPException(status.HTTP_409_CONFLICT, "Solo se editan cotizaciones en bandeja.")
    conn.execute("UPDATE cotizaciones SET borrador = ? WHERE id = ?", (entrada.borrador, cot["id"]))
    auditar(conn, "borrador_editado", usuario, "cotizacion", cot["codigo"], None, ip_cliente(request))
    conn.commit()
    return {"cotizacion": cot["codigo"], "borrador": entrada.borrador}


@router.post("/bandeja/{cot_ref}/confirmar", summary="El asesor revisa y confirma: se envía al cliente")
def confirmar(cot_ref: str, entrada: BorradorEntrada, request: Request, tareas: BackgroundTasks,
              usuario: dict = Depends(solo_asesor_o_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    cot = flujo.obtener_cotizacion(conn, cot_ref)
    r = flujo.confirmar_bandeja(conn, cot, entrada.borrador, usuario, ip_cliente(request))
    tareas.add_task(flujo.tarea_enviar_cotizacion, cot["id"], r["borrador_enviado"])
    return r


@router.get("/cotizaciones", summary="Lista de cotizaciones con filtros")
def listar(
    estado: str | None = Query(default=None, max_length=20),
    origen: str | None = Query(default="mvp", pattern="^(csv|mvp|todas)$"),
    limite: int = Query(default=100, ge=1, le=500),
    conn: sqlite3.Connection = Depends(obtener_conexion),
):
    sql = ("SELECT c.id, c.codigo, c.cliente_id, cl.nombre AS cliente, cl.segmento, c.sku, p.producto, c.cantidad, "
           "c.canal, c.codigo_campana, c.precio_unitario, c.total, c.vigencia_hasta, c.estado, c.tipo_respuesta, "
           "c.hora_solicitud, c.hora_respuesta, c.segundos_respuesta, c.urgencia, c.origen, ci.motivo, ci.detalle "
           "FROM cotizaciones c JOIN clientes cl ON cl.cliente_id = c.cliente_id JOIN productos p ON p.sku = c.sku "
           "LEFT JOIN cierres ci ON ci.cotizacion_id = c.id WHERE 1 = 1")
    params: list = []
    if estado:
        sql += " AND c.estado = ?"
        params.append(estado)
    if origen and origen != "todas":
        sql += " AND c.origen = ?"
        params.append(origen)
    sql += " ORDER BY c.id DESC LIMIT ?"
    params.append(limite)
    return [dict(f) for f in conn.execute(sql, params)]


@router.get("/cotizaciones/motivos", summary="Motivos válidos de cierre")
def motivos():
    return {"Ganada": flujo.MOTIVOS_GANADA, "Perdida": flujo.MOTIVOS_PERDIDA}


@router.get("/cotizaciones/{cot_ref}", summary="Detalle de una cotización")
def detalle(cot_ref: str, conn: sqlite3.Connection = Depends(obtener_conexion)):
    cot = _decodificar(flujo.obtener_cotizacion(conn, cot_ref))
    cot["cierre"] = (dict(r) if (r := conn.execute("SELECT * FROM cierres WHERE cotizacion_id = ?", (cot["id"],)).fetchone()) else None)
    cot["notificaciones"] = [dict(n) for n in conn.execute(
        "SELECT canal, evento, estado, error, fecha FROM notificaciones WHERE cotizacion_id = ? ORDER BY id", (cot["id"],))]
    cot["seguimientos"] = [dict(s) for s in conn.execute(
        "SELECT id, tipo, variante, programado_para, estado, enviado_en, nota FROM seguimientos WHERE cotizacion_id = ?",
        (cot["id"],))]
    return cot


@router.post("/cotizaciones/{cot_ref}/cierre", summary="Cierre con motivo obligatorio; al ganar descuenta existencias")
def cerrar(cot_ref: str, entrada: CierreEntrada, request: Request,
           usuario: dict = Depends(solo_asesor_o_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    cot = flujo.obtener_cotizacion(conn, cot_ref)
    return flujo.cerrar_cotizacion(conn, cot, entrada.resultado, entrada.motivo, entrada.detalle, usuario,
                                   ip_cliente(request))


@router.get("/clientes", summary="Clientes con resumen comercial")
def clientes(q: str | None = Query(default=None, max_length=60), conn: sqlite3.Connection = Depends(obtener_conexion)):
    sql = ("SELECT cl.cliente_id, cl.nombre, cl.segmento, cl.canal_preferido, cl.ciudad, cl.condicion_pago, cl.origen, "
           "(SELECT COUNT(*) FROM cotizaciones c WHERE c.cliente_id = cl.cliente_id) AS cotizaciones, "
           "(SELECT COUNT(*) FROM ventas v WHERE v.cliente_id = cl.cliente_id) AS compras, "
           "(SELECT COALESCE(SUM(valor_cop), 0) FROM ventas v WHERE v.cliente_id = cl.cliente_id) AS valor_cop "
           "FROM clientes cl")
    params: list = []
    if q:
        sql += " WHERE LOWER(cl.nombre) LIKE LOWER(?) OR cl.cliente_id = UPPER(?)"
        params = [f"%{q}%", q]
    sql += " ORDER BY cl.cliente_id"
    return [dict(f) for f in conn.execute(sql, params)]


@router.get("/clientes/{cliente_id}/historial", summary="Historial del cliente: cotizaciones, ventas, PQR, seguimiento")
def historial(cliente_id: str, conn: sqlite3.Connection = Depends(obtener_conexion)):
    cliente = conn.execute("SELECT * FROM clientes WHERE cliente_id = ?", (cliente_id.upper(),)).fetchone()
    if not cliente:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado.")
    cid = cliente["cliente_id"]
    return {
        "cliente": dict(cliente),
        "consentimientos": [dict(r) for r in conn.execute(
            "SELECT tipo, otorgado, texto_version, origen, fecha, revocado_en FROM consentimientos WHERE cliente_id = ? "
            "ORDER BY id", (cid,))],
        "cotizaciones": [dict(r) for r in conn.execute(
            "SELECT c.codigo, c.hora_solicitud, c.sku, p.producto, c.cantidad, c.canal, c.total, c.estado, "
            "c.tipo_respuesta, c.segundos_respuesta, ci.motivo FROM cotizaciones c JOIN productos p ON p.sku = c.sku "
            "LEFT JOIN cierres ci ON ci.cotizacion_id = c.id WHERE c.cliente_id = ? ORDER BY c.hora_solicitud DESC",
            (cid,))],
        "ventas": [dict(r) for r in conn.execute(
            "SELECT v.codigo, v.fecha, v.sku, p.producto, v.cantidad, v.valor_cop FROM ventas v "
            "JOIN productos p ON p.sku = v.sku WHERE v.cliente_id = ? ORDER BY v.fecha DESC", (cid,))],
        "pqr": [dict(r) for r in conn.execute(
            "SELECT pqr_id, fecha, tipo, canal, descripcion, estado, dias_resolucion FROM pqr WHERE cliente_id = ? "
            "ORDER BY fecha DESC", (cid,))],
        "interacciones": [dict(r) for r in conn.execute(
            "SELECT fecha, hora_entrada, canal, origen_contacto, motivo, resultado FROM interacciones "
            "WHERE cliente_id = ? ORDER BY fecha DESC, hora_entrada DESC LIMIT 50", (cid,))],
        "seguimientos": [dict(r) for r in conn.execute(
            "SELECT s.id, c.codigo, s.tipo, s.variante, s.programado_para, s.estado, s.enviado_en, s.nota "
            "FROM seguimientos s JOIN cotizaciones c ON c.id = s.cotizacion_id WHERE s.cliente_id = ? ORDER BY s.id DESC",
            (cid,))],
    }


@router.get("/inventario", summary="Existencias con contraste hoja vs. conteo físico (INV-01)")
def inventario(conn: sqlite3.Connection = Depends(obtener_conexion)):
    filas = [dict(r) for r in conn.execute(
        "SELECT e.sku, p.producto, e.ubicacion, e.stock_registrado_hoja, e.stock_fisico_conteo, "
        "e.stock_fisico_conteo - e.stock_registrado_hoja AS diferencia_inv01, e.stock_disponible, e.stock_minimo, "
        "e.tiempo_reposicion_dias, e.unidades_vendidas_jul_sep, "
        "ROUND(COALESCE(e.unidades_vendidas_jul_sep, 0) / 92.0, 3) AS demanda_diaria, "
        f"{SQL_PUNTO_REORDEN} AS punto_reorden, e.stock_disponible <= {SQL_PUNTO_REORDEN} AS reordenar "
        "FROM existencias e JOIN productos p ON p.sku = e.sku ORDER BY e.sku")]
    extra = {r["sku"]: r for r in indicadores_reorden(conn)}
    for f in filas:
        x = extra[f["sku"]]
        f.update(stock_seguridad=x["stock_seguridad"], cobertura_dias=x["cobertura_dias"], estado=x["estado"],
                 apto_promocion=x["apto_promocion"], pedido_sugerido=x["pedido_sugerido"])
    return {
        "totales": {"registrado_hoja": sum(f["stock_registrado_hoja"] for f in filas),
                    "fisico_conteo": sum(f["stock_fisico_conteo"] for f in filas),
                    "disponible": sum(f["stock_disponible"] for f in filas)},
        "referencias": filas,
    }
