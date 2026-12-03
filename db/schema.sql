-- =====================================================================
-- Carsystem MVP · Esquema relacional SQLite
-- Se ejecuta con PRAGMA foreign_keys = ON (lo activa la API y el cargador).
-- Fechas y horas en hora local de Colombia (America/Bogota), formato ISO
-- 'YYYY-MM-DD HH:MM:SS'.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- 1. Catálogo e inventario (fuente: productos.csv e inventario.csv, INV-01)
-- ---------------------------------------------------------------------
CREATE TABLE productos (
    sku                    TEXT PRIMARY KEY,
    producto               TEXT NOT NULL,
    categoria              TEXT NOT NULL,
    precio_cop             INTEGER NOT NULL CHECK (precio_cop > 0),
    marca                  TEXT NOT NULL,              -- marca del repuesto (fabricante)
    referencia_fabricante  TEXT NOT NULL,
    compatibilidad_texto   TEXT NOT NULL,              -- texto original del CSV
    especificacion         TEXT,
    garantia_meses         INTEGER NOT NULL DEFAULT 0,
    proveedor              TEXT,
    actualizado_en         TEXT,
    actualizado_por        INTEGER REFERENCES usuarios(id)
);

-- Compatibilidad normalizada (marca de vehículo, línea, rango de años),
-- derivada del campo "compatibilidad" de productos.csv.
-- linea NULL = aplica a todas las líneas de la marca; anio NULL = sin rango en el dato.
-- marca_vehiculo NULL = referencia universal (requiere confirmación del asesor).
CREATE TABLE compatibilidades (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    sku                     TEXT NOT NULL REFERENCES productos(sku) ON DELETE CASCADE,
    marca_vehiculo          TEXT,
    linea                   TEXT,
    anio_desde              INTEGER,
    anio_hasta              INTEGER,
    nota                    TEXT,
    requiere_confirmacion   INTEGER NOT NULL DEFAULT 0 CHECK (requiere_confirmacion IN (0,1)),
    CHECK (anio_desde IS NULL OR anio_hasta IS NULL OR anio_desde <= anio_hasta)
);
CREATE INDEX ix_compat_marca_linea ON compatibilidades(marca_vehiculo, linea);
CREATE INDEX ix_compat_sku ON compatibilidades(sku);

CREATE TABLE existencias (
    sku                        TEXT PRIMARY KEY REFERENCES productos(sku) ON DELETE CASCADE,
    ubicacion                  TEXT,
    stock_registrado_hoja      INTEGER NOT NULL,       -- lo que decía la hoja (INV-01): suma 284
    stock_fisico_conteo        INTEGER NOT NULL,       -- conteo físico 2026-09-30: suma 127
    stock_disponible           INTEGER NOT NULL CHECK (stock_disponible >= 0), -- el que usa la API
    stock_minimo               INTEGER NOT NULL DEFAULT 0,
    tiempo_reposicion_dias     INTEGER NOT NULL DEFAULT 0,
    costo_promedio_cop         INTEGER NOT NULL CHECK (costo_promedio_cop >= 0),
    ultima_actualizacion_hoja  TEXT,
    fecha_conteo_fisico        TEXT,
    unidades_vendidas_jul_sep  INTEGER,
    actualizado_en             TEXT
);

CREATE TABLE movimientos_inventario (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    sku            TEXT NOT NULL REFERENCES productos(sku),
    tipo           TEXT NOT NULL CHECK (tipo IN ('carga_inicial','salida_venta','entrada','ajuste')),
    cantidad       INTEGER NOT NULL,                   -- negativa en salidas
    saldo          INTEGER NOT NULL,
    cotizacion_id  INTEGER REFERENCES cotizaciones(id),
    usuario_id     INTEGER REFERENCES usuarios(id),
    nota           TEXT,
    fecha          TEXT NOT NULL
);
CREATE INDEX ix_mov_sku_fecha ON movimientos_inventario(sku, fecha);

CREATE TABLE historial_precios (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    sku              TEXT NOT NULL REFERENCES productos(sku),
    precio_anterior  INTEGER NOT NULL,
    precio_nuevo     INTEGER NOT NULL,
    usuario_id       INTEGER NOT NULL REFERENCES usuarios(id),
    fecha            TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- 2. Usuarios, auditoría y parámetros
-- ---------------------------------------------------------------------
CREATE TABLE usuarios (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario         TEXT NOT NULL UNIQUE,             -- correo de acceso (ej. asesor.prueba@carsystem.test)
    nombre          TEXT NOT NULL,
    rol             TEXT NOT NULL CHECK (rol IN ('cliente','asesor','gerencia')),
    password_hash   TEXT NOT NULL,                     -- PBKDF2-SHA256 con sal
    activo          INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0,1)),
    creado_en       TEXT NOT NULL,
    ultimo_acceso   TEXT
);

CREATE TABLE auditoria (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha        TEXT NOT NULL,
    usuario_id   INTEGER REFERENCES usuarios(id),
    usuario      TEXT NOT NULL,                        -- 'publico', 'sistema' o el usuario
    accion       TEXT NOT NULL,
    entidad      TEXT,
    entidad_id   TEXT,
    campo           TEXT,                              -- campo cambiado (precio_cop, estado, …)
    valor_anterior  TEXT,
    valor_nuevo     TEXT,
    detalle      TEXT,                                 -- JSON con contexto adicional
    ip           TEXT
);
CREATE INDEX ix_auditoria_fecha ON auditoria(fecha);
CREATE INDEX ix_auditoria_entidad ON auditoria(entidad, entidad_id);

-- Reglas por segmento comercial (frente E-Commerce): descuento base, descuento por volumen y SLA de respuesta.
-- Un solo descuento por cotización (el mayor); el piso de margen y la vigencia los aplica la API.
CREATE TABLE reglas_segmento (
    segmento           TEXT PRIMARY KEY CHECK (segmento IN ('taller_credito_recurrente','taller_contado',
                                                            'particular_recurrente','particular_una_compra')),
    descuento_base     REAL    NOT NULL CHECK (descuento_base    BETWEEN 0 AND 0.5),
    descuento_volumen  REAL    NOT NULL CHECK (descuento_volumen BETWEEN 0 AND 0.5),
    umbral_volumen     INTEGER NOT NULL CHECK (umbral_volumen >= 1),
    sla_respuesta_min  INTEGER NOT NULL CHECK (sla_respuesta_min > 0),
    prioridad          INTEGER NOT NULL CHECK (prioridad BETWEEN 1 AND 3),
    canal_principal    TEXT    NOT NULL,
    mensaje            TEXT    NOT NULL
);

CREATE TABLE parametros (
    clave            TEXT PRIMARY KEY,
    valor            TEXT NOT NULL,
    tipo             TEXT NOT NULL CHECK (tipo IN ('numero','texto','fecha')),
    descripcion      TEXT,
    actualizado_por  INTEGER REFERENCES usuarios(id),
    actualizado_en   TEXT
);

-- ---------------------------------------------------------------------
-- 3. Clientes y consentimientos (Ley 1581 de 2012)
-- ---------------------------------------------------------------------
CREATE TABLE clientes (
    cliente_id               TEXT PRIMARY KEY,
    nombre                   TEXT NOT NULL,
    segmento                 TEXT NOT NULL CHECK (segmento IN ('Taller','Particular')),
    canal_preferido          TEXT,
    ciudad                   TEXT,
    zona                     TEXT,
    fecha_registro           TEXT,
    contacto                 TEXT,
    telefono                 TEXT,
    email                    TEXT UNIQUE,
    vehiculo_o_especialidad  TEXT,
    condicion_pago           TEXT,
    origen                   TEXT NOT NULL CHECK (origen IN ('csv','mvp')),
    creado_en                TEXT NOT NULL
);
CREATE INDEX ix_clientes_segmento ON clientes(segmento);

CREATE TABLE consentimientos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id     TEXT NOT NULL REFERENCES clientes(cliente_id),
    tipo           TEXT NOT NULL CHECK (tipo IN ('tratamiento_datos_ley_1581','seguimiento_comercial')),
    otorgado       INTEGER NOT NULL CHECK (otorgado IN (0,1)),
    texto_version  TEXT NOT NULL,
    canal          TEXT,
    ip             TEXT,
    origen         TEXT NOT NULL CHECK (origen IN ('csv','mvp')),
    fecha          TEXT NOT NULL,
    revocado_en    TEXT
);
CREATE INDEX ix_consent_cliente_tipo ON consentimientos(cliente_id, tipo);

-- ---------------------------------------------------------------------
-- 4. Campañas (campanas.csv) y códigos de atribución (?c=WA-CMP01)
-- ---------------------------------------------------------------------
CREATE TABLE campanas (
    campana_id                     TEXT PRIMARY KEY,
    nombre                         TEXT NOT NULL,
    canal                          TEXT,
    tipo                           TEXT,
    fecha_inicio                   TEXT,
    fecha_fin                      TEXT,
    objetivo_declarado             TEXT,
    inversion_cop                  INTEGER NOT NULL DEFAULT 0,
    publicaciones                  INTEGER,
    alcance                        INTEGER,
    interacciones                  INTEGER,
    clics                          INTEGER,
    mensajes_recibidos_plataforma  INTEGER,
    contactos_registrados          INTEGER,
    cotizaciones_con_origen        INTEGER,
    ventas_con_origen              INTEGER,
    valor_ventas_con_origen_cop    INTEGER,
    nota_medicion                  TEXT
);

CREATE TABLE codigos_campana (
    codigo       TEXT PRIMARY KEY,
    campana_id   TEXT REFERENCES campanas(campana_id),  -- NULL para códigos internos (POSVENTA)
    descripcion  TEXT,
    creado_en    TEXT NOT NULL
);

CREATE TABLE publicaciones (
    post_id            TEXT PRIMARY KEY,
    fecha              TEXT,
    red                TEXT,
    formato            TEXT,
    tema               TEXT,
    texto              TEXT,
    campana_id         TEXT REFERENCES campanas(campana_id),
    pagada             TEXT,
    alcance            INTEGER,
    me_gusta           INTEGER,
    comentarios        INTEGER,
    compartidos        INTEGER,
    guardados          INTEGER,
    interacciones      INTEGER,
    clics_enlace       INTEGER,
    mensajes_directos  INTEGER
);

-- ---------------------------------------------------------------------
-- 5. Solicitudes, cotizaciones, cierres y ventas
-- ---------------------------------------------------------------------
CREATE TABLE solicitudes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id      TEXT NOT NULL REFERENCES clientes(cliente_id),
    sku             TEXT NOT NULL REFERENCES productos(sku),
    cantidad        INTEGER NOT NULL CHECK (cantidad BETWEEN 1 AND 50),
    canal_origen    TEXT NOT NULL,
    codigo_campana  TEXT,
    campana_id      TEXT REFERENCES campanas(campana_id),
    vehiculo        TEXT,
    comentario      TEXT,
    ip              TEXT,
    creado_en       TEXT NOT NULL
);
CREATE INDEX ix_solicitudes_cliente ON solicitudes(cliente_id);

CREATE TABLE cotizaciones (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo              TEXT NOT NULL UNIQUE,          -- Q001…
    solicitud_id        INTEGER REFERENCES solicitudes(id),
    cliente_id          TEXT NOT NULL REFERENCES clientes(cliente_id),
    sku                 TEXT NOT NULL REFERENCES productos(sku),
    cantidad            INTEGER NOT NULL CHECK (cantidad > 0),
    canal               TEXT NOT NULL,                 -- canal de origen (obligatorio)
    campana_id          TEXT REFERENCES campanas(campana_id),
    codigo_campana      TEXT,
    precio_lista        INTEGER,
    precio_unitario     INTEGER,
    descuento_pct       REAL,
    total               INTEGER,
    reglas_aplicadas    TEXT,                          -- JSON con las reglas de precio
    vigencia_hasta      TEXT,
    estado              TEXT NOT NULL CHECK (estado IN ('Pendiente asesor','Enviada','Ganada','Perdida')),
    tipo_respuesta      TEXT NOT NULL CHECK (tipo_respuesta IN ('automatica','asesor','historica','pendiente')),
    hora_solicitud      TEXT NOT NULL,
    hora_respuesta      TEXT,
    segundos_respuesta  REAL,                          -- tiempo transcurrido
    urgencia            TEXT CHECK (urgencia IS NULL OR urgencia IN ('alta','media','baja')),
    motivo_urgencia     TEXT,
    borrador            TEXT,                          -- borrador IA editable por el asesor
    ia_origen           TEXT CHECK (ia_origen IS NULL OR ia_origen IN ('gemini','contingencia')),
    ia_prompt_version   TEXT,
    ia_alertas          TEXT,
    mensaje_enviado     TEXT,
    asesor_id           INTEGER REFERENCES usuarios(id),
    origen              TEXT NOT NULL CHECK (origen IN ('csv','mvp')),
    creado_en           TEXT NOT NULL
);
CREATE INDEX ix_cot_estado ON cotizaciones(estado);
CREATE INDEX ix_cot_cliente ON cotizaciones(cliente_id);
CREATE INDEX ix_cot_origen_fecha ON cotizaciones(origen, hora_solicitud);
CREATE INDEX ix_cot_canal ON cotizaciones(canal);

CREATE TABLE cierres (
    id                             INTEGER PRIMARY KEY AUTOINCREMENT,
    cotizacion_id                  INTEGER NOT NULL UNIQUE REFERENCES cotizaciones(id),
    resultado                      TEXT NOT NULL CHECK (resultado IN ('Ganada','Perdida')),
    motivo                         TEXT,               -- obligatorio en el MVP; NULL en histórico sin motivo
    detalle                        TEXT,
    recuperada_tras_recordatorio   INTEGER NOT NULL DEFAULT 0 CHECK (recuperada_tras_recordatorio IN (0,1)),
    variante_recordatorio          TEXT,
    usuario_id                     INTEGER REFERENCES usuarios(id),
    origen                         TEXT NOT NULL CHECK (origen IN ('csv','mvp')),
    fecha                          TEXT NOT NULL
);
CREATE INDEX ix_cierres_resultado ON cierres(resultado, motivo);

CREATE TABLE ventas (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo          TEXT NOT NULL UNIQUE,              -- V001…
    cotizacion_id   INTEGER REFERENCES cotizaciones(id),
    fecha           TEXT NOT NULL,
    cliente_id      TEXT NOT NULL REFERENCES clientes(cliente_id),
    sku             TEXT NOT NULL REFERENCES productos(sku),
    cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
    valor_cop       INTEGER NOT NULL CHECK (valor_cop >= 0),
    origen          TEXT NOT NULL CHECK (origen IN ('csv','mvp'))
);
CREATE INDEX ix_ventas_cliente_fecha ON ventas(cliente_id, fecha);

-- ---------------------------------------------------------------------
-- 6. Relacionamiento: seguimientos (recordatorio / posventa) y notificaciones
-- ---------------------------------------------------------------------
CREATE TABLE seguimientos (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    cotizacion_id    INTEGER NOT NULL REFERENCES cotizaciones(id),
    cliente_id       TEXT NOT NULL REFERENCES clientes(cliente_id),
    tipo             TEXT NOT NULL CHECK (tipo IN ('recordatorio','posventa')),
    variante         TEXT NOT NULL CHECK (variante IN ('A','B')),
    programado_para  TEXT NOT NULL,
    estado           TEXT NOT NULL CHECK (estado IN ('programado','enviado','cancelado','fallido')),
    enviado_en       TEXT,
    nota             TEXT,
    token_baja       TEXT NOT NULL UNIQUE,
    creado_en        TEXT NOT NULL
);
CREATE INDEX ix_seg_estado_fecha ON seguimientos(estado, programado_para);
CREATE INDEX ix_seg_cotizacion ON seguimientos(cotizacion_id);

CREATE TABLE notificaciones (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    cotizacion_id   INTEGER REFERENCES cotizaciones(id),
    cliente_id      TEXT REFERENCES clientes(cliente_id),
    canal           TEXT NOT NULL CHECK (canal IN ('correo','make')),
    evento          TEXT NOT NULL,
    destinatario    TEXT,
    asunto          TEXT,
    estado          TEXT NOT NULL CHECK (estado IN ('enviado','fallido','contingencia')),
    error           TEXT,
    fecha           TEXT NOT NULL
);
CREATE INDEX ix_notif_cotizacion ON notificaciones(cotizacion_id);

-- ---------------------------------------------------------------------
-- 7. IA: instrucciones versionadas y base de conocimiento
-- ---------------------------------------------------------------------
CREATE TABLE prompts_ia (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre     TEXT NOT NULL,
    version    TEXT NOT NULL,
    texto      TEXT NOT NULL,
    activo     INTEGER NOT NULL DEFAULT 0 CHECK (activo IN (0,1)),
    creado_en  TEXT NOT NULL,
    UNIQUE (nombre, version)
);

CREATE TABLE base_conocimiento (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    pregunta   TEXT NOT NULL,
    respuesta  TEXT NOT NULL,
    sku        TEXT REFERENCES productos(sku),
    fuente     TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- 8. Histórico del caso (interacciones.csv y pqr.csv)
-- ---------------------------------------------------------------------
CREATE TABLE interacciones (
    interaccion_id             TEXT PRIMARY KEY,
    fecha                      TEXT,
    hora_entrada               TEXT,
    canal                      TEXT,
    cliente_id                 TEXT REFERENCES clientes(cliente_id),
    origen_contacto            TEXT,
    campana_id                 TEXT REFERENCES campanas(campana_id),
    asesor_id                  TEXT,
    motivo                     TEXT,
    cotizacion_id              INTEGER REFERENCES cotizaciones(id),
    sku_consultado             TEXT REFERENCES productos(sku),
    minutos_primera_respuesta  REAL,
    minutos_envio_precio       REAL,
    resultado                  TEXT
);
CREATE INDEX ix_inter_cliente ON interacciones(cliente_id);
CREATE INDEX ix_inter_cotizacion ON interacciones(cotizacion_id);

CREATE TABLE pqr (
    pqr_id            TEXT PRIMARY KEY,
    fecha             TEXT,
    cliente_id        TEXT REFERENCES clientes(cliente_id),
    venta_id          INTEGER REFERENCES ventas(id),
    cotizacion_id     INTEGER REFERENCES cotizaciones(id),
    sku               TEXT REFERENCES productos(sku),
    tipo              TEXT,
    canal             TEXT,
    descripcion       TEXT,
    estado            TEXT,
    dias_resolucion   INTEGER,
    responsable       TEXT
);
CREATE INDEX ix_pqr_cliente ON pqr(cliente_id);
