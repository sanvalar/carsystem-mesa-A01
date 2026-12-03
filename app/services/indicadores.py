"""Cálculo de los nueve indicadores: línea base (CSV del caso) frente a meta y valor actual (MVP)."""
from __future__ import annotations

import sqlite3
import math
import statistics
from datetime import date

from app.db import obtener_parametros
from app.services import segmentos


DIAS_JUL_SEP = 92  # 1 de julio a 30 de septiembre de 2026 (periodo de unidades_vendidas_jul_sep)

# Punto de reorden (INV-01, frente E-Commerce). Se calcula con la demanda real, no con stock_minimo
# (el caso muestra que stock_minimo no sigue la demanda):
#   demanda_diaria  = unidades jul–sep ÷ 92
#   stock_seguridad = máx(1, ⌈demanda × 7 días⌉)        (0 si la referencia no rota)
#   punto_reorden   = ⌈demanda × días de reposición + stock_seguridad⌉
DIAS_SEGURIDAD = 7
CICLO_PEDIDO_DIAS = 30        # el pedido sugerido cubre la reposición + 30 días de demanda
UMBRAL_VIGILAR_DIAS = 60      # cobertura por debajo → «vigilar»
UMBRAL_SOBRESTOCK_DIAS = 180  # cobertura por encima → «sobrestock»


def _techo_sql(x: str) -> str:
    return f"(CAST(ROUND({x}, 6) AS INTEGER) + (ROUND({x}, 6) > CAST(ROUND({x}, 6) AS INTEGER)))"


_UNIDADES = "COALESCE(e.unidades_vendidas_jul_sep, 0)"
_DEMANDA = f"({_UNIDADES} * 1.0 / {DIAS_JUL_SEP})"
SQL_STOCK_SEGURIDAD = f"(CASE WHEN {_UNIDADES} = 0 THEN 0 ELSE MAX(1, {_techo_sql(f'{_DEMANDA} * {DIAS_SEGURIDAD}')}) END)"
SQL_PUNTO_REORDEN = (
    f"(CASE WHEN {_UNIDADES} = 0 THEN 0 "
    f"ELSE {_techo_sql(f'{_DEMANDA} * e.tiempo_reposicion_dias + {SQL_STOCK_SEGURIDAD}')} END)"
)


def apto_promocion(stock: int, unidades: int | None, reposicion_dias: int) -> bool:
    """La cobertura aguanta una demanda duplicada hasta que llegue la reposición (con su colchón)."""
    unidades = unidades or 0
    if unidades == 0:
        return True
    cobertura = stock / (unidades / DIAS_JUL_SEP)
    return cobertura >= 2 * (reposicion_dias + DIAS_SEGURIDAD)


def reorden(conn: sqlite3.Connection) -> list[dict]:
    """Punto de reorden, cobertura, estado y pedido sugerido por referencia (con el stock físico disponible)."""
    salida = []
    for r in conn.execute(
            f"SELECT e.sku, p.producto, p.categoria, e.stock_registrado_hoja, e.stock_fisico_conteo, e.stock_disponible, "
            f"e.stock_minimo, e.tiempo_reposicion_dias, e.costo_promedio_cop, {_UNIDADES} AS unidades, "
            f"{SQL_STOCK_SEGURIDAD} AS stock_seguridad, {SQL_PUNTO_REORDEN} AS punto_reorden "
            f"FROM existencias e JOIN productos p ON p.sku = e.sku ORDER BY e.sku"):
        r = dict(r)
        demanda = r["unidades"] / DIAS_JUL_SEP
        cobertura = round(r["stock_disponible"] / demanda, 1) if demanda else None
        if not r["unidades"]:
            estado = "sin_rotacion"
        elif r["stock_disponible"] <= r["punto_reorden"]:
            estado = "reordenar"
        elif cobertura < UMBRAL_VIGILAR_DIAS:
            estado = "vigilar"
        elif cobertura > UMBRAL_SOBRESTOCK_DIAS:
            estado = "sobrestock"
        else:
            estado = "ok"
        objetivo = math.ceil(round(demanda * (r["tiempo_reposicion_dias"] + CICLO_PEDIDO_DIAS) + r["stock_seguridad"], 6))
        r.update(demanda_diaria=round(demanda, 3), cobertura_dias=cobertura, estado=estado,
                 apto_promocion=apto_promocion(r["stock_disponible"], r["unidades"], r["tiempo_reposicion_dias"]),
                 pedido_sugerido=max(0, objetivo - r["stock_disponible"]) if estado == "reordenar" else 0,
                 valor_ajuste_cop=(r["stock_fisico_conteo"] - r["stock_registrado_hoja"]) * r["costo_promedio_cop"])
        salida.append(r)
    return salida


def _mediana(valores: list[float]) -> float | None:
    return round(statistics.median(valores), 4) if valores else None


def _pct(parte: float, total: float) -> float | None:
    return round(parte * 100.0 / total, 1) if total else None


def linea_base(conn: sqlite3.Connection) -> dict:
    horas = [r[0] / 3600 for r in conn.execute(
        "SELECT segundos_respuesta FROM cotizaciones WHERE origen = 'csv' AND segundos_respuesta IS NOT NULL")]
    total, ganadas = conn.execute(
        "SELECT COUNT(*), SUM(estado = 'Ganada') FROM cotizaciones WHERE origen = 'csv'").fetchone()
    perdidas = total - ganadas
    sin_motivo = conn.execute(
        "SELECT COUNT(*) FROM cierres WHERE origen = 'csv' AND resultado = 'Perdida' AND motivo IS NULL").fetchone()[0]
    con_origen = conn.execute(
        "SELECT COUNT(DISTINCT cotizacion_id) FROM interacciones WHERE cotizacion_id IS NOT NULL "
        "AND origen_contacto IS NOT NULL AND origen_contacto <> 'No registrado'").fetchone()[0]
    reg, fis = conn.execute("SELECT SUM(stock_registrado_hoja), SUM(stock_fisico_conteo) FROM existencias").fetchone()
    return {
        "fuente": "CSV del caso (COT-01, INV-01, interacciones)",
        "cotizaciones": total,
        "ganadas": ganadas,
        "perdidas": perdidas,
        "mediana_horas": _mediana(horas),
        "tasa_cierre_pct": _pct(ganadas, total),
        "respuestas_automaticas_pct": 0.0,
        "cotizaciones_con_origen_registrado_pct": _pct(con_origen, total),
        "perdidas_sin_motivo": sin_motivo,
        "ganadas_sin_motivo": ganadas,
        "inventario_registrado": reg,
        "inventario_fisico": fis,
        "inventario_diferencia": fis - reg,
    }


def actual_mvp(conn: sqlite3.Connection) -> dict:
    filas = [dict(r) for r in conn.execute(
        "SELECT c.*, cl.segmento FROM cotizaciones c JOIN clientes cl ON cl.cliente_id = c.cliente_id "
        "WHERE c.origen = 'mvp'")]
    respondidas = [f for f in filas if f["segundos_respuesta"] is not None]
    ganadas = sum(1 for f in filas if f["estado"] == "Ganada")
    perdidas = sum(1 for f in filas if f["estado"] == "Perdida")
    automaticas = sum(1 for f in filas if f["tipo_respuesta"] == "automatica")
    con_canal = sum(1 for f in filas if f["canal"])
    recordatorios = conn.execute(
        "SELECT COUNT(DISTINCT cotizacion_id) FROM seguimientos WHERE tipo = 'recordatorio' AND estado = 'enviado'"
    ).fetchone()[0]
    recuperadas = conn.execute(
        "SELECT COUNT(*) FROM cierres WHERE origen = 'mvp' AND recuperada_tras_recordatorio = 1").fetchone()[0]
    venta_cruzada = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(v.valor_cop), 0) FROM ventas v JOIN cotizaciones c ON c.id = v.cotizacion_id "
        "WHERE c.codigo_campana = 'POSVENTA'").fetchone()
    disponible = conn.execute("SELECT SUM(stock_disponible) FROM existencias").fetchone()[0]
    seg = [f["segundos_respuesta"] for f in respondidas]
    return {
        "cotizaciones": len(filas),
        "respondidas": len(respondidas),
        "pendientes_bandeja": sum(1 for f in filas if f["estado"] == "Pendiente asesor"),
        "abiertas": sum(1 for f in filas if f["estado"] == "Enviada"),
        "ganadas": ganadas,
        "perdidas": perdidas,
        "mediana_segundos": _mediana(seg),
        "mediana_horas": round(_mediana(seg) / 3600, 4) if seg else None,
        "mediana_segundos_automaticas": _mediana(
            [f["segundos_respuesta"] for f in respondidas if f["tipo_respuesta"] == "automatica"]),
        "mediana_segundos_asesor": _mediana(
            [f["segundos_respuesta"] for f in respondidas if f["tipo_respuesta"] == "asesor"]),
        "respuestas_automaticas_pct": _pct(automaticas, len(filas)),
        "tasa_cierre_pct": _pct(ganadas, ganadas + perdidas),
        "cotizaciones_con_canal_pct": _pct(con_canal, len(filas)),
        "recordatorios_enviados": recordatorios,
        "recuperadas_tras_recordatorio": recuperadas,
        "recuperadas_pct": _pct(recuperadas, recordatorios),
        "venta_cruzada_ventas": venta_cruzada[0],
        "venta_cruzada_valor_cop": venta_cruzada[1],
        "perdidas_sin_motivo": 0,
        "inventario_disponible": disponible,
    }


def conversion_por_segmento(conn: sqlite3.Connection) -> list[dict]:
    salida = []
    for r in conn.execute(
        "SELECT c.origen, cl.segmento, COUNT(*) AS cotizaciones, SUM(c.estado = 'Ganada') AS ganadas, "
        "SUM(c.estado IN ('Ganada','Perdida')) AS cerradas "
        "FROM cotizaciones c JOIN clientes cl ON cl.cliente_id = c.cliente_id GROUP BY c.origen, cl.segmento "
        "ORDER BY c.origen, cl.segmento"):
        d = dict(r)
        d["conversion_pct"] = _pct(d["ganadas"] or 0, d["cerradas"] or 0)
        salida.append(d)
    return salida


def cierres_por_canal(conn: sqlite3.Connection) -> list[dict]:
    salida = []
    for r in conn.execute(
        "SELECT origen, canal, COUNT(*) AS cotizaciones, SUM(estado = 'Ganada') AS ganadas, "
        "SUM(estado = 'Perdida') AS perdidas FROM cotizaciones GROUP BY origen, canal ORDER BY origen, cotizaciones DESC"):
        d = dict(r)
        d["tasa_cierre_pct"] = _pct(d["ganadas"] or 0, (d["ganadas"] or 0) + (d["perdidas"] or 0))
        salida.append(d)
    return salida


def motivos_perdida(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT origen, COALESCE(motivo, 'Sin motivo registrado') AS motivo, COUNT(*) AS cantidad FROM cierres "
        "WHERE resultado = 'Perdida' GROUP BY origen, motivo ORDER BY origen, cantidad DESC")]


def ab_recordatorio(conn: sqlite3.Connection) -> list[dict]:
    salida = []
    for variante in ("A", "B"):
        enviados = conn.execute(
            "SELECT COUNT(*) FROM seguimientos WHERE tipo = 'recordatorio' AND estado = 'enviado' AND variante = ?",
            (variante,)).fetchone()[0]
        ganadas = conn.execute(
            "SELECT COUNT(*) FROM cierres WHERE recuperada_tras_recordatorio = 1 AND variante_recordatorio = ?",
            (variante,)).fetchone()[0]
        salida.append({"variante": variante, "enviados": enviados, "ganadas": ganadas,
                       "conversion_pct": _pct(ganadas, enviados)})
    return salida


def campanas(conn: sqlite3.Connection) -> list[dict]:
    params = obtener_parametros(conn)
    umbral = float(params.get("roas_umbral", 3.1))
    costo_max = float(params.get("costo_maximo_venta", 202000))
    salida = []
    for c in conn.execute("SELECT * FROM campanas ORDER BY campana_id"):
        c = dict(c)
        mvp = conn.execute(
            "SELECT COUNT(DISTINCT c.id) AS cot, COUNT(v.id) AS ventas, COALESCE(SUM(v.valor_cop), 0) AS valor "
            "FROM cotizaciones c LEFT JOIN ventas v ON v.cotizacion_id = c.id "
            "WHERE c.origen = 'mvp' AND c.campana_id = ?", (c["campana_id"],)).fetchone()
        ventas = (c["ventas_con_origen"] or 0) + mvp["ventas"]
        valor = (c["valor_ventas_con_origen_cop"] or 0) + mvp["valor"]
        inversion = c["inversion_cop"] or 0
        roas = round(valor / inversion, 2) if inversion else None
        inv_esc = round(inversion * 0.8)
        costo_venta = round(inversion / ventas) if ventas and inversion else None
        costo_esc = round(inv_esc / ventas) if ventas and inv_esc else None
        salida.append({
            "campana_id": c["campana_id"], "nombre": c["nombre"], "canal": c["canal"], "tipo": c["tipo"],
            "inversion_cop": inversion,
            "embudo": {"alcance": c["alcance"], "interacciones": c["interacciones"], "clics": c["clics"],
                       "mensajes": c["mensajes_recibidos_plataforma"], "contactos": c["contactos_registrados"],
                       "cotizaciones": (c["cotizaciones_con_origen"] or 0) + mvp["cot"], "ventas": ventas},
            "cotizaciones_mvp": mvp["cot"], "ventas_mvp": mvp["ventas"],
            "ventas": ventas, "valor_ventas_cop": valor, "roas": roas,
            "costo_por_venta_cop": costo_venta,
            "costo_maximo_venta_cop": costo_max,
            "sobre_costo_maximo": costo_venta is not None and costo_venta > costo_max,
            "bajo_umbral": roas is not None and roas < umbral,
            "escenario_menos_20": {
                "inversion_cop": inv_esc,
                "roas_si_ventas_constantes": round(valor / inv_esc, 2) if inv_esc else None,
                "costo_por_venta_si_ventas_constantes": costo_esc,
                "dentro_costo_maximo": costo_esc is not None and costo_esc <= costo_max,
                "supuesto": "Las ventas se mantienen con 20 % menos de inversión (escenario optimista).",
            },
            "nota_medicion": c["nota_medicion"],
        })
    return salida


def rfm(conn: sqlite3.Connection) -> dict:
    filas = [dict(r) for r in conn.execute(
        "SELECT cl.cliente_id, cl.nombre, cl.segmento, cl.condicion_pago, MAX(v.fecha) AS ultima, COUNT(v.id) AS f, "
        "SUM(v.valor_cop) AS m FROM clientes cl JOIN ventas v ON v.cliente_id = cl.cliente_id GROUP BY cl.cliente_id")]
    if not filas:
        return {"fecha_referencia": None, "clientes": []}
    referencia = max(date.fromisoformat(f["ultima"][:10]) for f in filas)

    def puntuar(valores: list[float], valor: float, inverso: bool = False) -> int:
        orden = sorted(valores)
        n = len(orden)
        pos = sum(1 for v in orden if v <= valor) / n
        puntaje = 1 if pos <= 1 / 3 else 2 if pos <= 2 / 3 else 3
        return 4 - puntaje if inverso else puntaje

    for f in filas:
        f["recencia_dias"] = (referencia - date.fromisoformat(f["ultima"][:10])).days
    rs = [f["recencia_dias"] for f in filas]
    fs = [f["f"] for f in filas]
    ms = [f["m"] for f in filas]
    for f in filas:
        f["R"] = puntuar(rs, f["recencia_dias"], inverso=True)
        f["F"] = puntuar(fs, f["f"])
        f["M"] = puntuar(ms, f["m"])
        total = f["R"] + f["F"] + f["M"]
        f["segmento_rfm"] = "Campeón" if total >= 8 else "Leal" if total >= 6 else "En riesgo" if f["R"] == 1 else "Ocasional"
        f["segmento_comercial"] = segmentos.clasificar(f["segmento"], f["condicion_pago"], f["f"])
        f["segmento_comercial_nombre"] = segmentos.NOMBRES[f["segmento_comercial"]]
        f["frecuencia"] = f.pop("f")
        f["valor_cop"] = f.pop("m")
    filas.sort(key=lambda x: (-(x["R"] + x["F"] + x["M"]), -x["valor_cop"]))
    return {"fecha_referencia": referencia.isoformat(), "clientes": filas}


def tablero(conn: sqlite3.Connection) -> dict:
    base = linea_base(conn)
    act = actual_mvp(conn)
    p = obtener_parametros(conn)
    camp = campanas(conn)
    ab = ab_recordatorio(conn)
    indicadores = [
        {"id": "tiempo_respuesta", "nombre": "Tiempo de respuesta (mediana, horas)", "linea_base": base["mediana_horas"],
         "meta": p.get("meta_mediana_horas"), "actual": act["mediana_horas"], "sentido": "menor"},
        {"id": "respuestas_automaticas", "nombre": "Respuestas automáticas (%)", "linea_base": 0.0,
         "meta": p.get("meta_respuestas_automaticas_pct"), "actual": act["respuestas_automaticas_pct"], "sentido": "mayor"},
        {"id": "tasa_cierre", "nombre": "Tasa de cierre (%)", "linea_base": base["tasa_cierre_pct"],
         "meta": p.get("meta_tasa_cierre_pct"), "actual": act["tasa_cierre_pct"], "sentido": "mayor"},
        {"id": "cotizaciones_con_canal", "nombre": "Cotizaciones con canal/origen registrado (%)",
         "linea_base": base["cotizaciones_con_origen_registrado_pct"], "meta": p.get("meta_cotizaciones_con_canal_pct"),
         "actual": act["cotizaciones_con_canal_pct"], "sentido": "mayor"},
        {"id": "recuperadas", "nombre": "Recuperadas tras recordatorio (%)", "linea_base": None,
         "meta": p.get("meta_recuperadas_pct"), "actual": act["recuperadas_pct"], "sentido": "mayor",
         "nota": "Sin registro en la línea base"},
        {"id": "venta_cruzada", "nombre": "Venta cruzada (ventas con enlace de posventa)", "linea_base": None,
         "meta": None, "actual": act["venta_cruzada_ventas"], "sentido": "mayor",
         "nota": "Sin registro en la línea base; meta a cargo de E-Commerce"},
        {"id": "conversion_segmento", "nombre": "Conversión por segmento", "detalle": conversion_por_segmento(conn)},
        {"id": "roas_campana", "nombre": "ROAS por campaña", "umbral": p.get("roas_umbral"),
         "detalle": [{"campana_id": c["campana_id"], "nombre": c["nombre"], "roas": c["roas"],
                      "bajo_umbral": c["bajo_umbral"]} for c in camp]},
        {"id": "ab_recordatorio", "nombre": "Conversión por versión A/B del recordatorio", "detalle": ab,
         "ganadora": _ganadora(ab)},
    ]
    reorden = [dict(r) for r in conn.execute(
        f"SELECT e.sku, p.producto, e.stock_disponible, e.stock_minimo, e.tiempo_reposicion_dias, "
        f"{SQL_PUNTO_REORDEN} AS punto_reorden FROM existencias e JOIN productos p ON p.sku = e.sku "
        f"WHERE e.stock_disponible <= {SQL_PUNTO_REORDEN} ORDER BY e.sku")]
    recientes = [dict(r) for r in conn.execute(
        "SELECT codigo, hora_solicitud, hora_respuesta, segundos_respuesta, tipo_respuesta, estado, canal "
        "FROM cotizaciones WHERE origen = 'mvp' ORDER BY id DESC LIMIT 15")]
    return {
        "linea_base": base,
        "actual": act,
        "metas": {k: v for k, v in p.items() if k.startswith("meta_")},
        "indicadores": indicadores,
        "cierres_por_canal": cierres_por_canal(conn),
        "motivos_perdida": motivos_perdida(conn),
        "inventario": {"registrado_hoja": base["inventario_registrado"], "fisico_conteo": base["inventario_fisico"],
                       "diferencia": base["inventario_diferencia"], "disponible_actual": act["inventario_disponible"],
                       "meta_diferencia": p.get("meta_diferencia_inventario"), "bajo_punto_reorden": reorden},
        "tiempos_recientes": recientes,
    }


def _ganadora(ab: list[dict]) -> str | None:
    validas = [a for a in ab if a["conversion_pct"] is not None]
    if len(validas) < 2 or validas[0]["conversion_pct"] == validas[1]["conversion_pct"]:
        return None
    return max(validas, key=lambda a: a["conversion_pct"])["variante"]
