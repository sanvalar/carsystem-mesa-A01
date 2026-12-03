"""Reglas de precio y vigencia. Viven solo en la API; la IA nunca fija precios.

Reglas (acordadas con el frente E-Commerce):
  1. Precio de lista (productos.precio_cop, solo gerencia lo cambia).
  2. UN solo descuento por cotización, el mayor entre:
       - el del segmento comercial (base, o su descuento por volumen si la cantidad alcanza el umbral), y
       - la oferta de inauguración vigente, solo si la referencia tiene cobertura para una promoción.
     Los descuentos NO se acumulan.
  3. Redondeo HACIA ARRIBA a múltiplos de $100 (nunca erosiona el margen).
  4. Piso de margen: el precio unitario nunca baja de costo / (1 − margen_minimo).
  5. Vigencia: ahora + vigencia_horas, sin pasar el último día de la oferta si fue la que se aplicó.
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
    regla: dict,
    parametros: dict,
    momento: datetime,
    apto_promocion: bool = True,
) -> dict:
    """Un solo descuento por cotización: el MAYOR entre el del segmento (o su volumen) y la oferta vigente.
    La oferta no aplica si el producto no tiene cobertura para una promoción (apto_promocion)."""
    if cantidad < 1:
        raise ValueError("La cantidad debe ser al menos 1")
    reglas: list[dict] = []
    avisos: list[str] = []
    segmento = regla.get("segmento", "")

    # Candidato 1: segmento (base) o su descuento por volumen si la cantidad alcanza el umbral.
    base = float(regla.get("descuento_base", 0) or 0)
    volumen = float(regla.get("descuento_volumen", 0) or 0)
    if cantidad >= int(regla.get("umbral_volumen", 3)) and volumen >= base:
        candidatos = [(volumen, {"regla": "volumen_segmento", "segmento": segmento, "descuento_pct": round(volumen * 100, 2)})]
    else:
        candidatos = [(base, {"regla": "segmento", "segmento": segmento, "descuento_pct": round(base * 100, 2)})]

    # Candidato 2: oferta de inauguración vigente (solo con cobertura suficiente).
    aplica_oferta = oferta_activa(parametros, momento)
    if aplica_oferta and not apto_promocion:
        avisos.append("Oferta no aplicada: la referencia no tiene cobertura suficiente para una promoción.")
        aplica_oferta = False
    if aplica_oferta:
        pct = float(parametros["oferta_pct"])
        candidatos.append((pct, {"regla": "oferta", "nombre": parametros.get("oferta_nombre", "Oferta"),
                                 "descuento_pct": round(pct * 100, 2)}))

    descuento, elegida = max(candidatos, key=lambda c: c[0])
    if descuento > 0:
        reglas.append(elegida)
    oferta_elegida = descuento > 0 and elegida["regla"] == "oferta"

    precio_unitario = techo_100(precio_lista * (1 - descuento))  # hacia arriba: nunca erosiona el margen
    piso = precio_piso(costo, float(parametros.get("margen_minimo", 0)))
    if precio_unitario < piso:
        precio_unitario = min(piso, precio_lista)
        reglas.append({"regla": "piso_margen", "precio_piso": piso})
    precio_unitario = min(precio_unitario, precio_lista)

    vigencia = momento + timedelta(hours=float(parametros.get("vigencia_horas", 48)))
    if oferta_elegida:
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
        "avisos": avisos,
        "segmento": segmento,
        "sla_respuesta_min": regla.get("sla_respuesta_min"),
        "margen_pct": round((precio_unitario - costo) / precio_unitario * 100, 2) if precio_unitario else 0.0,
    }


def validar_nuevo_precio(precio: int, costo: int, margen_minimo: float) -> None:
    piso = precio_piso(costo, margen_minimo)
    if precio < piso:
        raise ValueError(
            f"El precio {precio:,} está por debajo del piso de margen {piso:,} "
            f"(costo {costo:,}, margen mínimo {margen_minimo:.0%})."
        )
