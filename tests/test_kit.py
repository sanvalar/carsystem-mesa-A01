"""Integración con el kit de seguridad del equipo (Mesa B-05)."""
import sqlite3

from app import config as cfg
from app.carga import inicializar
from app.security import verificar_password
from tests.conftest import solicitud


def test_usuarios_de_prueba_por_rol(cliente):
    conn = sqlite3.connect(cfg.config.database_path)
    filas = dict(conn.execute("SELECT usuario, rol FROM usuarios").fetchall())
    conn.close()
    assert filas == {"gerencia.prueba@carsystem.test": "gerencia", "asesor.prueba@carsystem.test": "asesor",
                     "cliente.prueba@carsystem.test": "cliente"}


def test_hash_del_kit_es_compatible():
    # Formato de seguridad/seguridad.py: "sal_hex:derivada_hex" con 600 000 iteraciones.
    import hashlib, secrets
    sal = secrets.token_bytes(16)
    h = f"{sal.hex()}:{hashlib.pbkdf2_hmac('sha256', b'ClaveDelKit2026', sal, 600_000).hex()}"
    assert verificar_password("ClaveDelKit2026", h) and not verificar_password("otra", h)


def test_cliente_ve_solo_sus_cotizaciones(cliente, cliente_rol, asesor):
    vacio = cliente.get("/api/mis-cotizaciones", headers=cliente_rol).json()
    assert vacio["cotizaciones"] == []
    cliente.post("/api/solicitudes", json=solicitud(email="cliente.prueba@carsystem.test", sku="FI-602"))
    cliente.post("/api/solicitudes", json=solicitud(email="otro@prueba.co", sku="FR-101"))
    r = cliente.get("/api/mis-cotizaciones", headers=cliente_rol).json()
    assert [c["sku"] for c in r["cotizaciones"]] == ["FI-602"]
    assert cliente.get("/api/bandeja", headers=cliente_rol).status_code == 403   # el cliente no ve la bandeja
    assert cliente.get("/api/mis-cotizaciones", headers=asesor).status_code == 403
    assert cliente.post("/api/mis-datos/revocar-seguimiento", headers=cliente_rol).json()["revocado"] is True


def test_powerbi_con_token_y_ruta_del_kit(cliente):
    assert cliente.get("/reportes/inventario").status_code == 401
    r = cliente.get("/reportes/inventario", headers={"X-PowerBI-Token": "clave-powerbi-prueba"})
    assert r.status_code == 200 and sum(f["stock_registrado_hoja"] for f in r.json()) == 284
    assert cliente.post("/reportes/inventario", headers={"X-PowerBI-Token": "clave-powerbi-prueba"}).status_code == 405


def test_auditoria_guarda_campo_antes_y_despues(cliente, gerencia):
    cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 135000}, headers=gerencia)
    a = cliente.get("/api/auditoria?accion=precio_cambiado", headers=gerencia).json()[0]
    assert (a["usuario"], a["campo"], a["valor_anterior"], a["valor_nuevo"]) == (
        "gerencia.prueba@carsystem.test", "precio_cop", "128000", "135000")


def test_base_de_practica_se_aparta_y_no_se_borra(tmp_path, monkeypatch):
    practica = tmp_path / "carsystem.db"
    c = sqlite3.connect(practica)
    c.execute("CREATE TABLE inventario (sku TEXT)")
    c.commit(); c.close()
    monkeypatch.setattr(cfg.config, "database_path", practica)
    monkeypatch.setattr(cfg.config, "respaldos_dir", tmp_path / "respaldos")
    inicializar(mostrar=False)
    apartadas = list((tmp_path / "respaldos").glob("practica_antes_del_mvp_*.db"))
    assert len(apartadas) == 1
    assert {r[0] for r in sqlite3.connect(apartadas[0]).execute("SELECT name FROM sqlite_master")} == {"inventario"}
    assert sqlite3.connect(practica).execute("SELECT COUNT(*) FROM productos").fetchone()[0] == 12
