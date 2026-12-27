"""Todas las tablas. Se crean al abrir la base si no existen."""

ESQUEMA = """
CREATE TABLE IF NOT EXISTS correos (
    id        TEXT PRIMARY KEY,
    remitente TEXT NOT NULL,
    asunto    TEXT NOT NULL,
    original  BLOB NOT NULL,
    estado    TEXT NOT NULL CHECK (estado IN ('leido', 'ignorado', 'revisar')),
    motivo    TEXT
);
CREATE TABLE IF NOT EXISTS movimientos (
    id           INTEGER PRIMARY KEY,
    tipo         TEXT NOT NULL,
    centimos     INTEGER NOT NULL,
    moneda       TEXT NOT NULL,
    fecha        TEXT NOT NULL,
    contraparte  TEXT NOT NULL,
    fuente       TEXT NOT NULL,
    operacion    TEXT,
    tarjeta      TEXT,
    detalle      TEXT,
    posible_duplicado_de INTEGER REFERENCES movimientos (id)
);
CREATE INDEX IF NOT EXISTS movimientos_por_monto ON movimientos (centimos, moneda, tipo);
CREATE TABLE IF NOT EXISTS avisos (
    movimiento_id INTEGER NOT NULL REFERENCES movimientos (id),
    correo_id     TEXT NOT NULL REFERENCES correos (id),
    fuente        TEXT NOT NULL,
    operacion     TEXT,
    PRIMARY KEY (movimiento_id, correo_id)
);
CREATE TABLE IF NOT EXISTS ajustes (
    nombre TEXT PRIMARY KEY,
    valor  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pagos_tarjeta (
    id        INTEGER PRIMARY KEY,
    emisor    TEXT NOT NULL,
    centimos  INTEGER NOT NULL,
    moneda    TEXT NOT NULL,
    fecha     TEXT NOT NULL,
    correo_id TEXT REFERENCES correos (id)  -- NULL si se registró a mano
);
CREATE TABLE IF NOT EXISTS estados_cuenta (
    emisor     TEXT NOT NULL,
    vence      TEXT NOT NULL,
    total_pen  INTEGER NOT NULL,
    minimo_pen INTEGER NOT NULL,
    total_usd  INTEGER NOT NULL,
    minimo_usd INTEGER NOT NULL,
    correo_id  TEXT NOT NULL REFERENCES correos (id),
    PRIMARY KEY (emisor, vence)
);
CREATE TABLE IF NOT EXISTS cambios (
    dia           TEXT PRIMARY KEY,
    millonesimas  INTEGER NOT NULL  -- soles por dólar, multiplicados por un millón
);
-- Solo las compras en más de una cuota.
CREATE TABLE IF NOT EXISTS cuotas (
    movimiento_id INTEGER PRIMARY KEY REFERENCES movimientos (id),
    numero        INTEGER NOT NULL CHECK (numero BETWEEN 2 AND 36)
);
-- Solo lo que escribió el usuario. El mensaje de Yape queda intacto en movimientos.detalle.
CREATE TABLE IF NOT EXISTS descripciones (
    movimiento_id INTEGER PRIMARY KEY REFERENCES movimientos (id),
    texto         TEXT NOT NULL  -- vacío si borró el mensaje de Yape
);
CREATE TABLE IF NOT EXISTS categorias (
    id     INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE
);
-- exacta = 1: lo que clasificó el usuario; se compara el nombre completo del comercio.
-- exacta = 0: reglas iniciales; basta con que el nombre contenga esas palabras.
CREATE TABLE IF NOT EXISTS reglas (
    texto        TEXT NOT NULL,
    exacta       INTEGER NOT NULL,
    categoria_id INTEGER NOT NULL REFERENCES categorias (id),
    PRIMARY KEY (texto, exacta)
);
-- categoria_id es NULL si el movimiento no cuenta como gasto.
CREATE TABLE IF NOT EXISTS clasificaciones (
    movimiento_id INTEGER PRIMARY KEY REFERENCES movimientos (id),
    categoria_id  INTEGER REFERENCES categorias (id),
    origen        TEXT NOT NULL CHECK (origen IN ('usuario', 'regla'))
);
CREATE TABLE IF NOT EXISTS tarjetas (
    emisor         TEXT PRIMARY KEY,  -- una tarjeta de crédito por banco
    nombre         TEXT NOT NULL,
    ultimos4       TEXT,              -- en BCP distingue el crédito del débito
    linea_centimos INTEGER NOT NULL,
    dia_cierre     INTEGER NOT NULL CHECK (dia_cierre BETWEEN 1 AND 31),
    dia_pago       INTEGER NOT NULL CHECK (dia_pago BETWEEN 1 AND 31),
    deuda_centimos INTEGER NOT NULL,
    deuda_al       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS limites (
    categoria_id INTEGER NOT NULL,  -- 0 es el límite general
    desde        TEXT NOT NULL,     -- AAAA-MM
    centimos     INTEGER,           -- NULL si desde ese mes ya no hay límite
    PRIMARY KEY (categoria_id, desde)
);
"""
