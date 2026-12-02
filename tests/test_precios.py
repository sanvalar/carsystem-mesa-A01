"""Cinco (y más) pruebas de precio que la API debe pasar. Ninguna regla rompe el margen mínimo."""
from datetime import datetime

import pytest

from app.services.precios import calcular_cotizacion, precio_piso, validar_nuevo_precio

PARAMS = {
    "margen_minimo": 0.25, "vigencia_horas": 48, "umbral_volumen_taller": 3, "descuento_volumen_taller": 0.05,
    "oferta_nombre": "Oferta de inauguración", "oferta_pct": 0.05, "oferta_inicio": "2026-12-01",
    "oferta_fin": "2026-12-12",
}
FUERA_OFERTA = datetime(2026, 11, 20, 10, 0, 0)
EN_OFERTA = datetime(2026, 12, 5, 10, 0, 0)


def test_1_particular_una_unidad_paga_lista():
    r = calcular_cotizacion(precio_lista=128000, costo=82000, cantidad=1, segmento="Particular",
                            parametros=PARAMS, momento=FUERA_OFERTA)
    assert r["precio_unitario"] == 128000 and r["total"] == 128000 and r["reglas"] == []
    assert r["vigencia_hasta"] == datetime(2026, 11, 22, 10, 0, 0)


def test_2_taller_por_volumen_recibe_descuento():
    r = calcular_cotizacion(precio_lista=128000, costo=82000, cantidad=3, segmento="Taller",
                            parametros=PARAMS, momento=FUERA_OFERTA)
    assert r["precio_unitario"] == 121600 and r["total"] == 364800
    assert [x["regla"] for x in r["reglas"]] == ["volumen_taller"]


def test_3_piso_de_margen_nunca_se_rompe():
    # Alternador EL-402: lista 690.000, costo 497.000 → piso 662.700. Volumen + oferta (10 %) bajaría a 621.000.
    r = calcular_cotizacion(precio_lista=690000, costo=497000, cantidad=3, segmento="Taller",
                            parametros=PARAMS, momento=EN_OFERTA)
    assert r["precio_unitario"] == precio_piso(497000, 0.25) == 662700
    assert r["margen_pct"] >= 25
    assert "piso_margen" in [x["regla"] for x in r["reglas"]]


def test_4_oferta_vigente_aplica_y_limita_vigencia():
    momento = datetime(2026, 12, 12, 9, 0, 0)  # último día de la oferta
    r = calcular_cotizacion(precio_lista=59000, costo=34000, cantidad=1, segmento="Particular",
                            parametros=PARAMS, momento=momento)
    assert r["precio_unitario"] == 56000  # 59.000 × 0,95 = 56.050 → 56.000
    assert r["vigencia_hasta"] == datetime(2026, 12, 12, 23, 59, 59)


def test_5_oferta_fuera_de_fecha_no_aplica():
    r = calcular_cotizacion(precio_lista=59000, costo=34000, cantidad=1, segmento="Particular",
                            parametros=PARAMS, momento=datetime(2026, 12, 13, 8, 0, 0))
    assert r["precio_unitario"] == 59000


def test_6_particular_no_recibe_descuento_de_taller():
    r = calcular_cotizacion(precio_lista=128000, costo=82000, cantidad=10, segmento="Particular",
                            parametros=PARAMS, momento=FUERA_OFERTA)
    assert r["precio_unitario"] == 128000


@pytest.mark.parametrize("sku,precio,costo", [
    ("FR-101", 128000, 82000), ("FR-102", 198000, 127000), ("MO-201", 42000, 28000), ("MO-202", 420000, 281000),
    ("SU-301", 286000, 180000), ("SU-302", 98000, 62000), ("EL-401", 385000, 277000), ("EL-402", 690000, 497000),
    ("RE-501", 475000, 314000), ("RE-502", 76000, 50000), ("FI-601", 59000, 34000), ("FI-602", 67000, 39000),
])
def test_7_ninguna_referencia_queda_bajo_margen_con_todas_las_reglas(sku, precio, costo):
    r = calcular_cotizacion(precio_lista=precio, costo=costo, cantidad=50, segmento="Taller",
                            parametros=PARAMS, momento=EN_OFERTA)
    assert r["precio_unitario"] >= precio_piso(costo, 0.25)


def test_8_validacion_de_nuevo_precio():
    with pytest.raises(ValueError):
        validar_nuevo_precio(500000, 497000, 0.25)
    validar_nuevo_precio(700000, 497000, 0.25)


def test_api_solo_gerencia_cambia_precios(cliente, asesor, gerencia):
    assert cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 130000}, headers=asesor).status_code == 403
    assert cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 90000}, headers=gerencia).status_code == 422
    r = cliente.put("/api/productos/FR-101/precio", json={"precio_cop": 130000}, headers=gerencia)
    assert r.status_code == 200 and r.json()["precio_anterior"] == 128000
    aud = cliente.get("/api/auditoria?accion=precio_cambiado", headers=gerencia).json()
    assert aud and aud[0]["usuario"] == "gerencia.prueba@carsystem.test" and aud[0]["fecha"]
