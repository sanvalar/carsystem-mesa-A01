"""Reglas de precio y vigencia. Viven solo en la API; la IA nunca fija precios.

Orden de aplicación:
  1. Precio de lista (productos.precio_cop, solo gerencia lo cambia).
  2. Descuento por volumen al segmento Taller (cantidad ≥ umbral).
  3. Oferta de inauguración si la fecha está dentro de su vigencia.
  4. Piso de margen: el precio unitario nunca baja de costo / (1 − margen_minimo).
  5. Vigencia: ahora + vigencia_horas, sin pasar el último día de la oferta si se aplicó.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta


def redondear_100(valor: float) -> int:
    return int(round(valor / 100.0)) * 100


def techo_100(valor: float) -> int:
    return int(math.ceil(valor / 100.0)) * 100


def precio_piso(costo: int, margen_minimo: float) -> int:
    if not 0 <= margen_minimo < 1:
        raise ValueError("margen_minimo debe estar entre 0 y 1")
    return techo_100(costo / (1 - margen_minimo))


def oferta_activa(parametros: dict, momento: datetime) -> bool:
    pct = float(parametros.get("oferta_pct", 0) or 0)
    if pct <= 0:
        return False
    try:
        inicio = date.fromisoformat(str(parametros["oferta_inicio"]))
        fin = date.fromisoformat(str(parametros["oferta_fin"]))
    except (KeyError, ValueError):
        return False
    return inicio <= momento.date() <= fin


def calcular_cotizacion(
    *,
    precio_lista: int,
    costo: int,
    cantidad: int,
    segmento: str,
    parametros: dict,
    momento: datetime,
) -> dict:
    if cantidad < 1:
        raise ValueError("La cantidad debe ser al menos 1")
    reglas: list[dict] = []
    descuento = 0.0

    umbral = int(parametros.get("umbral_volumen_taller", 3))
    desc_volumen = float(parametros.get("descuento_volumen_taller", 0))
    if segmento == "Taller" and cantidad >= umbral and desc_volumen > 0:
        descuento += desc_volumen
        reglas.append({"regla": "volumen_taller", "descuento_pct": desc_volumen * 100})

    aplica_oferta = oferta_activa(parametros, momento)
    if aplica_oferta:
        pct = float(parametros["oferta_pct"])
        descuento += pct
        reglas.append({"regla": "oferta", "nombre": parametros.get("oferta_nombre", "Oferta"), "descuento_pct": pct * 100})

    precio_unitario = redondear_100(precio_lista * (1 - descuento))
    piso = precio_piso(costo, float(parametros.get("margen_minimo", 0)))
    if precio_unitario < piso:
        precio_unitario = min(piso, precio_lista)
        reglas.append({"regla": "piso_margen", "precio_piso": piso})

    vigencia = momento + timedelta(hours=float(parametros.get("vigencia_horas", 48)))
    if aplica_oferta:
        fin_oferta = datetime.fromisoformat(f"{parametros['oferta_fin']} 23:59:59")
        if fin_oferta < vigencia:
            vigencia = fin_oferta
            reglas.append({"regla": "vigencia_limitada_por_oferta"})

    descuento_efectivo = round(1 - precio_unitario / precio_lista, 4) if precio_lista else 0.0
    return {
        "precio_lista": precio_lista,
        "precio_unitario": precio_unitario,
        "cantidad": cantidad,
        "descuento_pct": round(descuento_efectivo * 100, 2),
        "total": precio_unitario * cantidad,
        "vigencia_hasta": vigencia.replace(microsecond=0),
        "reglas": reglas,
        "margen_pct": round((precio_unitario - costo) / precio_unitario * 100, 2) if precio_unitario else 0.0,
    }


def validar_nuevo_precio(precio: int, costo: int, margen_minimo: float) -> None:
    piso = precio_piso(costo, margen_minimo)
    if precio < piso:
        raise ValueError(
            f"El precio {precio:,} está por debajo del piso de margen {piso:,} "
            f"(costo {costo:,}, margen mínimo {margen_minimo:.0%})."
        )
