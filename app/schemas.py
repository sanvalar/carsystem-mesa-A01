"""Modelos Pydantic: validación de todas las entradas (control 3)."""
from __future__ import annotations

import re
from typing import Literal

import email_validator
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# Los usuarios de prueba del equipo usan el dominio reservado .test (cliente.prueba@carsystem.test).
# email-validator lo rechaza por defecto; se permite para poder cotizar con ese correo.
if "test" in email_validator.SPECIAL_USE_DOMAIN_NAMES:
    email_validator.SPECIAL_USE_DOMAIN_NAMES.remove("test")

Canal = Literal["WhatsApp", "Teléfono", "Mostrador", "Instagram", "Facebook", "Correo", "Google", "Web", "Referido", "Otro"]
TipoCliente = Literal["Taller", "Particular"]
SKU_RE = re.compile(r"^[A-Z]{2}-\d{3}$")
CODIGO_RE = re.compile(r"^[A-Z0-9-]{3,20}$")


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SolicitudEntrada(Estricto):
    nombre: str = Field(min_length=2, max_length=120)
    tipo_cliente: TipoCliente
    email: EmailStr
    telefono: str | None = Field(default=None, max_length=30)
    canal_origen: Canal
    sku: str
    cantidad: int = Field(ge=1, le=50)
    vehiculo: str | None = Field(default=None, max_length=120)
    comentario: str | None = Field(default=None, max_length=500)
    codigo_campana: str | None = Field(default=None, max_length=20)
    acepta_ley_1581: bool
    acepta_seguimiento: bool = False

    @field_validator("sku")
    @classmethod
    def _sku(cls, v: str) -> str:
        v = v.upper()
        if not SKU_RE.match(v):
            raise ValueError("SKU con formato inválido (ej. FR-101)")
        return v

    @field_validator("telefono")
    @classmethod
    def _tel(cls, v: str | None) -> str | None:
        if v and not re.fullmatch(r"[+\d\s()-]{7,30}", v):
            raise ValueError("Teléfono inválido")
        return v or None

    @field_validator("codigo_campana")
    @classmethod
    def _codigo(cls, v: str | None) -> str | None:
        if not v:
            return None
        v = v.upper()
        if not CODIGO_RE.match(v):
            raise ValueError("Código de campaña inválido")
        return v

    @field_validator("nombre")
    @classmethod
    def _nombre(cls, v: str) -> str:
        if re.search(r"[<>{}]", v):
            raise ValueError("El nombre contiene caracteres no permitidos")
        return v


USUARIO_RE = r"^[a-zA-Z0-9_.+@-]+$"  # nombre de usuario o correo


class LoginEntrada(Estricto):
    usuario: str = Field(min_length=3, max_length=80, pattern=USUARIO_RE)
    password: str = Field(min_length=1, max_length=128)


class BorradorEntrada(Estricto):
    borrador: str = Field(min_length=10, max_length=2000)


class CierreEntrada(Estricto):
    resultado: Literal["Ganada", "Perdida"]
    motivo: str = Field(min_length=3, max_length=60)
    detalle: str | None = Field(default=None, max_length=500)


class PrecioEntrada(Estricto):
    precio_cop: int = Field(gt=0, le=100_000_000)


class EntradaInventario(Estricto):
    cantidad: int = Field(ge=1, le=10_000)
    nota: str = Field(min_length=3, max_length=200)


class AjusteInventario(Estricto):
    stock_disponible: int = Field(ge=0, le=10_000)
    nota: str = Field(min_length=3, max_length=200)


class ParametroEntrada(Estricto):
    valor: str = Field(min_length=1, max_length=100)


class UsuarioEntrada(Estricto):
    usuario: str = Field(min_length=3, max_length=80, pattern=USUARIO_RE)
    nombre: str = Field(min_length=2, max_length=80)
    rol: Literal["cliente", "asesor", "gerencia"]
    password: str = Field(min_length=10, max_length=128)


class UsuarioCambio(Estricto):
    activo: bool | None = None
    rol: Literal["cliente", "asesor", "gerencia"] | None = None
    password: str | None = Field(default=None, min_length=10, max_length=128)


class CodigoCampanaEntrada(Estricto):
    codigo: str = Field(pattern=r"^[A-Z0-9-]{3,20}$")
    campana_id: str | None = Field(default=None, pattern=r"^CMP-\d{2}$")
    descripcion: str = Field(min_length=3, max_length=200)
