"""Tablero (asesor/gerencia) y endpoints de SOLO LECTURA para Power BI (conector Web).

Power BI nunca se conecta a la base: consulta estos endpoints con el encabezado X-API-Key.
Las respuestas son listas planas de objetos JSON, que Power Query convierte en tablas.
"""
from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends

from app.db import obtener_conexion
from app.security import solo_asesor_o_admin, verificar_clave_powerbi
from app.services import indicadores

router = APIRouter(prefix="/api", tags=["Tablero y Power BI"])


@router.get("/tablero", summary="Línea base vs. metas vs. actual, tiempos, cierres por canal y motivos",
            dependencies=[Depends(solo_asesor_o_admin)])
def tablero(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return indicadores.tablero(conn)


Conjunto = Literal["cotizaciones", "ventas", "inventario", "indicadores", "cierres_por_canal", "motivos_perdida",
                   "campanas", "conversion_segmento", "ab_recordatorio"]


@router.get("/powerbi/{conjunto}", summary="Datos planos de solo lectura para Power BI",
            dependencies=[Depends(verificar_clave_powerbi)])
def powerbi(conjunto: Conjunto, conn: sqlite3.Connection = Depends(obtener_conexion)):
    if conjunto == "cotizaciones":
        return [dict(r) for r in conn.execute(
            "SELECT c.codigo AS cotizacion, c.origen, c.cliente_id, cl.segmento, c.sku, p.categoria, c.cantidad, "
            "c.canal, c.campana_id, c.codigo_campana, c.precio_unitario, c.total, c.estado, c.tipo_respuesta, "
            "c.hora_solicitud, c.hora_respuesta, ROUND(c.segundos_respuesta / 3600.0, 4) AS horas_respuesta, "
            "c.segundos_respuesta, c.urgencia, ci.motivo AS motivo_cierre, ci.recuperada_tras_recordatorio "
            "FROM cotizaciones c JOIN clientes cl ON cl.cliente_id = c.cliente_id JOIN productos p ON p.sku = c.sku "
            "LEFT JOIN cierres ci ON ci.cotizacion_id = c.id ORDER BY c.id")]
    if conjunto == "ventas":
        return [dict(r) for r in conn.execute(
            "SELECT v.codigo AS venta, v.origen, v.fecha, v.cliente_id, cl.segmento, v.sku, p.categoria, v.cantidad, "
            "v.valor_cop, c.codigo AS cotizacion, c.canal, c.campana_id FROM ventas v "
            "JOIN clientes cl ON cl.cliente_id = v.cliente_id JOIN productos p ON p.sku = v.sku "
            "LEFT JOIN cotizaciones c ON c.id = v.cotizacion_id ORDER BY v.id")]
    if conjunto == "inventario":
        return [dict(r) for r in conn.execute(
            "SELECT e.sku, p.producto, p.categoria, p.precio_cop, e.costo_promedio_cop, e.stock_registrado_hoja, "
            "e.stock_fisico_conteo, e.stock_fisico_conteo - e.stock_registrado_hoja AS diferencia, e.stock_disponible, "
            f"e.stock_minimo, e.tiempo_reposicion_dias, {indicadores.SQL_PUNTO_REORDEN} AS punto_reorden "
            "FROM existencias e JOIN productos p ON p.sku = e.sku ORDER BY e.sku")]
    if conjunto == "indicadores":
        t = indicadores.tablero(conn)
        return [{k: i.get(k) for k in ("id", "nombre", "linea_base", "meta", "actual", "sentido")}
                for i in t["indicadores"] if "detalle" not in i]
    if conjunto == "cierres_por_canal":
        return indicadores.cierres_por_canal(conn)
    if conjunto == "motivos_perdida":
        return indicadores.motivos_perdida(conn)
    if conjunto == "conversion_segmento":
        return indicadores.conversion_por_segmento(conn)
    if conjunto == "ab_recordatorio":
        return indicadores.ab_recordatorio(conn)
    # campanas
    return [{k: v for k, v in c.items() if k not in ("embudo", "escenario_menos_20")}
            | {f"embudo_{k}": v for k, v in c["embudo"].items()}
            | {"escenario_inversion_cop": c["escenario_menos_20"]["inversion_cop"],
               "escenario_roas": c["escenario_menos_20"]["roas_si_ventas_constantes"]}
            for c in indicadores.campanas(conn)]


# Ruta del kit de seguridad del equipo: /reportes/{conjunto} con el encabezado X-PowerBI-Token.
reportes = APIRouter(prefix="/reportes", tags=["Tablero y Power BI"])


@reportes.get("/{conjunto}", summary="Alias de /api/powerbi/{conjunto} (encabezado X-PowerBI-Token)",
              dependencies=[Depends(verificar_clave_powerbi)])
def reportes_powerbi(conjunto: Conjunto, conn: sqlite3.Connection = Depends(obtener_conexion)):
    return powerbi(conjunto, conn)
