"""Configuración de pruebas: base temporal, claves de prueba e integraciones apagadas."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

_TMP = Path(tempfile.mkdtemp(prefix="carsystem_test_"))
os.environ.update({
    "DATABASE_PATH": str(_TMP / "test.db"),
    "RESPALDOS_DIR": str(_TMP / "respaldos"),
    "SECRET_KEY": "prueba-" + "x" * 40,
    "PASSWORD_ITERACIONES": "1000",
    "CLAVE_GERENCIA": "Gerencia2026prueba",
    "CLAVE_ASESOR": "Asesor2026prueba",
    "CLAVE_CLIENTE": "Cliente2026prueba",
    "POWERBI_TOKEN": "clave-powerbi-prueba",
    "GEMINI_API_KEY": "",
    "MAKE_WEBHOOK_URL": "",
    "SMTP_HOST": "",
    "SEGUIMIENTO_ACTIVO": "false",
    "LIMITE_LOGIN_POR_MINUTO": "1000",
    "LIMITE_PUBLICO_POR_MINUTO": "1000",
    "LIMITE_GENERAL_POR_MINUTO": "100000",
})

from app import config as cfg  # noqa: E402

cfg.recargar()

from fastapi.testclient import TestClient  # noqa: E402

from app.carga import inicializar  # noqa: E402
from app.main import app  # noqa: E402
from app.security import limitador  # noqa: E402


@pytest.fixture()
def cliente():
    inicializar(reiniciar=True, mostrar=False)
    limitador.reiniciar()
    with TestClient(app) as c:
        yield c


def _token(c, usuario, password):
    r = c.post("/api/auth/login", json={"usuario": usuario, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture()
def asesor(cliente):
    return _token(cliente, "asesor.prueba@carsystem.test", "Asesor2026prueba")


@pytest.fixture()
def gerencia(cliente):
    return _token(cliente, "gerencia.prueba@carsystem.test", "Gerencia2026prueba")


@pytest.fixture()
def cliente_rol(cliente):
    return _token(cliente, "cliente.prueba@carsystem.test", "Cliente2026prueba")


def solicitud(**cambios):
    base = {
        "nombre": "Taller Prueba", "tipo_cliente": "Taller", "email": "taller@prueba.co", "telefono": "3000000000",
        "canal_origen": "WhatsApp", "sku": "FR-101", "cantidad": 1, "acepta_ley_1581": True,
        "acepta_seguimiento": True,
    }
    base.update(cambios)
    return base
