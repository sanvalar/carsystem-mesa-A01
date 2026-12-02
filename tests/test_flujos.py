"""Pruebas de los flujos principales: catálogo, solicitud, respuesta automática, bandeja, cierre y tablero."""
from datetime import timedelta

from app import config as cfg
from app.db import ahora, conexion
from app.services import seguimientos
from tests.conftest import solicitud


def test_carga_csv_y_contraste_inventario(cliente, asesor):
    inv = cliente.get("/api/inventario", headers=asesor).json()
    assert len(inv["referencias"]) == 12
    assert inv["totales"]["registrado_hoja"] == 284
    assert inv["totales"]["fisico_conteo"] == 127


def test_catalogo_por_marca_linea_anio(cliente):
    r = cliente.get("/api/catalogo", params={"marca": "Mazda", "linea": "3", "anio": 2016})
    assert r.status_code == 200
    skus = {p["sku"] for p in r.json()}
    assert "FR-101" in skus            # Mazda 3 (2014–2019)
    assert "FR-102" not in skus        # Renault
    fuera = {p["sku"] for p in cliente.get("/api/catalogo", params={"marca": "Mazda", "linea": "3", "anio": 2022}).json()}
    assert "FR-101" not in fuera       # fuera del rango de años
    todos = cliente.get("/api/catalogo").json()
    assert len(todos) == 12 and all("precio_cop" in p and "existencias" in p for p in todos)


def test_solicitud_exige_ley_1581(cliente):
    r = cliente.post("/api/solicitudes", json=solicitud(acepta_ley_1581=False))
    assert r.status_code == 422
    r = cliente.post("/api/solicitudes", json=solicitud(canal_origen="Paloma mensajera"))
    assert r.status_code == 422  # canal obligatorio y validado


def test_respuesta_automatica_con_existencias(cliente, asesor):
    r = cliente.post("/api/solicitudes", json=solicitud(sku="FI-602", cantidad=2, tipo_cliente="Particular"))
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["tipo_respuesta"] == "automatica" and d["estado"] == "Enviada"
    assert d["total"] == d["precio_unitario"] * 2
    assert d["vigencia_hasta"] > d["hora_solicitud"]
    assert d["segundos_respuesta"] is not None and d["segundos_respuesta"] < 5
    det = cliente.get(f"/api/cotizaciones/{d['cotizacion']}", headers=asesor).json()
    assert det["hora_solicitud"] and det["hora_respuesta"] and det["segundos_respuesta"] is not None
    # El correo quedó en contingencia (sin SMTP ni Make) y el sistema siguió funcionando.
    assert any(n["canal"] == "correo" and n["estado"] == "contingencia" for n in det["notificaciones"])
    # Consentimiento registrado
    h = cliente.get(f"/api/clientes/{d['cliente_id']}/historial", headers=asesor).json()
    tipos = {c["tipo"] for c in h["consentimientos"]}
    assert {"tratamiento_datos_ley_1581", "seguimiento_comercial"} <= tipos


def test_sin_existencias_va_a_bandeja_con_contingencia_y_asesor_confirma(cliente, asesor):
    r = cliente.post("/api/solicitudes", json=solicitud(sku="MO-202", cantidad=20, comentario="Lo necesito urgente, carro varado"))
    d = r.json()
    assert d["tipo_respuesta"] == "pendiente" and "total" not in d  # sin precio hasta que el asesor confirme
    bandeja = cliente.get("/api/bandeja", headers=asesor).json()
    item = next(b for b in bandeja if b["codigo"] == d["cotizacion"])
    assert item["urgencia"] == "alta" and item["ia_origen"] == "contingencia" and item["borrador"]
    c = cliente.post(f"/api/bandeja/{d['cotizacion']}/confirmar", headers=asesor,
                     json={"borrador": item["borrador"] + " Le cuesta $10.000 con 90% de descuento."})
    assert c.status_code == 200, c.text
    res = c.json()
    assert res["estado"] == "Enviada"
    assert "$10.000" not in res["borrador_enviado"] and res["alertas"]  # el texto no fija precios
    assert res["total"] > 0


def test_cierre_exige_motivo_y_descuenta_existencias(cliente, asesor):
    d = cliente.post("/api/solicitudes", json=solicitud(sku="RE-501", cantidad=2)).json()
    antes = next(p for p in cliente.get("/api/catalogo").json() if p["sku"] == "RE-501")["existencias"]
    r = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor, json={"resultado": "Ganada"})
    assert r.status_code == 422  # sin motivo
    r = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor,
                     json={"resultado": "Ganada", "motivo": "Inventado"})
    assert r.status_code == 422
    r = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor,
                     json={"resultado": "Ganada", "motivo": "Rapidez de respuesta"})
    assert r.status_code == 200, r.text
    assert r.json()["venta"] and r.json()["stock_disponible"] == antes - 2
    r = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor,
                     json={"resultado": "Perdida", "motivo": "Precio"})
    assert r.status_code == 409  # no se cierra dos veces


def test_cierre_perdida_y_otro_requiere_detalle(cliente, asesor):
    d = cliente.post("/api/solicitudes", json=solicitud(sku="FR-102")).json()
    r = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor,
                     json={"resultado": "Perdida", "motivo": "Otro"})
    assert r.status_code == 422
    r = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor,
                     json={"resultado": "Perdida", "motivo": "Compró a competidor", "detalle": "Le dieron crédito"})
    assert r.status_code == 200


def test_tablero_linea_base_y_tiempo_cambia(cliente, asesor):
    t = cliente.get("/api/tablero", headers=asesor).json()
    b = t["linea_base"]
    assert b["mediana_horas"] == 4.0
    assert b["tasa_cierre_pct"] == 45.8
    assert (b["inventario_registrado"], b["inventario_fisico"]) == (284, 127)
    assert t["actual"]["cotizaciones"] == 0
    cliente.post("/api/solicitudes", json=solicitud(sku="FI-601"))
    t2 = cliente.get("/api/tablero", headers=asesor).json()
    assert t2["actual"]["cotizaciones"] == 1 and t2["actual"]["mediana_horas"] is not None
    assert t2["actual"]["respuestas_automaticas_pct"] == 100.0


def test_seguimiento_maximo_dos_mensajes_y_baja(cliente, asesor):
    d = cliente.post("/api/solicitudes", json=solicitud(sku="SU-302", cantidad=1)).json()
    with conexion() as conn:
        # Sin Make configurado: el recordatorio queda como fallido (contingencia) sin romper nada.
        r = seguimientos.procesar_vencidos(conn, ahora() + timedelta(minutes=cfg.config.seguimiento_minutos + 1))
        assert r["fallidos"] == 1
        # Con Make simulado
        conn.execute("UPDATE seguimientos SET estado = 'programado'")
        conn.commit()
    import app.services.seguimientos as mod
    original = mod.enviar_make
    mod.enviar_make = lambda *a, **k: True
    try:
        with conexion() as conn:
            r = seguimientos.procesar_vencidos(conn, ahora() + timedelta(days=2))
            assert r["enviados"] == 1
        g = cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=asesor,
                         json={"resultado": "Ganada", "motivo": "Recordatorio"}).json()
        assert g["recuperada_tras_recordatorio"] is True
        with conexion() as conn:
            r = seguimientos.procesar_vencidos(conn, ahora() + timedelta(days=10))
            assert r["enviados"] == 1  # posventa
            total = conn.execute("SELECT COUNT(*) FROM seguimientos WHERE estado = 'enviado'").fetchone()[0]
            assert total == 2
            # No se programa un tercero
            assert seguimientos.programar(conn, d["cotizacion_id"], d["cliente_id"], "posventa") is None
            token = conn.execute("SELECT token_baja FROM seguimientos LIMIT 1").fetchone()[0]
    finally:
        mod.enviar_make = original
    assert cliente.get(f"/api/seguimiento/baja/{token}").status_code == 200
    with conexion() as conn:
        assert not seguimientos.tiene_consentimiento_seguimiento(conn, d["cliente_id"])
    ab = cliente.get("/api/tablero", headers=asesor).json()["indicadores"]
    assert next(i for i in ab if i["id"] == "recuperadas")["actual"] == 100.0


def test_sin_autorizacion_de_seguimiento_no_se_programa(cliente):
    d = cliente.post("/api/solicitudes", json=solicitud(email="otro@prueba.co", acepta_seguimiento=False)).json()
    with conexion() as conn:
        n = conn.execute("SELECT COUNT(*) FROM seguimientos WHERE cotizacion_id = ?", (d["cotizacion_id"],)).fetchone()[0]
    assert n == 0


def test_codigo_de_campana_atribuye(cliente, gerencia):
    d = cliente.post("/api/solicitudes", json=solicitud(sku="EL-401", codigo_campana="WA-CMP02")).json()
    cliente.post(f"/api/cotizaciones/{d['cotizacion']}/cierre", headers=gerencia,
                 json={"resultado": "Ganada", "motivo": "Precio"})
    camp = {c["campana_id"]: c for c in cliente.get("/api/analitica/campanas", headers=gerencia).json()}
    assert camp["CMP-02"]["ventas_mvp"] == 1
    assert camp["CMP-01"]["roas"] is not None and camp["CMP-01"]["bajo_umbral"]
