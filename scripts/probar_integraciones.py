"""Prueba Gemini y Make con las claves de .env (sin imprimirlas).

Uso:  python scripts/probar_integraciones.py
- Gemini: clasifica un expediente de prueba y verifica que el borrador no traiga precios.
- Make:   envía al webhook un evento "prueba_conexion" (en Make debe verse en el historial del escenario).
No toca carsystem.db. Sirve como evidencia del control 8 (clave solo en la API).
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import httpx  # noqa: E402

from app import config as cfg  # noqa: E402
from app.carga import PROMPT_V1  # noqa: E402
from app.services import ia  # noqa: E402

c = cfg.config
fallas = 0


def linea(ok: bool, texto: str) -> None:
    global fallas
    fallas += 0 if ok else 1
    print(("✅ " if ok else "❌ ") + texto)


print("== Gemini ==")
if not c.gemini_api_key:
    linea(False, "GEMINI_API_KEY vacía en .env (la bandeja usará la contingencia)")
else:
    print(f"Modelo: {c.gemini_modelo} · clave cargada ({len(c.gemini_api_key)} caracteres, no se muestra)")
    datos = {"nombre": "Cliente de prueba", "segmento": "Taller", "canal": "WhatsApp", "sku": "EL-402",
             "producto": "Alternador", "marca": "Voltara", "compatibilidad": "Chevrolet Sail 1.4 (2013–2019)",
             "requiere_confirmacion": 0, "cantidad": 3, "disponible": 0, "reposicion_dias": 5,
             "vehiculo": "Sail 2016", "comentario": "Lo necesito urgente, el carro está varado. ¿Cuánto vale?"}
    try:
        r = ia._llamar_gemini(PROMPT_V1, ia.construir_expediente(datos))
        urg = str(r.get("urgencia", "")).lower()
        linea(urg in ia.URGENCIAS, f"Respondió JSON · urgencia = {urg!r}")
        borrador, alertas = ia.filtrar_borrador(str(r.get("borrador", "")))
        linea(len(borrador) >= 20, f"Borrador ({len(borrador)} caracteres): {borrador[:160]}…")
        if alertas:
            print("   (El filtro anti-precios quitó contenido: " + "; ".join(alertas) + ")")
    except httpx.HTTPStatusError as exc:
        codigo = exc.response.status_code
        pista = {400: "clave inválida o petición rechazada", 403: "clave sin permiso para la API de Gemini",
                 404: f"el modelo {c.gemini_modelo!r} no existe; cambie GEMINI_MODELO",
                 429: "cuota agotada (el plan gratis tiene límite por minuto y por día; vea https://ai.dev/rate-limit)"}.get(codigo, "")
        linea(False, f"Gemini respondió HTTP {codigo} {pista}")
    except Exception as exc:
        linea(False, f"Gemini falló: {type(exc).__name__}: {str(exc)[:200]}")

print("\n== Make ==")
if not c.make_webhook_url:
    linea(False, "MAKE_WEBHOOK_URL vacía en .env (eventos y correo en contingencia)")
else:
    if not c.make_webhook_url.startswith("https://"):
        linea(False, "MAKE_WEBHOOK_URL debe empezar por https://")
    try:
        r = httpx.post(c.make_webhook_url, timeout=c.make_timeout,
                       json={"evento": "prueba_conexion", "origen": "carsystem-api",
                             "mensaje": "Prueba de conexión desde scripts/probar_integraciones.py"})
        linea(r.is_success, f"Webhook respondió HTTP {r.status_code} {r.text[:60]!r}")
    except Exception as exc:
        linea(False, f"Make falló: {type(exc).__name__}: {str(exc)[:200]}")
    print(f"Correo de cotizaciones: modo {c.modo_correo!r}"
          + (" (la API manda el evento enviar_correo y Make lo envía)" if c.modo_correo == "make" else ""))

print(f"\nResultado: {'todo en orden' if fallas == 0 else f'{fallas} punto(s) por revisar'}")
sys.exit(1 if fallas else 0)
