"""Guarda correos y movimientos en SQLite."""

import sqlite3
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .correo import Correo
from .duplicados import Parecido, comparar
from .lectores import leer_correo
from .modelos import Movimiento, Tipo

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
"""


class Almacen:
    def __init__(self, ruta: str | Path) -> None:
        self._db = sqlite3.connect(ruta)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.executescript(_ESQUEMA)

    def cerrar(self) -> None:
        self._db.close()

    def guardar(self, id_correo: str, original: bytes) -> Counter:
        """Procesa un correo una sola vez y cuenta qué pasó con sus movimientos."""
        with self._db:  # todo el correo se guarda, o nada
            if self.conoce(id_correo):
                return Counter(repetido=1)

            correo = Correo.desde_bytes(original)
            lectura = leer_correo(correo)
            estado = "revisar" if lectura.error else "ignorado" if lectura.ignorado else "leido"
            self._db.execute(
                "INSERT INTO correos VALUES (?, ?, ?, ?, ?, ?)",
                (id_correo, correo.remitente, correo.asunto, original, estado,
                 lectura.error or lectura.ignorado),
            )
            if estado != "leido":
                return Counter({estado: 1})
            return Counter(self._registrar(m, id_correo) for m in lectura.movimientos)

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
        return self._db.execute("SELECT * FROM movimientos ORDER BY fecha, id").fetchall()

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

        id_movimiento = self._db.execute(
            """INSERT INTO movimientos (tipo, centimos, moneda, fecha, contraparte, fuente,
                                        operacion, tarjeta, detalle, posible_duplicado_de)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (nuevo.tipo, _centimos(nuevo.monto), nuevo.moneda, nuevo.fecha.isoformat(),
             nuevo.contraparte, nuevo.fuente, nuevo.operacion, nuevo.tarjeta, nuevo.detalle,
             dudoso_de),
        ).lastrowid
        self._avisar(id_movimiento, id_correo, nuevo)
        return "dudoso" if dudoso_de else "nuevo"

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
