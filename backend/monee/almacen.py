"""Guarda correos y movimientos en SQLite."""

import sqlite3
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from .correo import Correo
from .duplicados import Parecido, comparar
from .lectores import leer_correo
from .modelos import Lectura, Movimiento, Tipo

_ESQUEMA = """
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
CREATE TABLE IF NOT EXISTS cambios (
    dia           TEXT PRIMARY KEY,
    millonesimas  INTEGER NOT NULL  -- soles por dólar, multiplicados por un millón
);
"""

# Un feriado largo no pasa de unos días. Con un cambio más antiguo es mejor no convertir.
DIAS_SIN_CAMBIO = 10

# El último cambio publicado hasta el día del movimiento, para que un domingo use el del viernes.
_CAMBIO_DEL_DIA = f"""
    SELECT millonesimas FROM cambios
    WHERE dia BETWEEN date(substr(m.fecha, 1, 10), '-{DIAS_SIN_CAMBIO} days')
                  AND substr(m.fecha, 1, 10)
    ORDER BY dia DESC LIMIT 1
"""

# Monto en soles de un movimiento `m`. Es NULL si aún no hay tipo de cambio.
CENTIMOS_PEN = f"""
    CASE m.moneda
        WHEN 'PEN' THEN m.centimos
        WHEN 'USD' THEN (m.centimos * ({_CAMBIO_DEL_DIA}) + 500000) / 1000000
    END
"""


class Almacen:
    def __init__(self, ruta: str | Path) -> None:
        # La API atiende una petición en varios hilos, pero nunca usa la conexión a la vez.
        self._db = sqlite3.connect(ruta, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.executescript(_ESQUEMA)

    @property
    def conexion(self) -> sqlite3.Connection:
        return self._db

    def cerrar(self) -> None:
        self._db.close()

    def copiar(self, ruta: str | Path) -> None:
        """Copia la base completa, aunque esté en uso."""
        destino = sqlite3.connect(ruta)
        try:
            self._db.backup(destino)
        finally:
            destino.close()

    def guardar(self, id_correo: str, original: bytes) -> Counter:
        """Procesa un correo una sola vez y cuenta qué pasó con sus movimientos."""
        with self._db:  # todo el correo se guarda, o nada
            if self.conoce(id_correo):
                return Counter(repetido=1)

            correo = Correo.desde_bytes(original)
            lectura = leer_correo(correo)
            estado = _estado(lectura)
            self._db.execute(
                "INSERT INTO correos VALUES (?, ?, ?, ?, ?, ?)",
                (id_correo, correo.remitente, correo.asunto, original, estado,
                 lectura.error or lectura.ignorado),
            )
            if estado != "leido":
                return Counter({estado: 1})
            return Counter(self._registrar(m, id_correo) for m in lectura.movimientos)

    def releer_pendientes(self) -> Counter:
        """Vuelve a leer los correos por revisar, por si los lectores ya los entienden."""
        total = Counter()
        with self._db:
            pendientes = self._db.execute(
                "SELECT id, original FROM correos WHERE estado = 'revisar'"
            ).fetchall()
            for fila in pendientes:
                lectura = leer_correo(Correo.desde_bytes(fila["original"]))
                estado = _estado(lectura)
                self._db.execute(
                    "UPDATE correos SET estado = ?, motivo = ? WHERE id = ?",
                    (estado, lectura.error or lectura.ignorado, fila["id"]),
                )
                if estado == "leido":
                    total.update(self._registrar(m, fila["id"]) for m in lectura.movimientos)
                else:
                    total[estado] += 1
        return total

    def conoce(self, id_correo: str) -> bool:
        fila = self._db.execute("SELECT 1 FROM correos WHERE id = ?", (id_correo,)).fetchone()
        return fila is not None

    def leer_ajuste(self, nombre: str) -> str | None:
        fila = self._db.execute("SELECT valor FROM ajustes WHERE nombre = ?", (nombre,)).fetchone()
        return fila["valor"] if fila else None

    def guardar_ajuste(self, nombre: str, valor: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO ajustes VALUES (?, ?)", (nombre, valor))

    def movimientos(self) -> list[sqlite3.Row]:
        """Incluye `centimos_pen`, el monto en soles. Es NULL si aún no hay tipo de cambio.

        Se calcula al leer: el monto original no se toca y, si el cambio del día se publica
        más tarde, el valor se corrige solo.
        """
        return self._db.execute(
            f"SELECT m.*, {CENTIMOS_PEN} AS centimos_pen FROM movimientos AS m ORDER BY fecha, id"
        ).fetchall()

    def guardar_cambios(self, ventas: dict[date, Decimal]) -> None:
        with self._db:
            self._db.executemany(
                "INSERT OR REPLACE INTO cambios VALUES (?, ?)",
                [(dia.isoformat(), int(venta * 1_000_000)) for dia, venta in ventas.items()],
            )

    def ultimo_dia_con_cambio(self) -> date | None:
        dia = self._db.execute("SELECT MAX(dia) FROM cambios").fetchone()[0]
        return date.fromisoformat(dia) if dia else None

    def primer_dia_sin_cambio(self) -> date | None:
        """Día del primer movimiento en dólares cuyo tipo de cambio falta o es provisional.

        Es provisional mientras no se publique el de ese día o el de uno posterior.
        """
        dia = self._db.execute(
            f"""SELECT MIN(substr(fecha, 1, 10)) FROM movimientos AS m
                WHERE moneda = 'USD'
                  AND (({_CAMBIO_DEL_DIA}) IS NULL
                       OR NOT EXISTS (SELECT 1 FROM cambios WHERE dia >= substr(m.fecha, 1, 10)))"""
        ).fetchone()[0]
        return date.fromisoformat(dia) if dia else None

    def agregar_manual(self, nuevo: Movimiento) -> int:
        """Guarda un gasto escrito a mano. No tiene correo que lo respalde."""
        with self._db:
            return self._insertar(nuevo)

    def _registrar(self, nuevo: Movimiento, id_correo: str) -> str:
        dudoso_de = None
        for fila in self._candidatos(nuevo, id_correo):
            parecido = comparar(nuevo, _a_movimiento(fila))
            if parecido is Parecido.IGUAL:
                self._completar(fila, nuevo)
                self._avisar(fila["id"], id_correo, nuevo)
                return "unido"
            if parecido is Parecido.DUDOSO:
                dudoso_de = dudoso_de or fila["id"]

        id_movimiento = self._insertar(nuevo, dudoso_de)
        self._avisar(id_movimiento, id_correo, nuevo)
        return "dudoso" if dudoso_de else "nuevo"

    def _insertar(self, nuevo: Movimiento, dudoso_de: int | None = None) -> int:
        return self._db.execute(
            """INSERT INTO movimientos (tipo, centimos, moneda, fecha, contraparte, fuente,
                                        operacion, tarjeta, detalle, posible_duplicado_de)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (nuevo.tipo, _centimos(nuevo.monto), nuevo.moneda, nuevo.fecha.isoformat(),
             nuevo.contraparte, nuevo.fuente, nuevo.operacion, nuevo.tarjeta, nuevo.detalle,
             dudoso_de),
        ).lastrowid

    def _candidatos(self, nuevo: Movimiento, id_correo: str) -> list[sqlite3.Row]:
        # Se descartan los movimientos que ya aparecieron en este mismo correo (dos filas de un
        # reporte son dos pagos) o que esta fuente ya avisó con otro número de operación.
        return self._db.execute(
            """SELECT * FROM movimientos AS m
               WHERE centimos = ? AND moneda = ? AND tipo = ?
                 AND NOT EXISTS (
                     SELECT 1 FROM avisos AS a
                     WHERE a.movimiento_id = m.id
                       AND (a.correo_id = ? OR (a.fuente = ? AND a.operacion <> ?)))
               ORDER BY id""",
            (_centimos(nuevo.monto), nuevo.moneda, nuevo.tipo,
             id_correo, nuevo.fuente, nuevo.operacion),
        ).fetchall()

    def _completar(self, fila: sqlite3.Row, nuevo: Movimiento) -> None:
        self._db.execute(
            """UPDATE movimientos SET tarjeta = COALESCE(tarjeta, ?), detalle = COALESCE(detalle, ?)
               WHERE id = ?""",
            (nuevo.tarjeta, nuevo.detalle, fila["id"]),
        )

    def _avisar(self, id_movimiento: int, id_correo: str, nuevo: Movimiento) -> None:
        self._db.execute(
            "INSERT INTO avisos VALUES (?, ?, ?, ?)",
            (id_movimiento, id_correo, nuevo.fuente, nuevo.operacion),
        )


def _estado(lectura: Lectura) -> str:
    return "revisar" if lectura.error else "ignorado" if lectura.ignorado else "leido"


def _centimos(monto: Decimal) -> int:
    return int((monto * 100).to_integral_value())


def _a_movimiento(fila: sqlite3.Row) -> Movimiento:
    return Movimiento(
        tipo=Tipo(fila["tipo"]),
        monto=Decimal(fila["centimos"]) / 100,
        moneda=fila["moneda"],
        fecha=datetime.fromisoformat(fila["fecha"]),
        contraparte=fila["contraparte"],
        fuente=fila["fuente"],
        operacion=fila["operacion"],
    )
