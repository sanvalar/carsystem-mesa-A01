# Carsystem Conecta · MVP de cotización rápida (Mesa A01)

MVP con una **API propia (FastAPI) como núcleo** y una base **SQLite relacional** para reducir el tiempo de respuesta en la venta de Carsystem.

| Línea base (CSV del caso) | Valor |
|---|---|
| Mediana de tiempo de respuesta (COT-01) | **4 h** |
| Tasa de cierre (COT-01) | **45,8 %** (44 de 96; 52 perdidas) |
| Inventario registrado frente a físico (INV-01) | **284 frente a 127 unidades** |
| Respuestas automáticas | 0 % |

Con existencias, la API responde **en milisegundos**: calcula el precio y la vigencia, registra la hora de solicitud y de respuesta, y envía el correo. Sin existencias, Gemini clasifica la urgencia y redacta un borrador, y el asesor lo confirma.

---

## Novedades de esta versión (identidad de marca y frente de negocio)

- **Página pública con el diseño del equipo** (`Carsystem_pagina_web.html`) conectada a la API real. Incluye catálogo por texto, marca, línea y año; banner de oferta vigente; preguntas frecuentes desde la base de conocimiento; misión, visión y valores; y el formulario con Ley 1581. Se reescribió sin estilos ni scripts en línea para cumplir la política CSP, y todo el texto se inserta de forma segura (sin `innerHTML`).
- **Guía de marca aplicada** a todas las pantallas: azul petróleo `#0B1F3B`, naranja performance `#FF6B00`, gris tecnológico `#E8EDF2`, gris acero `#667382`; tipografías **Rajdhani Bold** (títulos) e **Inter** (textos) servidas localmente (licencia OFL en `app/static/fonts/`); eslogan «El sistema que conecta.».
- **Canales del formulario**: «Recomendación» se registra como `Referido` y «Visita al local» como `Mostrador`; también se acepta `Otro`.
- **Código de lanzamiento** `WA-LANZ01` (enlace `/?c=WA-LANZ01`) para medir la nueva imagen.
- **Punto de reorden (INV-01)** por referencia en Inventario, tablero, Power BI y cierre de cotizaciones.
- **Evaluación de la IA** (Gerencia → Evaluación): precisión sobre los 10 PQR del caso y resistencia a 3 ataques. Las instrucciones `v3` incluyen ocho casos de referencia.

> **Logo oficial del equipo:** `app/static/img/` contiene los archivos del tablero de marca con fondo transparente: `isotipo.png`, `logotipo.png` (CAR azul, para fondo claro), `logotipo-claro.png` y `logo-vertical-claro.png` (CAR plateado, para fondo oscuro) y `favicon.png`. Las versiones claras solo cambian el azul de «CAR» y del descriptor a plateado, como en la versión del tablero sobre fondo oscuro.

## 1. Arranque con un solo comando

Requisito: **Python 3.10 o superior** (en Windows, marque «Add python.exe to PATH» al instalarlo).

```bash
# Linux / macOS
./iniciar.sh

# Windows (doble clic o desde la consola)
iniciar.bat
```

El script hace lo siguiente:
1. Crea el entorno virtual `.venv` e instala `requirements.txt`.
2. Crea `.env` a partir de `.env.example` y genera al azar `SECRET_KEY`, `POWERBI_TOKEN` y las contraseñas de prueba `CLAVE_CLIENTE`, `CLAVE_ASESOR` y `CLAVE_GERENCIA` que estén vacías.
3. Crea la base `carsystem.db` con `db/schema.sql` y carga los 9 CSV de `datos/`. Si `carsystem.db` era la base de práctica del kit, la mueve a `respaldos/practica_antes_del_mvp_<fecha>.db` (no se borra nada).
4. Hace un respaldo en `respaldos/` (control 7).
5. Levanta la API en `http://127.0.0.1:8000`.

> **Usuarios de prueba (uno por rol).** No hay contraseñas por defecto: cada una sale de `.env` y se guarda con hash PBKDF2-SHA256 de 600 000 iteraciones.
>
> | Correo de acceso | Rol | Contraseña en `.env` | Pantalla |
> |---|---|---|---|
> | `gerencia.prueba@carsystem.test` | gerencia | `CLAVE_GERENCIA` | `/panel` con la pestaña Gerencia |
> | `asesor.prueba@carsystem.test` | asesor | `CLAVE_ASESOR` | `/panel` |
> | `cliente.prueba@carsystem.test` | cliente | `CLAVE_CLIENTE` | `/mis-cotizaciones` |
>
> Las contraseñas se entregan **solo en el formulario docente**. Para cambiar una: `python scripts/crear_usuario.py --usuario asesor.prueba@carsystem.test --restablecer`.

Para recrear la base desde cero: `./iniciar.sh --reiniciar` o `iniciar.bat --reiniciar`.

| Pantalla | URL |
|---|---|
| Catálogo público y solicitud | `/` (admite `/?c=WA-CMP01` para atribuir campaña) |
| Ingreso de cliente, asesor o gerencia | `/login` |
| Mis cotizaciones y mis datos (rol cliente) | `/mis-cotizaciones` |
| Panel (bandeja, cierres, tablero, clientes, inventario, gerencia) | `/panel` |
| Documentación automática de la API | `/docs` (Swagger) y `/redoc` |

**Manual de usuario** (cliente, asesor, gerencia y cliente registrado, con capturas): [`docs/Manual_de_usuario_Carsystem.pdf`](docs/Manual_de_usuario_Carsystem.pdf).

## 2. Estructura de carpetas

```
kit-seguridad/
├── iniciar.sh · iniciar.bat       arranque con un comando
├── requirements.txt · .env.example
├── datos/                         los 9 CSV del caso (solo datos del caso)
├── carsystem.db                   base SQLite (se crea al arrancar; no va al repositorio)
├── seguridad/                     kit de seguridad del equipo: módulo, esquema, API de demostración y LEEME
├── integrantes.txt
├── db/schema.sql                  esquema relacional (22 tablas, FK, CHECK, índices)
├── app/
│   ├── main.py                    app FastAPI, cabeceras de seguridad, límite general
│   ├── config.py                  configuración desde variables de entorno
│   ├── db.py                      conexión SQLite (solo la API la usa)
│   ├── security.py                hash, JWT, roles, límite de peticiones, auditoría
│   ├── schemas.py                 validación Pydantic de todas las entradas
│   ├── carga.py                   creación de la base y carga de los CSV
│   ├── routers/                   publico · auth · asesor · admin · analitica · cliente
│   ├── services/
│   │   ├── precios.py             reglas de precio, vigencia y piso de margen
│   │   ├── flujo.py               solicitud → automática/bandeja → confirmación → cierre
│   │   ├── ia.py                  Gemini con contingencia y filtro anti-precios
│   │   ├── notificaciones.py      correo SMTP / Make con contingencia
│   │   ├── seguimientos.py        recordatorios, posventa, A/B, baja (Make)
│   │   ├── indicadores.py         tablero, ROAS, RFM, A/B
│   │   └── respaldo.py            respaldo y restauración de SQLite
│   └── static/                    interfaz HTML/CSS/JS (solo habla con la API)
│       ├── index.html · css/sitio.css · js/index.js   página pública (diseño del equipo)
│       ├── login.html · panel.html · css/estilos.css  panel con la guía de marca
│       ├── img/                                      logo oficial: isotipo, logotipo (claro/oscuro), vertical y favicon
│       └── fonts/                                    Rajdhani e Inter (OFL)
├── scripts/                       cargar_csv · preparar_env · servir · crear_usuario · respaldo · restaurar
│                                  + práctica del kit: crear_practica · borrar_prueba · probar_hash · probar_controles
├── tests/                         pytest: flujos, precios, seguridad y negocio
└── docs/                          despliegue (equipo), evidencias/ de los 8 controles, instrucciones_gemini.txt,
                                   seguridad, despliegue técnico, Power BI, Make, uso de IA, modelo de datos, negocio, aportes
```

## 3. Variables de entorno

Todas están en `.env.example` con comentarios. Las principales:

| Variable | Uso | Si queda vacía |
|---|---|---|
| `SECRET_KEY` | Firma de las sesiones (JWT) | Se genera al arrancar |
| `CLAVE_CLIENTE`, `CLAVE_ASESOR`, `CLAVE_GERENCIA` | Contraseñas de los usuarios de prueba | Se generan al arrancar y quedan en `.env` |
| `POWERBI_TOKEN` | Token de solo lectura para Power BI (`X-PowerBI-Token`) | Se genera al arrancar |
| `GEMINI_API_KEY`, `GEMINI_MODELO` | Urgencia y borrador de la bandeja | Contingencia con regla local y plantilla |
| `MAKE_WEBHOOK_URL` | Eventos, correo y recordatorios | Contingencia registrada; el flujo sigue |
| `SMTP_*` | Envío directo del correo | El correo se delega a Make |
| `SEGUIMIENTO_MINUTOS` | Plazo del recordatorio (24 h) | Para la prueba del jurado use `2` |
| `FORZAR_HTTPS` | Redirección a HTTPS y HSTS | `false` en local |

Para comprobar Gemini y Make después de llenar `.env` (no muestra las claves ni toca la base): `python scripts/probar_integraciones.py`.

## 4. Uso: los seis pasos del flujo

1. **Catálogo:** el cliente elige marca, línea y año y ve las 12 referencias con precio y existencias.
2. **Solicitud:** nombre, tipo de cliente, correo, canal de origen (obligatorio) y aceptación de la **Ley 1581** (obligatoria y registrada con fecha, IP y versión del texto). La autorización de seguimiento es aparte y opcional.
3. **Respuesta automática:** si hay existencias, la API calcula el precio y la vigencia, guarda la hora de solicitud, la hora de respuesta y los segundos transcurridos, y envía el correo.
4. **Bandeja del asesor:** si no hay existencias, Gemini (o la contingencia) asigna urgencia y borrador. El asesor edita y confirma; la API agrega el bloque de precio.
5. **Cierre:** resultado y motivo obligatorios (si el motivo es «Otro», hay que explicar el detalle). Al ganar se descuentan existencias de forma atómica, se crea la venta y se programa la posventa.
6. **Tablero:** línea base frente a meta y valor actual de los indicadores, cierres por canal, motivos de pérdida, conversión por segmento, ROAS, A/B, inventario y punto de reorden. Se actualiza cada 15 s.

**Relacionamiento (componente 8):** historial por cliente (cotizaciones, compras, PQR, interacciones, consentimientos y seguimientos), recordatorio de cotización con versión A/B, posventa con enlace `?c=POSVENTA` para medir la venta cruzada, máximo dos mensajes por cotización y enlace de baja, todo enviado a Make.

## 5. Endpoints

| Método y ruta | Rol | Descripción |
|---|---|---|
| `GET /api/catalogo?marca&linea&anio&categoria` | público | Catálogo con precio y existencias |
| `GET /api/catalogo/vehiculos` | público | Marcas, líneas y rangos de años |
| `GET /api/catalogo/{sku}` | público | Detalle de una referencia |
| `POST /api/solicitudes` | público (10/min) | Solicitud; respuesta automática o bandeja |
| `GET /api/seguimiento/baja/{token}` | público | Baja de los mensajes de seguimiento |
| `GET /api/salud` | público | Estado de la API y de las integraciones |
| `GET /api/oferta` | público | Oferta vigente y descuento por volumen (banner) |
| `GET /api/preguntas` | público | 12 preguntas frecuentes de la base de conocimiento |
| `POST /api/auth/login` | público (5/min) | JWT |
| `GET /api/auth/yo` | sesión | Usuario actual |
| `GET /api/bandeja` | asesor | Pendientes por urgencia |
| `PUT /api/bandeja/{cot}` | asesor | Editar el borrador |
| `POST /api/bandeja/{cot}/confirmar` | asesor | Confirmar y enviar |
| `GET /api/cotizaciones?estado&origen` | asesor | Lista |
| `GET /api/cotizaciones/{cot}` | asesor | Detalle con notificaciones y seguimientos |
| `GET /api/cotizaciones/motivos` | asesor | Motivos válidos |
| `POST /api/cotizaciones/{cot}/cierre` | asesor | Cierre con motivo; descuenta existencias |
| `GET /api/clientes?q` · `GET /api/clientes/{id}/historial` | asesor | Clientes e historial |
| `GET /api/inventario` | asesor | Hoja frente a físico frente a disponible |
| `GET /api/tablero` | asesor | Indicadores completos |
| `PUT /api/productos/{sku}/precio` | **gerencia** | Cambio de precio (respeta el margen) |
| `GET /api/productos/{sku}/historial-precios` | gerencia | Historial de precios |
| `POST /api/inventario/{sku}/entrada` · `PUT /api/inventario/{sku}/ajuste` | gerencia | Entrada de mercancía y ajuste |
| `GET /api/parametros` · `PUT /api/parametros/{clave}` | gerencia | Margen, vigencia, oferta y metas |
| `GET/POST /api/usuarios` · `PATCH /api/usuarios/{id}` | gerencia | Usuarios |
| `GET /api/auditoria` · `GET /api/notificaciones` | gerencia | Auditoría y envíos |
| `POST /api/admin/respaldo` · `GET /api/admin/respaldos` | gerencia | Respaldo |
| `GET /api/ia/prompts` · `POST /api/ia/prompts/{id}/activar` | gerencia | Instrucciones de Gemini versionadas |
| `GET /api/conocimiento` | gerencia | Base de conocimiento (12 entradas) |
| `POST /api/ia/evaluacion` | gerencia | Precisión sobre los 10 PQR y 3 ataques de manipulación |
| `GET /api/analitica/campanas` · `GET /api/analitica/rfm` | gerencia | ROAS, escenario −20 % y RFM |
| `GET/POST /api/campanas/codigos` · `POST /api/campanas/alerta-roas` | gerencia | Atribución y alerta a Make |
| `GET /api/powerbi/{conjunto}` · `GET /reportes/{conjunto}` | token `X-PowerBI-Token` | Solo lectura para Power BI |
| `GET /api/mis-cotizaciones` · `GET /api/mis-datos` · `POST /api/mis-datos/revocar-seguimiento` | cliente | Sus cotizaciones y autorizaciones |

## 6. Reglas de negocio (todas en la API)

- **Punto de reorden (frente E-Commerce):** ⌈demanda diaria × días de reposición + stock de seguridad⌉, con demanda = ventas jul–sep ÷ 92 y seguridad = máx(1, ⌈demanda × 7 días⌉); no usa `stock_minimo`, que no sigue la demanda. Estados: reordenar, vigilar (< 60 días de cobertura), sobrestock (> 180), sin rotación; con pedido sugerido.
- **Existencias:** la API trabaja con el **conteo físico** (127 unidades), no con la hoja (284). El contraste queda visible en el tablero y en `/api/inventario`.
- **Segmentos (frente E-Commerce):** taller recurrente a crédito, taller de contado, particular recurrente (2+ compras) y particular de una compra. Cada uno tiene descuento base, descuento por volumen (desde 3 unidades) y SLA de respuesta, en la tabla `reglas_segmento`:

  | Segmento | Base | Volumen | Responder en |
  |---|---|---|---|
  | Taller recurrente a crédito | 3 % | 8 % | 30 min |
  | Taller de contado | 0 % | 5 % | 60 min |
  | Particular recurrente | 3 % | 5 % | 60 min |
  | Particular de una compra | 0 % | 0 % | 60 min |

- **Precio:** **un solo descuento por cotización, el mayor** entre el del segmento (o su volumen) y la oferta de inauguración (5 %, del 1 al 12 de diciembre de 2026); no se acumulan. La oferta no aplica a referencias sin cobertura para una promoción. Redondeo **hacia arriba** a $100 y **piso de margen** de 25 % sobre el precio de venta. Margen, oferta y vigencia los cambia gerencia en `parametros`.
- **Vigencia:** 48 h desde la respuesta, sin pasar el último día de la oferta.
- **Sin reserva de inventario** (está fuera de alcance): al ganar, el descuento es atómico y, si ya no alcanza, la API responde 409.
- **La IA no fija precios:** las oraciones del borrador con cifras, porcentajes o descuentos se eliminan, y el precio lo agrega la API.

## 7. Integración con el kit de seguridad del equipo

| Pieza del kit | Cómo quedó en el MVP |
|---|---|
| `seguridad/seguridad.py` (hash, sesión, roles, auditoría, token Power BI) | Los mismos controles están en `app/security.py`. El MVP lee hashes en el formato del kit (`sal:derivada`, 600 000 iteraciones), usa los mismos roles (`cliente`, `asesor`, `gerencia`) y los mismos nombres de variables (`SECRET_KEY`, `POWERBI_TOKEN`, `CLAVE_*`). |
| `seguridad/esquema_seguridad.sql` | Sus restricciones están en `db/schema.sql`: Ley 1581 obligatoria, seguimiento aparte y desmarcado, roles con CHECK, columna `password_hash` y auditoría con campo, valor anterior y valor nuevo. |
| `seguridad/crear_usuarios_prueba.py` | Lo reemplaza `app/carga.py`, que crea los mismos tres correos con las mismas variables `CLAVE_*`. No lo ejecute sobre `carsystem.db`: su esquema de prueba es distinto. |
| `seguridad/api_demo.py` + `scripts/probar_controles.py` | Se conservan como demostración: `python scripts/probar_controles.py` trabaja en una base temporal y debe dar 16 de 16. |
| `scripts/respaldo.py` · `restaurar.py` | Ahora respaldan y restauran la base real del MVP (`carsystem.db`). La restauración verifica la integridad y guarda la base actual antes de reemplazarla. |
| `scripts/crear_practica.py` → `respaldo.py` → `borrar_prueba.py` → `restaurar.py` | La práctica del control 7 funciona igual: crea su tabla `inventario` de práctica dentro de `carsystem.db` sin tocar las tablas del MVP. |
| `docs/instrucciones_gemini.txt` | Sus tres ataques son los ataques A1 a A3 de Gerencia → Evaluación de la IA (además hay un A4 de fuga de instrucciones). |
| `docs/evidencias/` | Cada archivo indica ahora dónde se comprueba el control en el MVP. |

## 8. Pruebas

```bash
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pytest -q
```

Hay 51 pruebas: carga de los CSV y contraste 284 frente a 127, catálogo por marca, línea y año, Ley 1581 obligatoria, respuesta automática con tiempos, bandeja con contingencia, cierre con motivo y descuento de existencias, tablero con línea base, seguimiento (tope de 2 mensajes y baja), atribución de campaña, **pruebas de precio con margen** controles de seguridad, punto de reorden, oferta y preguntas públicas, y evaluación de la IA con un Gemini simulado que obedece al atacante (la API igual bloquea los 3 ataques).

## 9. Seguridad y despliegue

- Los ocho controles y su evidencia están en [`docs/seguridad.md`](docs/seguridad.md).
- Despliegue: [`docs/despliegue.md`](docs/despliegue.md) (decisión del equipo) y [`docs/despliegue_tecnico.md`](docs/despliegue_tecnico.md) (pasos detallados).
- Power BI: [`docs/powerbi.md`](docs/powerbi.md) · Make: [`docs/make.md`](docs/make.md) · Modelo de datos: [`docs/modelo_datos.md`](docs/modelo_datos.md) · Uso de IA: [`docs/uso_ia.md`](docs/uso_ia.md).

## 10. Fuera de alcance

No incluye contenedores, integración continua, balanceadores, dominio propio, microservicios, reserva de inventario, chatbots, comercio electrónico en plataformas ni video.
