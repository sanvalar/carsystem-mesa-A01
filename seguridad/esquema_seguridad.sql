-- Tablas de seguridad para el MVP de Carsystem (SQLite).
-- Se ejecutan junto con el esquema del catálogo, en el primer arranque.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    correo        TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,                      -- nunca la contraseña
    rol           TEXT NOT NULL CHECK (rol IN ('cliente', 'asesor', 'gerencia')),
    activo        INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS solicitudes (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre               TEXT NOT NULL CHECK (length(nombre) BETWEEN 2 AND 100),
    correo               TEXT NOT NULL,
    tipo_cliente         TEXT NOT NULL CHECK (tipo_cliente IN ('Taller', 'Particular')),
    canal                TEXT NOT NULL CHECK (canal IN ('WhatsApp', 'Mostrador', 'Teléfono', 'Instagram', 'Correo', 'Web')),
    sku                  TEXT NOT NULL,
    cantidad             INTEGER NOT NULL CHECK (cantidad > 0),
    acepta_ley_1581      INTEGER NOT NULL CHECK (acepta_ley_1581 = 1),          -- obligatoria
    autoriza_seguimiento INTEGER NOT NULL DEFAULT 0 CHECK (autoriza_seguimiento IN (0, 1)), -- aparte y desmarcada
    creada_en            TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS auditoria (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    tabla          TEXT NOT NULL,
    registro_id    TEXT NOT NULL,
    campo          TEXT NOT NULL,
    valor_anterior TEXT,
    valor_nuevo    TEXT,
    usuario        TEXT NOT NULL,
    fecha_hora     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
