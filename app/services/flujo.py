"""Flujo de venta: solicitud → respuesta automática o bandeja → confirmación → cierre."""
from __future__ import annotations

import json
import secrets
import sqlite3
import time

from fastapi import HTTPException, status

from app.db import ahora, conexion, iso, obtener_parametros, parse
from app.security import auditar
from app.services import ia, seguimientos
from app.services.notificaciones import cuerpo_cotizacion, enviar_correo, enviar_make
from app.services import segmentos
from app.services.precios import calcular_cotizacion

TEXTO_LEY_1581 = "ley1581-v1"
TEXTO_SEGUIMIENTO = "seguimiento-v1"

MOTIVOS_PERDIDA = ["Precio", "Compró a competidor", "Respuesta tardía", "Sin seguimiento", "Sin disponibilidad",
                   "Compatibilidad", "Cliente desistió", "Otro"]
MOTIVOS_GANADA = ["Rapidez de respuesta", "Precio", "Disponibilidad inmediata", "Cliente recurrente",
                  "Asesoría técnica", "Recordatorio", "Otro"]


def _siguiente_cliente_id(conn) -> str:
    fila = conn.execute(
        "SELECT MAX(CAST(SUBSTR(cliente_id, 2) AS INTEGER)) FROM clientes WHERE cliente_id LIKE 'C%'"
    ).fetchone()
    return f"C{(fila[0] or 0) + 1:03d}"


def _cliente_para_solicitud(conn, d: dict, ip: str) -> str:
    email = d["email"].lower()
    fila = conn.execute("SELECT cliente_id FROM clientes WHERE email = ?", (email,)).fetchone()
    momento = iso(ahora())
    if fila:
        cliente_id = fila["cliente_id"]
        conn.execute(
            "UPDATE clientes SET telefono = COALESCE(?, telefono), canal_preferido = COALESCE(canal_preferido, ?) "
            "WHERE cliente_id = ?", (d.get("telefono"), d["canal_origen"], cliente_id))
    else:
        cliente_id = _siguiente_cliente_id(conn)
        conn.execute(
            "INSERT INTO clientes (cliente_id, nombre, segmento, canal_preferido, telefono, email, "
            "vehiculo_o_especialidad, fecha_registro, condicion_pago, origen, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (cliente_id, d["nombre"], d["tipo_cliente"], d["canal_origen"], d.get("telefono"), email,
             d.get("vehiculo"), momento[:10], "Contado", "mvp", momento))
    conn.execute(
        "INSERT INTO consentimientos (cliente_id, tipo, otorgado, texto_version, canal, ip, origen, fecha) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (cliente_id, "tratamiento_datos_ley_1581", 1, TEXTO_LEY_1581, d["canal_origen"], ip, "mvp", momento))
    if d.get("acepta_seguimiento"):
        conn.execute(
            "INSERT INTO consentimientos (cliente_id, tipo, otorgado, texto_version, canal, ip, origen, fecha) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (cliente_id, "seguimiento_comercial", 1, TEXTO_SEGUIMIENTO, d["canal_origen"], ip, "mvp", momento))
    return cliente_id


def _apto(producto: dict) -> bool:
    """¿La referencia aguanta una promoción sin quedarse sin existencias? (regla de E-Commerce)."""
    from app.services.indicadores import apto_promocion
    return apto_promocion(producto["stock_disponible"], producto.get("unidades_vendidas_jul_sep"),
                          producto.get("tiempo_reposicion_dias") or 0)


def _datos_producto(conn, sku: str) -> dict:
    fila = conn.execute(
        "SELECT p.*, e.stock_disponible, e.costo_promedio_cop, e.tiempo_reposicion_dias, e.unidades_vendidas_jul_sep, "
        "  (SELECT MAX(requiere_confirmacion) FROM compatibilidades c WHERE c.sku = p.sku) AS requiere_confirmacion "
        "FROM productos p JOIN existencias e ON e.sku = p.sku WHERE p.sku = ?", (sku,)).fetchone()
    if not fila:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"La referencia {sku} no existe en el catálogo.")
    return dict(fila)


def crear_solicitud(conn: sqlite3.Connection, d: dict, ip: str) -> dict:
    """Registra solicitud y cotización. Con existencias responde en el acto (automática)."""
    if not d.get("acepta_ley_1581"):
        raise HTTPException(422,
                            "Debe autorizar el tratamiento de datos personales (Ley 1581 de 2012).")
    hora_solicitud = ahora()
    t0 = time.perf_counter()  # precisión sub-segundo para el tiempo de respuesta automática
    producto = _datos_producto(conn, d["sku"])
    campana_id = None
    if d.get("codigo_campana"):
        fila = conn.execute("SELECT campana_id FROM codigos_campana WHERE codigo = ?",
                            (d["codigo_campana"],)).fetchone()
        campana_id = fila["campana_id"] if fila else None

    try:
        conn.execute("BEGIN IMMEDIATE")
        cliente_id = _cliente_para_solicitud(conn, d, ip)
        segmento = segmentos.segmento_de_cliente(conn, cliente_id)
        sol = conn.execute(
            "INSERT INTO solicitudes (cliente_id, sku, cantidad, canal_origen, codigo_campana, campana_id, vehiculo, "
            "comentario, ip, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (cliente_id, d["sku"], d["cantidad"], d["canal_origen"], d.get("codigo_campana"), campana_id,
             d.get("vehiculo"), d.get("comentario"), ip, iso(hora_solicitud)))
        solicitud_id = sol.lastrowid

        params = obtener_parametros(conn)
        precio = calcular_cotizacion(precio_lista=producto["precio_cop"], costo=producto["costo_promedio_cop"],
                                     cantidad=d["cantidad"], regla=segmentos.regla(conn, segmento), parametros=params,
                                     momento=hora_solicitud, apto_promocion=_apto(producto))
        hay_existencias = producto["stock_disponible"] >= d["cantidad"]
        hora_respuesta = ahora() if hay_existencias else None
        segundos = round(time.perf_counter() - t0, 3) if hora_respuesta else None
        cur = conn.execute(
            "INSERT INTO cotizaciones (codigo, solicitud_id, cliente_id, sku, cantidad, canal, campana_id, codigo_campana, "
            "precio_lista, precio_unitario, descuento_pct, total, reglas_aplicadas, vigencia_hasta, estado, "
            "tipo_respuesta, hora_solicitud, hora_respuesta, segundos_respuesta, origen, creado_en) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("TMP-" + secrets.token_hex(6), solicitud_id, cliente_id, d["sku"], d["cantidad"], d["canal_origen"],
             campana_id, d.get("codigo_campana"), precio["precio_lista"], precio["precio_unitario"],
             precio["descuento_pct"], precio["total"], json.dumps(precio["reglas"], ensure_ascii=False),
             iso(precio["vigencia_hasta"]), "Enviada" if hay_existencias else "Pendiente asesor",
             "automatica" if hay_existencias else "pendiente", iso(hora_solicitud), iso(hora_respuesta), segundos,
             "mvp", iso(hora_solicitud)))
        cot_id = cur.lastrowid
        codigo = f"Q{cot_id:03d}"
        conn.execute("UPDATE cotizaciones SET codigo = ? WHERE id = ?", (codigo, cot_id))
        if hay_existencias:
            seguimientos.programar(conn, cot_id, cliente_id, "recordatorio")
        auditar(conn, "solicitud_creada", None, "cotizacion", codigo,
                {"sku": d["sku"], "cantidad": d["cantidad"], "canal": d["canal_origen"],
                 "automatica": hay_existencias}, ip)
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    respuesta = {
        "cotizacion": codigo,
        "cotizacion_id": cot_id,
        "cliente_id": cliente_id,
        "estado": "Enviada" if hay_existencias else "Pendiente asesor",
        "tipo_respuesta": "automatica" if hay_existencias else "pendiente",
        "producto": {"sku": producto["sku"], "nombre": producto["producto"], "marca": producto["marca"]},
        "hora_solicitud": iso(hora_solicitud),
        "segmento": segmento, "sla_respuesta_min": precio["sla_respuesta_min"],
    }
    if hay_existencias:
        respuesta.update({
            "precio_unitario": precio["precio_unitario"], "precio_lista": precio["precio_lista"],
            "descuento_pct": precio["descuento_pct"], "total": precio["total"], "cantidad": d["cantidad"],
            "vigencia_hasta": iso(precio["vigencia_hasta"]), "reglas": precio["reglas"], "avisos": precio["avisos"],
            "hora_respuesta": iso(hora_respuesta), "segundos_respuesta": segundos,
            "mensaje": "Cotización generada y enviada a su correo.",
        })
    else:
        respuesta["mensaje"] = ("No tenemos existencias suficientes en este momento. Un asesor revisará su solicitud "
                                "y le enviará la cotización con el plazo de entrega.")
    return respuesta


# ----------------------------- tareas de fondo -----------------------------
def tarea_enviar_cotizacion(cot_id: int, encabezado: str | None = None) -> None:
    with conexion() as conn:
        cot = dict(conn.execute("SELECT * FROM cotizaciones WHERE id = ?", (cot_id,)).fetchone())
        cliente = dict(conn.execute("SELECT * FROM clientes WHERE cliente_id = ?", (cot["cliente_id"],)).fetchone())
        producto = dict(conn.execute("SELECT * FROM productos WHERE sku = ?", (cot["sku"],)).fetchone())
        cuerpo = cuerpo_cotizacion(cot, producto, cliente["nombre"].split()[0], encabezado)
        conn.execute("UPDATE cotizaciones SET mensaje_enviado = ? WHERE id = ?", (cuerpo, cot_id))
        conn.commit()
        enviar_correo(conn, destinatario=cliente.get("email"), asunto=f"Carsystem · Cotización {cot['codigo']}",
                      cuerpo=cuerpo, evento="cotizacion_enviada", cotizacion_id=cot_id, cliente_id=cliente["cliente_id"])
        enviar_make(conn, "cotizacion_enviada",
                    {"cotizacion": cot["codigo"], "tipo_respuesta": cot["tipo_respuesta"], "canal": cot["canal"],
                     "sku": cot["sku"], "cantidad": cot["cantidad"], "total": cot["total"],
                     "segundos_respuesta": cot["segundos_respuesta"], "cliente": cliente["nombre"],
                     "segmento": cliente["segmento"], "codigo_campana": cot["codigo_campana"]},
                    cotizacion_id=cot_id, cliente_id=cliente["cliente_id"])


def tarea_clasificar_bandeja(cot_id: int) -> None:
    with conexion() as conn:
        f = conn.execute(
            "SELECT c.*, cl.nombre, cl.segmento, s.vehiculo, s.comentario FROM cotizaciones c "
            "JOIN clientes cl ON cl.cliente_id = c.cliente_id LEFT JOIN solicitudes s ON s.id = c.solicitud_id "
            "WHERE c.id = ?", (cot_id,)).fetchone()
        producto = _datos_producto(conn, f["sku"])
        datos = {"nombre": f["nombre"], "segmento": f["segmento"], "canal": f["canal"], "sku": f["sku"],
                 "producto": producto["producto"], "marca": producto["marca"],
                 "compatibilidad": producto["compatibilidad_texto"],
                 "requiere_confirmacion": producto["requiere_confirmacion"], "cantidad": f["cantidad"],
                 "disponible": producto["stock_disponible"], "reposicion_dias": producto["tiempo_reposicion_dias"],
                 "vehiculo": f["vehiculo"], "comentario": f["comentario"]}
        r = ia.clasificar_y_redactar(conn, datos)
        conn.execute(
            "UPDATE cotizaciones SET urgencia = ?, motivo_urgencia = ?, borrador = ?, ia_origen = ?, "
            "ia_prompt_version = ?, ia_alertas = ? WHERE id = ? AND estado = 'Pendiente asesor'",
            (r["urgencia"], r["motivo_urgencia"], r["borrador"], r["ia_origen"], r["prompt_version"],
             json.dumps(r["alertas"], ensure_ascii=False) if r["alertas"] else None, cot_id))
        auditar(conn, "ia_clasificacion", None, "cotizacion", f["codigo"],
                {"urgencia": r["urgencia"], "origen": r["ia_origen"], "prompt": r["prompt_version"]},
                nombre_usuario="sistema")
        conn.commit()
        enviar_make(conn, "cotizacion_en_bandeja",
                    {"cotizacion": f["codigo"], "urgencia": r["urgencia"], "sku": f["sku"], "cantidad": f["cantidad"],
                     "cliente": f["nombre"], "segmento": f["segmento"]},
                    cotizacion_id=cot_id, cliente_id=f["cliente_id"])


# ----------------------------- acciones del asesor -----------------------------
def obtener_cotizacion(conn, cot_ref: str) -> dict:
    """Acepta id numérico o código (Q097)."""
    if cot_ref.isdigit():
        fila = conn.execute("SELECT * FROM cotizaciones WHERE id = ?", (int(cot_ref),)).fetchone()
    else:
        fila = conn.execute("SELECT * FROM cotizaciones WHERE codigo = ?", (cot_ref.upper(),)).fetchone()
    if not fila:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cotización no encontrada.")
    return dict(fila)


def confirmar_bandeja(conn, cot: dict, borrador: str, usuario: dict, ip: str) -> dict:
    if cot["estado"] != "Pendiente asesor":
        raise HTTPException(status.HTTP_409_CONFLICT, f"La cotización está {cot['estado']}, no en bandeja.")
    momento = ahora()
    # Se recalcula el precio al confirmar (la vigencia corre desde el envío).
    producto = _datos_producto(conn, cot["sku"])
    segmento = segmentos.segmento_de_cliente(conn, cot["cliente_id"])
    precio = calcular_cotizacion(precio_lista=producto["precio_cop"], costo=producto["costo_promedio_cop"],
                                 cantidad=cot["cantidad"], regla=segmentos.regla(conn, segmento),
                                 parametros=obtener_parametros(conn), momento=momento, apto_promocion=_apto(producto))
    borrador_limpio, alertas = ia.filtrar_borrador(borrador)
    segundos = (momento - parse(cot["hora_solicitud"])).total_seconds()
    conn.execute(
        "UPDATE cotizaciones SET estado = 'Enviada', tipo_respuesta = 'asesor', borrador = ?, precio_lista = ?, "
        "precio_unitario = ?, descuento_pct = ?, total = ?, reglas_aplicadas = ?, vigencia_hasta = ?, "
        "hora_respuesta = ?, segundos_respuesta = ?, asesor_id = ? WHERE id = ?",
        (borrador_limpio, precio["precio_lista"], precio["precio_unitario"], precio["descuento_pct"], precio["total"],
         json.dumps(precio["reglas"], ensure_ascii=False), iso(precio["vigencia_hasta"]), iso(momento), segundos,
         usuario["id"], cot["id"]))
    seguimientos.programar(conn, cot["id"], cot["cliente_id"], "recordatorio")
    auditar(conn, "bandeja_confirmada", usuario, "cotizacion", cot["codigo"],
            {"segundos_respuesta": segundos, "alertas_borrador": alertas}, ip,
            campo="estado", valor_anterior="Pendiente asesor", valor_nuevo="Enviada")
    conn.commit()
    return {"cotizacion": cot["codigo"], "estado": "Enviada", "segundos_respuesta": segundos,
            "total": precio["total"], "precio_unitario": precio["precio_unitario"],
            "vigencia_hasta": iso(precio["vigencia_hasta"]), "borrador_enviado": borrador_limpio, "alertas": alertas}


def cerrar_cotizacion(conn, cot: dict, resultado: str, motivo: str, detalle: str | None,
                      usuario: dict, ip: str) -> dict:
    if cot["origen"] != "mvp":
        raise HTTPException(status.HTTP_409_CONFLICT, "Las cotizaciones históricas del CSV no se modifican.")
    if cot["estado"] in ("Ganada", "Perdida"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"La cotización ya fue cerrada como {cot['estado']}.")
    validos = MOTIVOS_GANADA if resultado == "Ganada" else MOTIVOS_PERDIDA
    if motivo not in validos:
        raise HTTPException(422,
                            f"Motivo inválido para {resultado}. Opciones: {', '.join(validos)}.")
    if motivo == "Otro" and not (detalle and detalle.strip()):
        raise HTTPException(422, "Si el motivo es 'Otro' debe explicar el detalle.")
    if resultado == "Ganada" and cot["estado"] != "Enviada":
        raise HTTPException(status.HTTP_409_CONFLICT, "Solo se gana una cotización ya enviada al cliente.")

    momento = iso(ahora())
    venta_codigo = None
    try:
        conn.execute("BEGIN IMMEDIATE")
        recordatorio = conn.execute(
            "SELECT variante FROM seguimientos WHERE cotizacion_id = ? AND tipo = 'recordatorio' AND estado = 'enviado'",
            (cot["id"],)).fetchone()
        if resultado == "Ganada":
            # Descuento atómico: solo si alcanza (no hay reserva de inventario).
            r = conn.execute(
                "UPDATE existencias SET stock_disponible = stock_disponible - ?, actualizado_en = ? "
                "WHERE sku = ? AND stock_disponible >= ?", (cot["cantidad"], momento, cot["sku"], cot["cantidad"]))
            if r.rowcount != 1:
                raise HTTPException(status.HTTP_409_CONFLICT,
                                    "Existencias insuficientes para cerrar como ganada. Registre la entrada de "
                                    "mercancía o cierre como perdida por 'Sin disponibilidad'.")
            saldo = conn.execute("SELECT stock_disponible FROM existencias WHERE sku = ?", (cot["sku"],)).fetchone()[0]
            conn.execute(
                "INSERT INTO movimientos_inventario (sku, tipo, cantidad, saldo, cotizacion_id, usuario_id, nota, fecha) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (cot["sku"], "salida_venta", -cot["cantidad"], saldo, cot["id"], usuario["id"],
                 f"Cierre ganado {cot['codigo']}", momento))
            vid = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM ventas").fetchone()[0]
            venta_codigo = f"V{vid:03d}"
            conn.execute(
                "INSERT INTO ventas (id, codigo, cotizacion_id, fecha, cliente_id, sku, cantidad, valor_cop, origen) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (vid, venta_codigo, cot["id"], momento[:10], cot["cliente_id"], cot["sku"], cot["cantidad"],
                 cot["total"] or 0, "mvp"))
        conn.execute(
            "INSERT INTO cierres (cotizacion_id, resultado, motivo, detalle, recuperada_tras_recordatorio, "
            "variante_recordatorio, usuario_id, origen, fecha) VALUES (?,?,?,?,?,?,?,?,?)",
            (cot["id"], resultado, motivo, detalle, 1 if (recordatorio and resultado == "Ganada") else 0,
             recordatorio["variante"] if recordatorio else None, usuario["id"], "mvp", momento))
        conn.execute("UPDATE cotizaciones SET estado = ? WHERE id = ?", (resultado, cot["id"]))
        seguimientos.cancelar_pendientes(conn, cot["id"], "recordatorio", f"Cotización {resultado.lower()}")
        if resultado == "Ganada":
            seguimientos.programar(conn, cot["id"], cot["cliente_id"], "posventa")
        auditar(conn, "cotizacion_cerrada", usuario, "cotizacion", cot["codigo"],
                {"motivo": motivo, "detalle": detalle, "venta": venta_codigo}, ip,
                campo="estado", valor_anterior=cot["estado"], valor_nuevo=resultado)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    enviar_make(conn, "cotizacion_cerrada",
                {"cotizacion": cot["codigo"], "resultado": resultado, "motivo": motivo, "venta": venta_codigo,
                 "total": cot["total"], "canal": cot["canal"]}, cotizacion_id=cot["id"], cliente_id=cot["cliente_id"])
    from app.services.indicadores import SQL_PUNTO_REORDEN
    stock = conn.execute(f"SELECT e.stock_disponible, {SQL_PUNTO_REORDEN} AS punto FROM existencias e WHERE e.sku = ?",
                         (cot["sku"],)).fetchone()
    return {"cotizacion": cot["codigo"], "resultado": resultado, "motivo": motivo, "venta": venta_codigo,
            "recuperada_tras_recordatorio": bool(recordatorio and resultado == "Ganada"),
            "stock_disponible": stock["stock_disponible"],
            "punto_reorden": stock["punto"], "alerta_reorden": stock["stock_disponible"] <= stock["punto"]}
