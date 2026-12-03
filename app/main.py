"""Punto de entrada de la API. Sirve también la interfaz web (app/static)."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app import config as cfg
from app.routers import admin, analitica, asesor, auth, cliente, publico
from app.security import ip_cliente, limitador
from app.services.seguimientos import bucle_seguimientos

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("carsystem")
ESTATICOS = cfg.RAIZ / "app" / "static"


@asynccontextmanager
async def ciclo_vida(app: FastAPI):
    if not cfg.config.jwt_secret or len(cfg.config.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET falta o es corto (mínimo 32 caracteres). Revise el archivo .env.")
    if not cfg.config.database_path.exists():
        raise RuntimeError("La base no existe. Ejecute primero: python scripts/cargar_csv.py")
    from app.db import conectar
    from app.services.segmentos import asegurar_esquema
    con = conectar()
    try:
        agregado = asegurar_esquema(con)  # bases creadas antes de las reglas por segmento
        if agregado:
            log.info("Migración aplicada: %s", ", ".join(agregado))
    finally:
        con.close()
    parar = asyncio.Event()
    tarea = asyncio.create_task(bucle_seguimientos(parar)) if cfg.config.seguimiento_activo else None
    log.info("Carsystem API %s · correo=%s · gemini=%s · make=%s", __version__, cfg.config.modo_correo,
             "sí" if cfg.config.gemini_api_key else "contingencia", "sí" if cfg.config.make_webhook_url else "contingencia")
    yield
    parar.set()
    if tarea:
        await tarea


app = FastAPI(
    title="Carsystem MVP · API de cotización rápida",
    version=__version__,
    description="API núcleo: catálogo, solicitudes con Ley 1581, respuesta automática, bandeja con Gemini, "
                "cierre con motivo, tablero, seguimiento vía Make y endpoints de solo lectura para Power BI.",
    lifespan=ciclo_vida,
)

if cfg.config.cors_origenes:
    app.add_middleware(CORSMiddleware, allow_origins=cfg.config.cors_origenes, allow_methods=["GET", "POST", "PUT", "PATCH"],
                       allow_headers=["Authorization", "Content-Type", "X-API-Key"])

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@app.middleware("http")
async def seguridad_http(request: Request, call_next):
    # Límite general por IP (los endpoints sensibles tienen límites propios más estrictos).
    if request.url.path.startswith(("/api/", "/reportes/")) and not limitador.permitir(
            ip_cliente(request), "general", cfg.config.limite_general_min):
        return JSONResponse({"detail": "Demasiadas peticiones."}, status_code=429, headers={"Retry-After": "60"})
    if cfg.config.forzar_https and request.headers.get("x-forwarded-proto", request.url.scheme) == "http":
        return RedirectResponse(str(request.url.replace(scheme="https")), status_code=308)
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        respuesta.headers["Content-Security-Policy"] = CSP
    if request.url.path.startswith(("/api/", "/reportes/")):
        respuesta.headers["Cache-Control"] = "no-store"
    elif request.url.path.startswith("/static/") or request.url.path in ("/", "/login", "/panel", "/mis-cotizaciones"):
        # El navegador revalida siempre (304 si no cambió): nunca mezcla una página nueva con estilos viejos.
        respuesta.headers["Cache-Control"] = "no-cache"
    if cfg.config.forzar_https:
        respuesta.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return respuesta


@app.exception_handler(RequestValidationError)
async def error_validacion(request: Request, exc: RequestValidationError):
    errores = [{"campo": ".".join(str(x) for x in e["loc"][1:]), "mensaje": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": "Datos inválidos.", "errores": errores}, status_code=422)


@app.exception_handler(Exception)
async def error_general(request: Request, exc: Exception):
    log.exception("Error no controlado en %s", request.url.path)
    return JSONResponse({"detail": "Error interno. El incidente quedó registrado."}, status_code=500)


app.include_router(publico.router)
app.include_router(auth.router)
app.include_router(asesor.router)
app.include_router(admin.router)
app.include_router(analitica.router)
app.include_router(cliente.router)
app.include_router(analitica.reportes)

app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(ESTATICOS / "index.html")


@app.get("/panel", include_in_schema=False)
def panel():
    return FileResponse(ESTATICOS / "panel.html")


@app.get("/mis-cotizaciones", include_in_schema=False)
def pantalla_cliente():
    return FileResponse(ESTATICOS / "cliente.html")


@app.get("/login", include_in_schema=False)
def pantalla_login():
    return FileResponse(ESTATICOS / "login.html")
