"""Pruebas de precio que la API debe pasar (casos del frente E-Commerce, con margen 25 % y oferta 5 % del 1 al 12 dic).

Reglas: un solo descuento por cotización (el mayor entre segmento/volumen y oferta), redondeo hacia arriba
a $100, piso de margen en toda regla y oferta, y la oferta solo con cobertura suficiente.
"""
from datetime import datetime

import pytest

from app.services.precios import calcular_cotizacion, precio_piso, validar_nuevo_precio
from app.services.segmentos import REGLAS_INICIALES

PARAMS = {
    "margen_minimo": 0.25, "vigencia_horas": 48,
    "oferta_nombre": "Oferta de inauguración", "oferta_pct": 0.05, "oferta_inicio": "2026-12-01",
    "oferta_fin": "2026-12-12",
}
FUERA_OFERTA = datetime(2026, 11, 20, 10, 0, 0)
EN_OFERTA = datetime(2026, 12, 5, 10, 0, 0)
CLAVES = ("segmento", "descuento_base", "descuento_volumen", "umbral_volumen", "sla_respuesta_min", "prioridad",
          "canal_principal", "mensaje")
REGLA = {r[0]: dict(zip(CLAVES, r)) for r in REGLAS_INICIALES}


def cotizar(segmento, precio, costo, cantidad, momento, apto=True):
    return calcular_cotizacion(precio_lista=precio, costo=costo, cantidad=cantidad, regla=REGLA[segmento],
                               parametros=PARAMS, momento=momento, apto_promocion=apto)


def test_1_particular_de_una_compra_paga_lista():
    r = cotizar("particular_una_compra", 59000, 34000, 1, FUERA_OFERTA)  # filtro de aire FI-601
    assert r["precio_unitario"] == 59000 and r["total"] == 59000 and r["reglas"] == []
    assert r["vigencia_hasta"] == datetime(2026, 11, 22, 10, 0, 0) and r["sla_respuesta_min"] == 60


def test_2_precio_por_segmento_y_por_volumen():
    base = cotizar("taller_credito_recurrente", 59000, 34000, 1, FUERA_OFERTA)
    assert base["precio_unitario"] == 57300  # 59.000 − 3 % = 57.230 → hacia arriba 57.300
    assert base["reglas"][0]["regla"] == "segmento" and base["sla_respuesta_min"] == 30
    vol = cotizar("taller_credito_recurrente", 59000, 34000, 3, FUERA_OFERTA)
    assert vol["precio_unitario"] == 54300 and vol["total"] == 162900  # 8 % por volumen = 54.280 → 54.300
    assert vol["reglas"][0]["regla"] == "volumen_segmento"
    assert cotizar("taller_contado", 59000, 34000, 3, FUERA_OFERTA)["precio_unitario"] == 56100  # 5 %
    assert cotizar("particular_una_compra", 59000, 34000, 10, FUERA_OFERTA)["precio_unitario"] == 59000  # sin volumen


def test_3_descuentos_no_se_acumulan_gana_el_mayor():
    r = cotizar("taller_credito_recurrente", 59000, 34000, 3, EN_OFERTA)
    assert r["precio_unitario"] == 54300  # 8 % de volumen (no 8 % + 5 %)
    assert [x["regla"] for x in r["reglas"]] == ["volumen_segmento"]
    o = cotizar("particular_una_compra", 59000, 34000, 1, EN_OFERTA)
    assert o["precio_unitario"] == 56100 and o["reglas"][0]["regla"] == "oferta"  # 5 % de oferta → 56.050 → 56.100


def test_4_piso_de_margen_nunca_se_rompe():
    # Alternador EL-402: lista 690.000, costo 497.000 → piso 662.700; 8 % de volumen bajaría a 634.800.
    r = cotizar("taller_credito_recurrente", 690000, 497000, 3, EN_OFERTA)
    assert r["precio_unitario"] == precio_piso(497000, 0.25) == 662700
    assert r["margen_pct"] >= 25 and "piso_margen" in [x["regla"] for x in r["reglas"]]


def test_5_oferta_vigente_limita_la_vigencia_y_vencida_no_aplica():
    ultimo_dia = cotizar("particular_una_compra", 59000, 34000, 1, datetime(2026, 12, 12, 9, 0, 0))
    assert ultimo_dia["precio_unitario"] == 56100
    assert ultimo_dia["vigencia_hasta"] == datetime(2026, 12, 12, 23, 59, 59)
    vencida = cotizar("particular_una_compra", 59000, 34000, 1, datetime(2026, 12, 13, 8, 0, 0))
    assert vencida["precio_unitario"] == 59000 and vencida["reglas"] == []


def test_6_oferta_no_aplica_sin_cobertura():
    # Batería EL-401: 7 unidades, 20 vendidas en 92 días → 32 días de cobertura < 2 × (10 + 7) = 34.
    r = cotizar("particular_una_compra", 385000, 277000, 1, EN_OFERTA, apto=False)
    assert r["precio_unitario"] == 385000 and r["reglas"] == []
    assert any("cobertura" in a for a in r["avisos"])


@pytest.mark.parametrize("sku,precio,costo", [
    ("FR-101", 128000, 82000), ("FR-102", 198000, 127000), ("MO-201", 42000, 28000), ("MO-202", 420000, 281000),
    ("SU-301", 286000, 180000), ("SU-302", 98000, 62000), ("EL-401", 385000, 277000), ("EL-402", 690000, 497000),
    ("RE-501", 475000, 314000), ("RE-502", 76000, 50000), ("FI-601", 59000, 34000), ("FI-602", 67000, 39000),
])
def test_7_ninguna_referencia_queda_bajo_margen_con_todas_las_reglas(sku, precio, costo):
    for segmento in REGLA:
        r = cotizar(segmento, precio, costo, 50, EN_OFERTA)
        assert precio_piso(costo, 0.25) <= r["precio_unitario"] <= precio and r["precio_unitario"] % 100 == 0


def test_8_validacion_de_nuevo_precio():
    with pytest.raises(ValueError):
        validar_nuevo_precio(500000, 497000, 0.25)
    validar_nuevo_precio(700000, 497000, 0.25)


def test_9_segmento_comercial_de_cada_cliente(cliente, gerencia):
    """Los 4 segmentos del caso y su valor (cifras de los CSV, jul–sep 2026)."""
    r = cliente.get("/api/analitica/segmentos", headers=gerencia).json()
    valor = {v["segmento"]: v for v in r["valor"]}
    assert (valor["taller_credito_recurrente"]["clientes"], valor["taller_credito_recurrente"]["ventas_cop"]) == (4, 11471000)
    assert (valor["particular_recurrente"]["clientes"], valor["particular_recurrente"]["ventas_cop"]) == (4, 10914000)
    assert (valor["taller_contado"]["clientes"], valor["taller_contado"]["ventas_cop"]) == (2, 4894000)
    assert (valor["particular_una_compra"]["clientes"], valor["particular_una_compra"]["ventas_cop"]) == (2, 236000)
    assert sum(v["ventas_cop"] for v in valor.values()) == 27515000
    assert sum(v["clientes_sin_autorizacion"] for v in valor.values()) == 4  # C002, C006, C009 y C012
    assert len(r["reglas"]) == 4


def test_10_la_api_cotiza_con_el_segmento_del_cliente(cliente):
    """Un taller nuevo del MVP entra como «taller de contado»: 5 % por volumen desde 3 unidades."""
    r = cliente.post("/api/solicitudes", json={
        "nombre": "Taller Nuevo", "tipo_cliente": "Taller", "email": "taller.nuevo@example.com", "canal_origen": "WhatsApp",
        "sku": "FI-601", "cantidad": 3, "acepta_ley_1581": True}).json()
    assert r["segmento"] == "taller_contado" and r["sla_respuesta_min"] == 60
    assert r["precio_lista"] == 59000 and r["precio_unitario"] in (56100,)  # 5 % (volumen u oferta: el mayor)


def test_api_solo_gerencia_cambia_precios(cliente, asesor, gerencia):
    assert cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 130000}, headers=asesor).status_code == 403
    assert cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 90000}, headers=gerencia).status_code == 422
    r = cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 130000}, headers=gerencia)
    assert r.status_code == 200 and r.json()["precio_anterior"] == 128000
    aud = cliente.get("/api/auditoria?accion=precio_cambiado", headers=gerencia).json()
    assert aud and aud[0]["usuario"] == "gerencia.prueba@carsystem.test" and aud[0]["fecha"]
