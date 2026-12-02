"""Configuración leída de variables de entorno (.env). Ningún secreto vive en el código."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def _env(nombre: str, defecto: str = "") -> str:
    return os.getenv(nombre, defecto).strip()


def _env_alias(*nombres: str, defecto: str = "") -> str:
    """Primer valor no vacío entre varios nombres (compatibilidad con el kit de seguridad del equipo)."""
    for n in nombres:
        v = _env(n)
        if v:
            return v
    return defecto


def _env_int(nombre: str, defecto: int) -> int:
    try:
        return int(_env(nombre, str(defecto)))
    except ValueError:
        return defecto


def _env_float(nombre: str, defecto: float) -> float:
    try:
        return float(_env(nombre, str(defecto)))
    except ValueError:
        return defecto


@dataclass
class Config:
    database_path: Path = field(default_factory=lambda: RAIZ / _env("DATABASE_PATH", "carsystem.db"))
    datos_dir: Path = RAIZ / "datos"
    respaldos_dir: Path = field(default_factory=lambda: RAIZ / _env("RESPALDOS_DIR", "respaldos"))
    zona_horaria: ZoneInfo = field(default_factory=lambda: ZoneInfo(_env("ZONA_HORARIA", "America/Bogota")))

    # Seguridad
    jwt_secret: str = field(default_factory=lambda: _env_alias("SECRET_KEY", "JWT_SECRET"))
    jwt_minutos: int = field(default_factory=lambda: _env_int("JWT_MINUTOS", 60))
    password_iteraciones: int = field(default_factory=lambda: _env_int("PASSWORD_ITERACIONES", 600_000))
    limite_login_min: int = field(default_factory=lambda: _env_int("LIMITE_LOGIN_POR_MINUTO", 5))
    limite_publico_min: int = field(default_factory=lambda: _env_int("LIMITE_PUBLICO_POR_MINUTO", 10))
    limite_general_min: int = field(default_factory=lambda: _env_int("LIMITE_GENERAL_POR_MINUTO", 300))
    cors_origenes: list[str] = field(
        default_factory=lambda: [o.strip() for o in _env("CORS_ORIGENES", "").split(",") if o.strip()]
    )
    forzar_https: bool = field(default_factory=lambda: _env("FORZAR_HTTPS", "false").lower() == "true")
    powerbi_api_key: str = field(default_factory=lambda: _env_alias("POWERBI_TOKEN", "POWERBI_API_KEY"))

    # Integraciones
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"))
    gemini_modelo: str = field(default_factory=lambda: _env("GEMINI_MODELO", "gemini-3.1-flash-lite"))
    gemini_timeout: float = field(default_factory=lambda: _env_float("GEMINI_TIMEOUT_SEG", 10))
    make_webhook_url: str = field(default_factory=lambda: _env("MAKE_WEBHOOK_URL"))
    make_timeout: float = field(default_factory=lambda: _env_float("MAKE_TIMEOUT_SEG", 6))
    smtp_host: str = field(default_factory=lambda: _env("SMTP_HOST"))
    smtp_puerto: int = field(default_factory=lambda: _env_int("SMTP_PUERTO", 587))
    smtp_usuario: str = field(default_factory=lambda: _env("SMTP_USUARIO"))
    smtp_password: str = field(default_factory=lambda: _env("SMTP_PASSWORD"))
    smtp_remitente: str = field(default_factory=lambda: _env("SMTP_REMITENTE", "Carsystem <no-responder@carsystem.local>"))
    smtp_tls: bool = field(default_factory=lambda: _env("SMTP_TLS", "true").lower() == "true")
    # En Render, RENDER_EXTERNAL_URL trae la URL https del servicio (enlaces de baja y posventa).
    url_publica: str = field(default_factory=lambda: _env_alias(
        "URL_PUBLICA", "RENDER_EXTERNAL_URL", defecto="http://127.0.0.1:8000").rstrip("/"))

    # Relacionamiento
    seguimiento_minutos: float = field(default_factory=lambda: _env_float("SEGUIMIENTO_MINUTOS", 1440))
    posventa_minutos: float = field(default_factory=lambda: _env_float("POSVENTA_MINUTOS", 4320))
    seguimiento_intervalo_seg: float = field(default_factory=lambda: _env_float("SEGUIMIENTO_INTERVALO_SEG", 30))
    seguimiento_activo: bool = field(default_factory=lambda: _env("SEGUIMIENTO_ACTIVO", "true").lower() == "true")

    @property
    def modo_correo(self) -> str:
        if self.smtp_host:
            return "smtp"
        if self.make_webhook_url:
            return "make"
        return "contingencia"


config = Config()


def recargar() -> Config:
    """Vuelve a leer el entorno (usado por las pruebas)."""
    global config
    config = Config()
    return config
