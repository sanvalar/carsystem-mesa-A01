"""Salidas hacia el cliente y hacia Make. Nunca lanzan excepción: registran el resultado
(enviado / fallido / contingencia) en la tabla notificaciones para que el asesor lo vea."""
from __future__ import annotations

import logging
import smtplib
import sqlite3
from email.message import EmailMessage

import httpx

from app import config as cfg
from app.db import ahora, iso

log = logging.getLogger("carsystem.notificaciones")


def _registrar(conn, *, canal, evento, estado, cotizacion_id=None, cliente_id=None,
               destinatario=None, asunto=None, error=None) -> None:
    conn.execute(
        "INSERT INTO notificaciones (cotizacion_id, cliente_id, canal, evento, destinatario, asunto, estado, error, fecha) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (cotizacion_id, cliente_id, canal, evento, destinatario, asunto, estado, (error or "")[:500] or None, iso(ahora())),
    )
    conn.commit()


def enviar_make(conn: sqlite3.Connection, evento: str, datos: dict, *, cotizacion_id=None, cliente_id=None) -> bool:
    """POST al webhook de Make con {"evento": ..., ...}. Devuelve True si Make respondió 2xx."""
    url = cfg.config.make_webhook_url
    if not url:
        _registrar(conn, canal="make", evento=evento, estado="contingencia", cotizacion_id=cotizacion_id,
                   cliente_id=cliente_id, error="MAKE_WEBHOOK_URL no configurada")
        return False
    try:
        with httpx.Client(timeout=cfg.config.make_timeout) as cliente:
            r = cliente.post(url, json={"evento": evento, "origen": "carsystem-api", **datos})
            r.raise_for_status()
        _registrar(conn, canal="make", evento=evento, estado="enviado", cotizacion_id=cotizacion_id, cliente_id=cliente_id)
        return True
    except Exception as exc:
        log.warning("Make falló (%s): %s", evento, exc)
        _registrar(conn, canal="make", evento=evento, estado="fallido", cotizacion_id=cotizacion_id,
                   cliente_id=cliente_id, error=f"{type(exc).__name__}: {exc}")
        return False


def enviar_correo(conn: sqlite3.Connection, *, destinatario: str | None, asunto: str, cuerpo: str,
                  evento: str, cotizacion_id=None, cliente_id=None) -> str:
    """Envía por SMTP; si no hay SMTP, delega en Make (evento enviar_correo); si tampoco, contingencia.
    Devuelve el estado: 'enviado' | 'fallido' | 'contingencia'."""
    if not destinatario:
        _registrar(conn, canal="correo", evento=evento, estado="contingencia", cotizacion_id=cotizacion_id,
                   cliente_id=cliente_id, asunto=asunto, error="El cliente no tiene correo registrado")
        return "contingencia"

    modo = cfg.config.modo_correo
    if modo == "smtp":
        try:
            msg = EmailMessage()
            msg["From"] = cfg.config.smtp_remitente
            msg["To"] = destinatario
            msg["Subject"] = asunto
            msg.set_content(cuerpo)
            with smtplib.SMTP(cfg.config.smtp_host, cfg.config.smtp_puerto, timeout=10) as s:
                if cfg.config.smtp_tls:
                    s.starttls()
                if cfg.config.smtp_usuario:
                    s.login(cfg.config.smtp_usuario, cfg.config.smtp_password)
                s.send_message(msg)
            _registrar(conn, canal="correo", evento=evento, estado="enviado", cotizacion_id=cotizacion_id,
                       cliente_id=cliente_id, destinatario=destinatario, asunto=asunto)
            return "enviado"
        except Exception as exc:
            log.warning("SMTP falló: %s", exc)
            _registrar(conn, canal="correo", evento=evento, estado="fallido", cotizacion_id=cotizacion_id,
                       cliente_id=cliente_id, destinatario=destinatario, asunto=asunto,
                       error=f"{type(exc).__name__}: {exc}")
            return "fallido"

    if modo == "make":
        ok = enviar_make(conn, "enviar_correo",
                         {"para": destinatario, "asunto": asunto, "cuerpo": cuerpo, "evento_origen": evento},
                         cotizacion_id=cotizacion_id, cliente_id=cliente_id)
        estado = "enviado" if ok else "fallido"
        _registrar(conn, canal="correo", evento=evento, estado=estado, cotizacion_id=cotizacion_id,
                   cliente_id=cliente_id, destinatario=destinatario, asunto=asunto,
                   error=None if ok else "Make no confirmó el envío")
        return estado

    _registrar(conn, canal="correo", evento=evento, estado="contingencia", cotizacion_id=cotizacion_id,
               cliente_id=cliente_id, destinatario=destinatario, asunto=asunto,
               error="Sin SMTP ni Make configurados: el asesor debe enviar la cotización manualmente")
    return "contingencia"


def formatear_cop(valor: int | float | None) -> str:
    if valor is None:
        return "—"
    return "$" + f"{int(valor):,}".replace(",", ".")


def cuerpo_cotizacion(cot: dict, producto: dict, nombre: str, encabezado: str | None = None) -> str:
    """Bloque de precio generado por la API (nunca por la IA)."""
    texto = encabezado.strip() + "\n\n" if encabezado else f"Hola {nombre},\n\nGracias por cotizar con Carsystem.\n\n"
    texto += (
        f"Cotización {cot['codigo']}\n"
        f"Referencia: {producto['sku']} · {producto['producto']} ({producto['marca']})\n"
        f"Cantidad: {cot['cantidad']}\n"
        f"Precio unitario: {formatear_cop(cot['precio_unitario'])}\n"
        f"Total: {formatear_cop(cot['total'])}\n"
        f"Oferta válida hasta: {cot['vigencia_hasta']}\n"
    )
    texto += "\nPara confirmar su pedido responda este correo o escríbanos por WhatsApp.\nCarsystem · Repuestos"
    return texto
