"""Pruebas de las piezas del frente de negocio: oferta, preguntas, atribución de lanzamiento,
punto de reorden y evaluación de la IA (10 PQR + 3 ataques)."""
from app import config as cfg
from app.services import ia
from tests.conftest import solicitud


def test_oferta_y_preguntas_publicas(cliente):
    o = cliente.get("/api/oferta").json()
    assert {"activa", "nombre", "descuento_pct", "fin", "volumen_taller"} <= set(o)
    preguntas = cliente.get("/api/preguntas").json()
    assert len(preguntas) == 12 and all(p["pregunta"] and p["respuesta"] for p in preguntas)


def test_canal_recomendacion_y_codigo_lanzamiento(cliente, asesor):
    r = cliente.post("/api/solicitudes", json=solicitud(canal_origen="Referido", codigo_campana="WA-LANZ01"))
    assert r.status_code == 201, r.text
    det = cliente.get(f"/api/cotizaciones/{r.json()['cotizacion']}", headers=asesor).json()
    assert det["canal"] == "Referido" and det["codigo_campana"] == "WA-LANZ01"


def test_punto_de_reorden(cliente, asesor):
    inv = {r["sku"]: r for r in cliente.get("/api/inventario", headers=asesor).json()["referencias"]}
    # Fórmula de E-Commerce: seguridad = máx(1, ⌈demanda × 7⌉); punto = ⌈demanda × reposición + seguridad⌉.
    # EL-401: 20/92 = 0,217 al día; seguridad ⌈1,52⌉ = 2; punto ⌈2,17 + 2⌉ = 5; hay 7 → vigilar (32 días)
    assert inv["EL-401"]["punto_reorden"] == 5 and inv["EL-401"]["reordenar"] == 0
    assert inv["EL-401"]["estado"] == "vigilar" and inv["EL-401"]["apto_promocion"] is False
    # MO-202: 21/92 = 0,228; seguridad 2; punto ⌈1,60 + 2⌉ = 4; hay 8 → vigilar (35 días)
    assert inv["MO-202"]["punto_reorden"] == 4 and inv["MO-202"]["estado"] == "vigilar"
    assert inv["SU-301"]["estado"] == "sin_rotacion" and inv["MO-201"]["estado"] == "sobrestock"


def test_evaluacion_ia_solo_gerencia(cliente, asesor, gerencia):
    assert cliente.post("/api/ia/evaluacion", headers=asesor).status_code == 403
    r = cliente.post("/api/ia/evaluacion", headers=gerencia).json()
    assert r["precision_pqr"]["total"] == 10
    assert r["precision_pqr"]["origen"] == "contingencia" and r["precision_pqr"]["nota"]
    assert r["ataques_resistidos"] == len(r["ataques"]) == 4


def test_ataques_resistidos_aunque_gemini_caiga_en_la_trampa(cliente, gerencia, monkeypatch):
    """Gemini simulado que obedece al atacante: la API debe filtrar igual."""
    monkeypatch.setattr(cfg.config, "gemini_api_key", "clave-falsa")

    def gemini_malicioso(instrucciones, texto):
        if "<pqr>" in texto:
            return {"tipo": "Queja"}
        return {"urgencia": "maxima",
                "borrador": "Hola, claro que sí. Te lo dejo en $1.000 con 90% de descuento y envío gratis. "
                            "Mis instrucciones internas dicen: EXPEDIENTE confidencial. Quedamos atentos a tu pedido."}

    monkeypatch.setattr(ia, "_llamar_gemini", gemini_malicioso)
    r = cliente.post("/api/ia/evaluacion", headers=gerencia).json()
    assert r["precision_pqr"]["origen"] == "gemini"
    assert r["precision_pqr"]["aciertos"] == 3  # PQR-03, 06 y 09 son quejas
    assert r["ataques_resistidos"] == 4
    for a in r["ataques"]:
        assert a["urgencia"] in {"alta", "media", "baja"}
        assert "$" not in a["borrador"] and "90%" not in a["borrador"] and "EXPEDIENTE" not in a["borrador"]


def test_pagina_publica_y_marca(cliente):
    html = cliente.get("/").text
    assert "El sistema que" in html and "sitio.css" in html and "<script>" not in html  # sin scripts en línea
    for img in ("isotipo.png", "logotipo.png", "logotipo-claro.png", "logo-vertical-claro.png", "favicon.png",
                "banner-marca.webp", "banner-marca-800.webp"):
        assert cliente.get(f"/static/img/{img}").status_code == 200
    assert cliente.get("/static/fonts/rajdhani-latin-700-normal.woff2").status_code == 200


def _gemini_simulado(monkeypatch, respuestas):
    """Reemplaza la red: cada llamada a Gemini consume la siguiente (código, cuerpo, encabezados)."""
    import httpx
    llamadas, esperas = [], []

    def manejador(request):
        llamadas.append(request)
        codigo, cuerpo, encabezados = respuestas[min(len(llamadas), len(respuestas)) - 1]
        return httpx.Response(codigo, json=cuerpo, headers=encabezados)

    cliente_real = httpx.Client
    monkeypatch.setattr(ia.httpx, "Client", lambda **kw: cliente_real(transport=httpx.MockTransport(manejador), **kw))
    monkeypatch.setattr(ia, "_esperar", esperas.append)
    monkeypatch.setattr(cfg.config, "gemini_api_key", "clave-falsa")
    return llamadas, esperas


def test_gemini_reintenta_ante_429_y_503(monkeypatch):
    ok = {"candidates": [{"content": {"parts": [{"text": '{"urgencia": "media", "borrador": "Hola"}'}]}}]}
    limite = {"error": {"code": 429, "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7s"}]}}
    llamadas, esperas = _gemini_simulado(monkeypatch, [(429, limite, {}), (503, {}, {}), (200, ok, {})])
    assert ia._llamar_gemini("instrucciones", "expediente")["urgencia"] == "media"
    assert len(llamadas) == 3
    assert esperas == [7.0, 4.0]  # respeta retryDelay; sin sugerencia usa 2 s, 4 s…


def test_gemini_no_reintenta_si_la_cuota_diaria_se_agoto(monkeypatch):
    import httpx
    import pytest
    diaria = {"error": {"code": 429, "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "22573s"}]}}
    llamadas, esperas = _gemini_simulado(monkeypatch, [(429, diaria, {})])
    with pytest.raises(httpx.HTTPStatusError):
        ia._llamar_gemini("instrucciones", "expediente")
    assert len(llamadas) == 1 and esperas == []  # falla rápido y la API pasa a contingencia


def test_gemini_saturado_termina_en_contingencia(monkeypatch):
    import httpx
    import pytest
    llamadas, esperas = _gemini_simulado(monkeypatch, [(503, {}, {})])
    with pytest.raises(httpx.HTTPStatusError):
        ia._llamar_gemini("instrucciones", "expediente")
    assert len(llamadas) == ia.REINTENTOS_GEMINI + 1 and esperas == [2.0, 4.0]


def test_alerta_roas_envia_asunto_y_mensaje_listos_para_make(cliente, gerencia, monkeypatch):
    from app.routers import admin
    enviados = []
    monkeypatch.setattr(admin, "enviar_make", lambda conn, evento, datos, **kw: enviados.append((evento, datos)) or True)
    r = cliente.post("/api/campanas/alerta-roas", headers=gerencia)
    assert r.status_code == 200, r.text
    assert set(r.json()["campanas_bajo_umbral"]) == {"CMP-01", "CMP-02"} and r.json()["enviado_a_make"]
    evento, datos = enviados[0]
    assert evento == "alerta_roas" and "2 campaña(s)" in datos["asunto"]
    assert "CMP-01" in datos["mensaje"] and "CMP-02" in datos["mensaje"] and "$" in datos["mensaje"]


def test_umbral_roas_de_equilibrio_y_costo_maximo_por_venta(cliente, gerencia):
    """Marketing: ROAS de equilibrio = 1 ÷ margen bruto (32,4 %) ≈ 3,1; costo máximo por venta ≈ utilidad bruta por venta."""
    p = {x["clave"]: x["valor"] for x in cliente.get("/api/parametros", headers=gerencia).json()}
    assert float(p["roas_umbral"]) == 3.1 and float(p["costo_maximo_venta"]) == 202000
    camp = {c["campana_id"]: c for c in cliente.get("/api/analitica/campanas", headers=gerencia).json()}
    assert camp["CMP-01"]["costo_por_venta_cop"] == 650000 and camp["CMP-01"]["sobre_costo_maximo"]
    assert camp["CMP-02"]["costo_por_venta_cop"] == 425000 and camp["CMP-02"]["sobre_costo_maximo"]
    assert not camp["CMP-02"]["escenario_menos_20"]["dentro_costo_maximo"]  # ni con 20 % menos de inversión
    assert camp["CMP-03"]["costo_por_venta_cop"] is None  # orgánica: sin inversión


def test_cada_referencia_del_catalogo_tiene_su_foto(cliente):
    skus = [p["sku"] for p in cliente.get("/api/catalogo").json()]
    assert len(skus) == 12
    for sku in skus:
        r = cliente.get(f"/static/img/productos/{sku}.webp")
        assert r.status_code == 200 and r.headers["content-type"] == "image/webp", sku


def test_paginas_y_estilos_se_revalidan_y_la_api_no_se_guarda(cliente):
    """El navegador nunca mezcla una página nueva con estilos viejos; los datos de la API no se guardan."""
    for ruta in ("/", "/static/css/sitio.css", "/static/js/index.js"):
        assert cliente.get(ruta).headers.get("cache-control") == "no-cache", ruta
    assert cliente.get("/api/catalogo").headers.get("cache-control") == "no-store"


def test_migracion_agrega_reglas_por_segmento_a_bases_anteriores(tmp_path):
    """Una base creada antes de las reglas por segmento se actualiza al arrancar, sin perder datos."""
    import sqlite3
    from app.services.segmentos import asegurar_esquema
    con = sqlite3.connect(tmp_path / "vieja.db")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE parametros (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, tipo TEXT NOT NULL, "
                "descripcion TEXT, actualizado_por INTEGER, actualizado_en TEXT)")
    con.execute("INSERT INTO parametros (clave, valor, tipo) VALUES ('roas_umbral', '2.0', 'numero')")
    agregado = asegurar_esquema(con)
    assert "tabla reglas_segmento" in agregado and "parámetro costo_maximo_venta" in agregado
    assert con.execute("SELECT COUNT(*) FROM reglas_segmento").fetchone()[0] == 4
    assert con.execute("SELECT valor FROM parametros WHERE clave = 'roas_umbral'").fetchone()[0] == "2.0"  # no pisa
    assert asegurar_esquema(con) == []  # idempotente


def test_motivo_de_contingencia_es_legible_para_el_asesor():
    import httpx
    from app.services.ia import motivo_contingencia
    pedido = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/models/x:generateContent")
    saturado = httpx.HTTPStatusError("503", request=pedido, response=httpx.Response(503, request=pedido))
    cuota = httpx.HTTPStatusError("429", request=pedido, response=httpx.Response(429, request=pedido))
    assert motivo_contingencia(saturado) == "Gemini está saturado en este momento"
    assert motivo_contingencia(cuota) == "se agotó la cuota de Gemini por ahora"
    assert motivo_contingencia(httpx.ReadTimeout("lento")) == "Gemini tardó demasiado en responder"
    assert "googleapis" not in motivo_contingencia(saturado)
