"""Segmentos comerciales y su regla de precio (frente E-Commerce, componente 8).

Cuatro segmentos observados en los datos del caso (jul–sep 2026):
  - taller_credito_recurrente: taller con condición de pago a crédito.
  - taller_contado: taller que paga de contado (o taller nuevo sin historial).
  - particular_recurrente: particular con 2 o más compras.
  - particular_una_compra: particular con 1 compra o ninguna (cliente nuevo).
Cada segmento tiene descuento base, descuento por volumen y SLA de respuesta (tabla reglas_segmento,
editable sin tocar el código). La API aplica UN solo descuento: el mayor (ver services/precios.py).
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

SEGMENTOS = ("taller_credito_recurrente", "taller_contado", "particular_recurrente", "particular_una_compra")

NOMBRES = {
    "taller_credito_recurrente": "Taller recurrente a crédito",
    "taller_contado": "Taller de contado",
    "particular_recurrente": "Particular recurrente",
    "particular_una_compra": "Particular de una compra",
}

# segmento, descuento_base, descuento_volumen, umbral_volumen, sla_respuesta_min, prioridad, canal_principal, mensaje
REGLAS_INICIALES = [
    ("taller_credito_recurrente", 0.03, 0.08, 3, 30, 1, "WhatsApp / correo",
     "Tono técnico y breve: referencia, compatibilidad, disponibilidad y plazo de crédito."),
    ("taller_contado", 0.00, 0.05, 3, 60, 2, "WhatsApp",
     "Precio por volumen y entrega por ruta; invitar a crédito si compra con frecuencia."),
    ("particular_recurrente", 0.03, 0.05, 3, 60, 2, "WhatsApp / Instagram",
     "Cercano y explicativo: compatibilidad con su vehículo y beneficio por recompra."),
    ("particular_una_compra", 0.00, 0.00, 3, 60, 3, "WhatsApp / Google",
     "Precio de lista; foco en confianza, compatibilidad y rapidez para lograr la segunda compra."),
]


def asegurar_esquema(conn: sqlite3.Connection) -> list[str]:
    """Migración para bases creadas antes de las reglas por segmento: crea la tabla y los parámetros que falten.
    No borra ni cambia datos existentes. Devuelve lo que agregó."""
    hecho = []
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'reglas_segmento'").fetchone():
        esquema = (Path(__file__).resolve().parents[2] / "db" / "schema.sql").read_text(encoding="utf-8")
        inicio = esquema.index("CREATE TABLE reglas_segmento")
        conn.execute(esquema[inicio:esquema.index(");", inicio) + 2])
        conn.executemany(
            "INSERT INTO reglas_segmento (segmento, descuento_base, descuento_volumen, umbral_volumen, sla_respuesta_min, "
            "prioridad, canal_principal, mensaje) VALUES (?,?,?,?,?,?,?,?)", REGLAS_INICIALES)
        hecho.append("tabla reglas_segmento")
    from app.carga import PARAMETROS_INICIALES
    from app.db import ahora, iso
    for clave, valor, tipo, desc in PARAMETROS_INICIALES:
        if not conn.execute("SELECT 1 FROM parametros WHERE clave = ?", (clave,)).fetchone():
            conn.execute("INSERT INTO parametros (clave, valor, tipo, descripcion, actualizado_en) VALUES (?,?,?,?,?)",
                         (clave, valor, tipo, desc, iso(ahora())))
            hecho.append(f"parámetro {clave}")
    conn.commit()
    return hecho


def clasificar(tipo: str, condicion_pago: str | None, compras: int) -> str:
    """Segmento comercial a partir del tipo de cliente, su condición de pago y sus compras."""
    if tipo == "Taller":
        return "taller_credito_recurrente" if "crédito" in (condicion_pago or "").lower() else "taller_contado"
    return "particular_recurrente" if compras >= 2 else "particular_una_compra"


def segmento_de_cliente(conn: sqlite3.Connection, cliente_id: str) -> str:
    fila = conn.execute(
        "SELECT cl.segmento, cl.condicion_pago, (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id = cl.cliente_id) AS compras "
        "FROM clientes cl WHERE cl.cliente_id = ?", (cliente_id,)).fetchone()
    if not fila:
        return "particular_una_compra"
    return clasificar(fila["segmento"], fila["condicion_pago"], fila["compras"])


def regla(conn: sqlite3.Connection, segmento: str) -> dict:
    fila = conn.execute("SELECT * FROM reglas_segmento WHERE segmento = ?", (segmento,)).fetchone()
    if fila:
        return dict(fila)
    base = next(r for r in REGLAS_INICIALES if r[0] == segmento)
    claves = ("segmento", "descuento_base", "descuento_volumen", "umbral_volumen", "sla_respuesta_min", "prioridad",
              "canal_principal", "mensaje")
    return dict(zip(claves, base))


def reglas(conn: sqlite3.Connection) -> list[dict]:
    filas = [dict(r) for r in conn.execute("SELECT * FROM reglas_segmento ORDER BY prioridad, segmento")]
    for f in filas:
        f["nombre"] = NOMBRES.get(f["segmento"], f["segmento"])
    return filas


def valor_por_segmento(conn: sqlite3.Connection) -> list[dict]:
    """Clientes, compras, ventas, ticket, utilidad bruta y consentimiento (Ley 1581) por segmento comercial."""
    clientes = conn.execute(
        "SELECT cl.cliente_id, cl.segmento, cl.condicion_pago, "
        "  (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id = cl.cliente_id) AS compras, "
        "  (SELECT COALESCE(SUM(v.valor_cop), 0) FROM ventas v WHERE v.cliente_id = cl.cliente_id) AS ventas, "
        "  (SELECT COALESCE(SUM(v.valor_cop - v.cantidad * e.costo_promedio_cop), 0) FROM ventas v "
        "     JOIN existencias e ON e.sku = v.sku WHERE v.cliente_id = cl.cliente_id) AS utilidad, "
        "  EXISTS (SELECT 1 FROM consentimientos c WHERE c.cliente_id = cl.cliente_id AND c.tipo = 'tratamiento_datos_ley_1581' "
        "          AND c.otorgado = 1 AND c.revocado_en IS NULL) AS autoriza "
        "FROM clientes cl").fetchall()
    total = sum(c["ventas"] for c in clientes) or 1
    acum: dict[str, dict] = {s: {"segmento": s, "nombre": NOMBRES[s], "clientes": 0, "compras": 0, "ventas_cop": 0,
                                 "utilidad_bruta_cop": 0, "clientes_sin_autorizacion": 0} for s in SEGMENTOS}
    for c in clientes:
        if not c["compras"]:
            continue  # clientes sin compras (p. ej. nuevos del MVP) no aportan valor todavía
        a = acum[clasificar(c["segmento"], c["condicion_pago"], c["compras"])]
        a["clientes"] += 1
        a["compras"] += c["compras"]
        a["ventas_cop"] += c["ventas"]
        a["utilidad_bruta_cop"] += c["utilidad"]
        a["clientes_sin_autorizacion"] += 0 if c["autoriza"] else 1
    salida = []
    for a in acum.values():
        a["pct_ventas"] = round(a["ventas_cop"] * 100 / total, 1)
        a["ticket_promedio_cop"] = round(a["ventas_cop"] / a["compras"]) if a["compras"] else None
        salida.append(a)
    return sorted(salida, key=lambda a: -a["ventas_cop"])
