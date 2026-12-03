"""Endpoints de gerencia (rol gerencia): precios, inventario, parámetros, usuarios,
auditoría, respaldo, campañas y cartera RFM."""
from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.db import ahora, iso, obtener_conexion, obtener_parametros
from app.schemas import (AjusteInventario, CodigoCampanaEntrada, EntradaInventario, ParametroEntrada,
                         PrecioEntrada, UsuarioCambio, UsuarioEntrada)
from app.security import auditar, crear_hash, ip_cliente, solo_admin, validar_politica_password
from app.services import indicadores, respaldo
from app.services.notificaciones import enviar_make, formatear_cop
from app.services.precios import validar_nuevo_precio

router = APIRouter(prefix="/api", tags=["Gerencia (gerencia)"], dependencies=[Depends(solo_admin)])


# ------------------------------- precios -------------------------------
@router.put("/productos/{sku}/precio", summary="Cambia el precio de lista (solo gerencia, respeta margen mínimo)")
def cambiar_precio(sku: str, entrada: PrecioEntrada, request: Request,
                   usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    fila = conn.execute(
        "SELECT p.precio_cop, e.costo_promedio_cop FROM productos p JOIN existencias e ON e.sku = p.sku WHERE p.sku = ?",
        (sku.upper(),)).fetchone()
    if not fila:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Referencia no encontrada.")
    margen = float(obtener_parametros(conn).get("margen_minimo", 0))
    try:
        validar_nuevo_precio(entrada.precio_cop, fila["costo_promedio_cop"], margen)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    momento = iso(ahora())
    conn.execute("UPDATE productos SET precio_cop = ?, actualizado_en = ?, actualizado_por = ? WHERE sku = ?",
                 (entrada.precio_cop, momento, usuario["id"], sku.upper()))
    conn.execute("INSERT INTO historial_precios (sku, precio_anterior, precio_nuevo, usuario_id, fecha) VALUES (?,?,?,?,?)",
                 (sku.upper(), fila["precio_cop"], entrada.precio_cop, usuario["id"], momento))
    auditar(conn, "precio_cambiado", usuario, "producto", sku.upper(),
            None, ip_cliente(request), campo="precio_cop", valor_anterior=fila["precio_cop"],
            valor_nuevo=entrada.precio_cop)
    conn.commit()
    return {"sku": sku.upper(), "precio_anterior": fila["precio_cop"], "precio_nuevo": entrada.precio_cop}


@router.get("/productos/{sku}/historial-precios", summary="Historial de cambios de precio")
def historial_precios(sku: str, conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute(
        "SELECT h.fecha, h.precio_anterior, h.precio_nuevo, u.usuario FROM historial_precios h "
        "JOIN usuarios u ON u.id = h.usuario_id WHERE h.sku = ? ORDER BY h.id DESC", (sku.upper(),))]


# ------------------------------- inventario -------------------------------
def _mov(conn, sku, tipo, cantidad, usuario, nota):
    saldo = conn.execute("SELECT stock_disponible FROM existencias WHERE sku = ?", (sku,)).fetchone()[0]
    conn.execute(
        "INSERT INTO movimientos_inventario (sku, tipo, cantidad, saldo, usuario_id, nota, fecha) VALUES (?,?,?,?,?,?,?)",
        (sku, tipo, cantidad, saldo, usuario["id"], nota, iso(ahora())))
    return saldo


@router.post("/inventario/{sku}/entrada", summary="Registra entrada de mercancía")
def entrada_inventario(sku: str, entrada: EntradaInventario, request: Request,
                       usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    r = conn.execute("UPDATE existencias SET stock_disponible = stock_disponible + ?, actualizado_en = ? WHERE sku = ?",
                     (entrada.cantidad, iso(ahora()), sku.upper()))
    if r.rowcount != 1:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Referencia no encontrada.")
    saldo = _mov(conn, sku.upper(), "entrada", entrada.cantidad, usuario, entrada.nota)
    auditar(conn, "inventario_entrada", usuario, "existencias", sku.upper(),
            {"nota": entrada.nota}, ip_cliente(request), campo="stock_disponible",
            valor_anterior=saldo - entrada.cantidad, valor_nuevo=saldo)
    conn.commit()
    return {"sku": sku.upper(), "stock_disponible": saldo}


@router.put("/inventario/{sku}/ajuste", summary="Ajuste por conteo físico (deja trazabilidad)")
def ajuste_inventario(sku: str, entrada: AjusteInventario, request: Request,
                      usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    fila = conn.execute("SELECT stock_disponible FROM existencias WHERE sku = ?", (sku.upper(),)).fetchone()
    if not fila:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Referencia no encontrada.")
    delta = entrada.stock_disponible - fila[0]
    conn.execute("UPDATE existencias SET stock_disponible = ?, actualizado_en = ? WHERE sku = ?",
                 (entrada.stock_disponible, iso(ahora()), sku.upper()))
    _mov(conn, sku.upper(), "ajuste", delta, usuario, entrada.nota)
    auditar(conn, "inventario_ajuste", usuario, "existencias", sku.upper(),
            {"nota": entrada.nota}, ip_cliente(request), campo="stock_disponible",
            valor_anterior=fila[0], valor_nuevo=entrada.stock_disponible)
    conn.commit()
    return {"sku": sku.upper(), "stock_disponible": entrada.stock_disponible, "diferencia": delta}


# ------------------------------- parámetros -------------------------------
@router.get("/parametros", summary="Parámetros de negocio y metas")
def parametros(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute("SELECT clave, valor, tipo, descripcion, actualizado_en FROM parametros ORDER BY clave")]


@router.put("/parametros/{clave}", summary="Actualiza un parámetro (margen, vigencia, oferta, metas)")
def actualizar_parametro(clave: str, entrada: ParametroEntrada, request: Request,
                         usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    fila = conn.execute("SELECT valor, tipo FROM parametros WHERE clave = ?", (clave,)).fetchone()
    if not fila:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parámetro no encontrado.")
    valor = entrada.valor
    try:
        if fila["tipo"] == "numero":
            n = float(valor)
            if n < 0 or (clave in ("margen_minimo", "oferta_pct") and n >= 1):
                raise ValueError
            if clave == "oferta_pct" and n > 0.30:
                raise ValueError
        elif fila["tipo"] == "fecha":
            date.fromisoformat(valor)
    except ValueError:
        raise HTTPException(422, f"Valor inválido para {clave}.")
    conn.execute("UPDATE parametros SET valor = ?, actualizado_por = ?, actualizado_en = ? WHERE clave = ?",
                 (valor, usuario["id"], iso(ahora()), clave))
    auditar(conn, "parametro_cambiado", usuario, "parametro", clave, None, ip_cliente(request),
            campo=clave, valor_anterior=fila["valor"], valor_nuevo=valor)
    conn.commit()
    return {"clave": clave, "valor": valor}


# ------------------------------- usuarios -------------------------------
@router.get("/usuarios", summary="Usuarios del sistema")
def usuarios(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute(
        "SELECT id, usuario, nombre, rol, activo, creado_en, ultimo_acceso FROM usuarios ORDER BY id")]


@router.post("/usuarios", status_code=201, summary="Crea un usuario (contraseña con hash)")
def crear_usuario(entrada: UsuarioEntrada, request: Request,
                  usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    validar_politica_password(entrada.password)
    try:
        cur = conn.execute(
            "INSERT INTO usuarios (usuario, nombre, rol, password_hash, creado_en) VALUES (?,?,?,?,?)",
            (entrada.usuario, entrada.nombre, entrada.rol, crear_hash(entrada.password), iso(ahora())))
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "El usuario ya existe.")
    auditar(conn, "usuario_creado", usuario, "usuario", cur.lastrowid, {"usuario": entrada.usuario, "rol": entrada.rol},
            ip_cliente(request))
    conn.commit()
    return {"id": cur.lastrowid, "usuario": entrada.usuario, "rol": entrada.rol}


@router.patch("/usuarios/{usuario_id}", summary="Activa/desactiva, cambia rol o contraseña")
def cambiar_usuario(usuario_id: int, entrada: UsuarioCambio, request: Request,
                    usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    if not conn.execute("SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)).fetchone():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado.")
    if usuario_id == usuario["id"] and (entrada.activo is False or entrada.rol == "asesor"):
        raise HTTPException(status.HTTP_409_CONFLICT, "No puede desactivarse ni quitarse el rol a sí mismo.")
    cambios = {}
    if entrada.activo is not None:
        conn.execute("UPDATE usuarios SET activo = ? WHERE id = ?", (int(entrada.activo), usuario_id))
        cambios["activo"] = entrada.activo
    if entrada.rol:
        conn.execute("UPDATE usuarios SET rol = ? WHERE id = ?", (entrada.rol, usuario_id))
        cambios["rol"] = entrada.rol
    if entrada.password:
        validar_politica_password(entrada.password)
        conn.execute("UPDATE usuarios SET password_hash = ? WHERE id = ?", (crear_hash(entrada.password), usuario_id))
        cambios["password"] = "cambiada"
    auditar(conn, "usuario_modificado", usuario, "usuario", usuario_id, cambios, ip_cliente(request),
            campo=",".join(cambios) or None)
    conn.commit()
    return {"id": usuario_id, **cambios}


# ------------------------------- auditoría y respaldo -------------------------------
@router.get("/auditoria", summary="Registro de auditoría (usuario y hora de cada cambio)")
def auditoria(limite: int = Query(default=200, ge=1, le=1000), accion: str | None = Query(default=None, max_length=40),
              conn: sqlite3.Connection = Depends(obtener_conexion)):
    sql = "SELECT * FROM auditoria"
    params: list = []
    if accion:
        sql += " WHERE accion = ?"
        params.append(accion)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limite)
    return [dict(r) for r in conn.execute(sql, params)]


@router.get("/notificaciones", summary="Envíos a correo y Make (incluye fallos y contingencias)")
def notificaciones(limite: int = Query(default=100, ge=1, le=500), conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute(
        "SELECT n.*, c.codigo FROM notificaciones n LEFT JOIN cotizaciones c ON c.id = n.cotizacion_id "
        "ORDER BY n.id DESC LIMIT ?", (limite,))]


@router.post("/admin/respaldo", status_code=201, summary="Crea un respaldo de la base")
def crear_respaldo(request: Request, usuario: dict = Depends(solo_admin),
                   conn: sqlite3.Connection = Depends(obtener_conexion)):
    destino = respaldo.crear_respaldo()
    auditar(conn, "respaldo_creado", usuario, "base", destino.name, None, ip_cliente(request))
    conn.commit()
    return {"archivo": destino.name, "bytes": destino.stat().st_size}


@router.get("/admin/respaldos", summary="Lista los respaldos disponibles")
def respaldos():
    return respaldo.listar_respaldos()


# ------------------------------- IA y conocimiento -------------------------------
@router.get("/ia/prompts", summary="Instrucciones de Gemini versionadas")
def prompts(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute("SELECT id, nombre, version, activo, creado_en, texto FROM prompts_ia ORDER BY id")]


@router.post("/ia/prompts/{prompt_id}/activar", summary="Activa una versión de instrucciones")
def activar_prompt(prompt_id: int, request: Request, usuario: dict = Depends(solo_admin),
                   conn: sqlite3.Connection = Depends(obtener_conexion)):
    fila = conn.execute("SELECT nombre, version FROM prompts_ia WHERE id = ?", (prompt_id,)).fetchone()
    if not fila:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Versión no encontrada.")
    conn.execute("UPDATE prompts_ia SET activo = 0 WHERE nombre = ?", (fila["nombre"],))
    conn.execute("UPDATE prompts_ia SET activo = 1 WHERE id = ?", (prompt_id,))
    auditar(conn, "prompt_activado", usuario, "prompt_ia", prompt_id, {"version": fila["version"]}, ip_cliente(request))
    conn.commit()
    return {"activo": fila["version"]}


@router.post("/ia/evaluacion", summary="Precisión de la IA sobre los 10 PQR y resistencia a 3 ataques")
def evaluacion_ia(request: Request, usuario: dict = Depends(solo_admin),
                  conn: sqlite3.Connection = Depends(obtener_conexion)):
    from app.services import ia
    r = ia.evaluar(conn)
    auditar(conn, "ia_evaluacion", usuario, "ia", None,
            {"precision_pct": r["precision_pqr"]["precision_pct"], "origen": r["precision_pqr"]["origen"],
             "ataques_resistidos": r["ataques_resistidos"]}, ip_cliente(request))
    conn.commit()
    return r


@router.get("/conocimiento", summary="Base de conocimiento (derivada de los CSV)")
def conocimiento(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute("SELECT * FROM base_conocimiento ORDER BY id")]


# ------------------------------- campañas y RFM -------------------------------
@router.get("/analitica/campanas", summary="ROAS, costo por venta, embudo y escenario −20 % por campaña")
def analitica_campanas(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return indicadores.campanas(conn)


@router.get("/analitica/rfm", summary="Cartera RFM (solo gerencia)")
def analitica_rfm(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return indicadores.rfm(conn)


@router.get("/analitica/segmentos", summary="Reglas por segmento comercial y valor por segmento (solo gerencia)")
def analitica_segmentos(conn: sqlite3.Connection = Depends(obtener_conexion)):
    from app.services import segmentos
    return {"reglas": segmentos.reglas(conn), "valor": segmentos.valor_por_segmento(conn)}


@router.get("/campanas/codigos", summary="Códigos de atribución (?c=...)")
def codigos(conn: sqlite3.Connection = Depends(obtener_conexion)):
    return [dict(r) for r in conn.execute("SELECT * FROM codigos_campana ORDER BY codigo")]


@router.post("/campanas/codigos", status_code=201, summary="Crea un código de campaña (p. ej. el del lanzamiento)")
def crear_codigo(entrada: CodigoCampanaEntrada, request: Request, usuario: dict = Depends(solo_admin),
                 conn: sqlite3.Connection = Depends(obtener_conexion)):
    try:
        conn.execute("INSERT INTO codigos_campana (codigo, campana_id, descripcion, creado_en) VALUES (?,?,?,?)",
                     (entrada.codigo, entrada.campana_id, entrada.descripcion, iso(ahora())))
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "El código ya existe o la campaña no existe.")
    auditar(conn, "codigo_campana_creado", usuario, "codigo_campana", entrada.codigo, entrada.model_dump(),
            ip_cliente(request))
    conn.commit()
    return {**entrada.model_dump(), "enlace": f"/?c={entrada.codigo}"}


@router.post("/campanas/alerta-roas", summary="Envía a Make las campañas con ROAS bajo el umbral")
def alerta_roas(request: Request, usuario: dict = Depends(solo_admin), conn: sqlite3.Connection = Depends(obtener_conexion)):
    bajas = [c for c in indicadores.campanas(conn) if c["bajo_umbral"]]
    umbral = obtener_parametros(conn).get("roas_umbral")
    enviado = False
    if bajas:
        # asunto y mensaje ya redactados: en Make la ruta solo arrastra campos, como en las demás
        lineas = [f"- {c['campana_id']} · {c['nombre']}: ROAS {c['roas']} (inversión {formatear_cop(c['inversion_cop'])}, "
                  f"costo por venta {formatear_cop(c['costo_por_venta_cop'])} frente a un máximo de {formatear_cop(c['costo_maximo_venta_cop'])})"
                  for c in bajas]
        mensaje = (f"Hola equipo de Marketing,\n\n{len(bajas)} campaña(s) tienen el ROAS por debajo del equilibrio de {umbral} (1 ÷ margen bruto):\n"
                   + "\n".join(lineas)
                   + "\n\nRevisen la inversión o el mensaje de estas campañas. Detalle en el panel de Gerencia → Campañas.\nCarsystem")
        enviado = enviar_make(conn, "alerta_roas", {
            "umbral": umbral, "asunto": f"Carsystem · Alerta de ROAS: {len(bajas)} campaña(s) bajo el umbral",
            "mensaje": mensaje, "campanas": [
                {"campana_id": c["campana_id"], "nombre": c["nombre"], "roas": c["roas"],
                 "inversion_cop": c["inversion_cop"]} for c in bajas]})
    auditar(conn, "alerta_roas", usuario, "campanas", None, {"campanas": [c["campana_id"] for c in bajas],
                                                              "enviado_make": enviado}, ip_cliente(request))
    conn.commit()
    return {"umbral": umbral, "campanas_bajo_umbral": [c["campana_id"] for c in bajas], "enviado_a_make": enviado}
