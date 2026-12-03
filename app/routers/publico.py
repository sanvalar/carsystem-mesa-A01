"""Endpoints públicos: catálogo, solicitud de cotización y baja de seguimiento."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse

from app.db import obtener_conexion
from app.schemas import SolicitudEntrada
from app.security import ip_cliente, limite
from app.services import flujo, seguimientos

router = APIRouter(prefix="/api", tags=["Público"])


def _estado_stock(disponible: int, minimo: int) -> str:
    if disponible <= 0:
        return "Sin existencias"
    if disponible <= minimo:
        return "Pocas unidades"
    return "Disponible"


@router.get("/catalogo/vehiculos", summary="Marcas, líneas y años disponibles para filtrar")
def vehiculos(conn: sqlite3.Connection = Depends(obtener_conexion)):
    salida: dict[str, dict] = {}
    for r in conn.execute(
        "SELECT marca_vehiculo, linea, MIN(anio_desde) AS desde, MAX(anio_hasta) AS hasta FROM compatibilidades "
        "WHERE marca_vehiculo IS NOT NULL GROUP BY marca_vehiculo, linea ORDER BY marca_vehiculo, linea"):
        marca = salida.setdefault(r["marca_vehiculo"], {"marca": r["marca_vehiculo"], "lineas": []})
        if r["linea"]:
            marca["lineas"].append({"linea": r["linea"], "anio_desde": r["desde"], "anio_hasta": r["hasta"]})
    return list(salida.values())


@router.get("/catalogo", summary="Catálogo por marca, línea y año, con precio y existencias")
def catalogo(
    marca: str | None = Query(default=None, max_length=40),
    linea: str | None = Query(default=None, max_length=40),
    anio: int | None = Query(default=None, ge=1980, le=2030),
    categoria: str | None = Query(default=None, max_length=40),
    conn: sqlite3.Connection = Depends(obtener_conexion),
):
    sql = (
        "SELECT DISTINCT p.sku FROM productos p JOIN compatibilidades c ON c.sku = p.sku WHERE 1 = 1"
    )
    params: list = []
    if marca:
        sql += " AND (c.marca_vehiculo IS NULL OR LOWER(c.marca_vehiculo) = LOWER(?))"
        params.append(marca)
    if linea:
        sql += " AND (c.linea IS NULL OR LOWER(c.linea) = LOWER(?))"
        params.append(linea)
    if anio:
        sql += " AND (c.anio_desde IS NULL OR c.anio_desde <= ?) AND (c.anio_hasta IS NULL OR c.anio_hasta >= ?)"
        params += [anio, anio]
    if categoria:
        sql += " AND LOWER(p.categoria) = LOWER(?)"
        params.append(categoria)
    skus = [r[0] for r in conn.execute(sql, params)]
    if not skus:
        return []
    marcadores = ",".join("?" for _ in skus)
    productos = conn.execute(
        f"SELECT p.sku, p.producto, p.categoria, p.marca, p.referencia_fabricante, p.precio_cop, p.especificacion, "
        f"p.garantia_meses, p.compatibilidad_texto, e.stock_disponible, e.stock_minimo, e.tiempo_reposicion_dias "
        f"FROM productos p JOIN existencias e ON e.sku = p.sku WHERE p.sku IN ({marcadores}) ORDER BY p.sku",
        skus).fetchall()
    salida = []
    for p in productos:
        compat = [dict(c) for c in conn.execute(
            "SELECT marca_vehiculo, linea, anio_desde, anio_hasta, nota, requiere_confirmacion FROM compatibilidades "
            "WHERE sku = ? ORDER BY id", (p["sku"],))]
        salida.append({
            "sku": p["sku"], "producto": p["producto"], "categoria": p["categoria"], "marca_repuesto": p["marca"],
            "referencia_fabricante": p["referencia_fabricante"], "precio_cop": p["precio_cop"],
            "especificacion": p["especificacion"], "garantia_meses": p["garantia_meses"],
            "compatibilidad": p["compatibilidad_texto"], "compatibilidades": compat,
            "existencias": p["stock_disponible"], "estado_existencias": _estado_stock(p["stock_disponible"], p["stock_minimo"]),
            "tiempo_reposicion_dias": p["tiempo_reposicion_dias"],
            "requiere_confirmacion": any(c["requiere_confirmacion"] for c in compat),
        })
    return salida


@router.get("/catalogo/{sku}", summary="Detalle de una referencia")
def detalle(sku: str, conn: sqlite3.Connection = Depends(obtener_conexion)):
    r = [x for x in catalogo(None, None, None, None, conn) if x["sku"] == sku.upper()]
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Referencia no encontrada.")
    return r[0]


@router.get("/oferta", summary="Oferta vigente (para el banner de la página)")
def oferta(conn: sqlite3.Connection = Depends(obtener_conexion)):
    from app.db import ahora, obtener_parametros
    from app.services.precios import oferta_activa
    p = obtener_parametros(conn)
    activa = oferta_activa(p, ahora())
    return {"activa": activa, "nombre": p.get("oferta_nombre"), "descuento_pct": round(float(p.get("oferta_pct", 0)) * 100, 1),
            "inicio": p.get("oferta_inicio"), "fin": p.get("oferta_fin"),
            "volumen_taller": _volumen_talleres(conn), "acumulable": False}


def _volumen_talleres(conn: sqlite3.Connection) -> dict:
    """Mayor descuento por volumen para talleres (regla por segmento). No se acumula con la oferta."""
    fila = conn.execute("SELECT MAX(descuento_volumen) AS pct, MIN(umbral_volumen) AS desde FROM reglas_segmento "
                        "WHERE segmento LIKE 'taller%'").fetchone()
    return {"desde_unidades": int(fila["desde"] or 0), "descuento_pct": round(float(fila["pct"] or 0) * 100, 1)}


@router.get("/preguntas", summary="Preguntas frecuentes (base de conocimiento)")
def preguntas(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute("SELECT id, pregunta, respuesta, sku FROM base_conocimiento ORDER BY id")]


@router.post("/solicitudes", status_code=status.HTTP_201_CREATED,
             summary="Solicitud de cotización (respuesta automática si hay existencias)",
             dependencies=[Depends(limite("publico"))])
def crear_solicitud(
    entrada: SolicitudEntrada,
    request: Request,
    tareas: BackgroundTasks,
    conn: sqlite3.Connection = Depends(obtener_conexion),
):
    resultado = flujo.crear_solicitud(conn, entrada.model_dump(), ip_cliente(request))
    if resultado["tipo_respuesta"] == "automatica":
        tareas.add_task(flujo.tarea_enviar_cotizacion, resultado["cotizacion_id"])
    else:
        tareas.add_task(flujo.tarea_clasificar_bandeja, resultado["cotizacion_id"])
    return resultado


@router.get("/seguimiento/baja/{token}", response_class=HTMLResponse, include_in_schema=True,
            summary="Baja de mensajes de seguimiento", dependencies=[Depends(limite("publico"))])
def baja(token: str, request: Request, conn: sqlite3.Connection = Depends(obtener_conexion)):
    if len(token) > 64 or not seguimientos.dar_de_baja(conn, token, ip_cliente(request)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Enlace de baja inválido.")
    return HTMLResponse(
        "<!doctype html><meta charset='utf-8'><title>Carsystem</title>"
        "<body style='font-family:sans-serif;padding:2rem'><h2>Listo.</h2>"
        "<p>No le enviaremos más mensajes de seguimiento. Su autorización fue revocada y quedó registrada.</p></body>")


@router.get("/salud", summary="Estado de la API e integraciones")
def salud(conn: sqlite3.Connection = Depends(obtener_conexion)):
    from app import config as cfg
    conn.execute("SELECT 1").fetchone()
    return {"api": "ok", "base": "ok", "gemini": "configurado" if cfg.config.gemini_api_key else "contingencia",
            "make": "configurado" if cfg.config.make_webhook_url else "contingencia",
            "correo": cfg.config.modo_correo}
