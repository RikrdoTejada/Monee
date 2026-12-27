"""Guarda correos y movimientos en SQLite."""

import sqlite3
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from .correo import Correo
from .duplicados import Parecido, comparar
from .lectores import leer_correo
from .lectores.tarjeta_io import COMPRAS_LEIDAS
from .modelos import EstadoCuenta, Lectura, Movimiento, PagoTarjeta, Tipo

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

# Los estados de cuenta de iO ya leídos. `motivo` dice qué pasó con su PDF.
_ESTADOS_IO = """
    estado = 'leido' AND remitente = 'notificaciones@io.pe'
    AND lower(asunto) LIKE '%estado de cuenta%'
"""

_PRIMER_DIA = "primer_dia"

# Un reporte de Yape puede traer meses anteriores a los que se quieren llevar. Se guardan, por si
# la fecha cambia, pero no se muestran. Lo escrito a mano siempre se ve.
EN_PERIODO = f"""
    (m.fuente = 'manual' OR m.fecha >= COALESCE(
        (SELECT valor FROM ajustes WHERE nombre = '{_PRIMER_DIA}'), ''))
"""


class Almacen:
    def __init__(self, ruta: str | Path, clave_io: str = "") -> None:
        """`clave_io` abre los PDF de iO. Solo hace falta para leer correos."""
        self._clave_io = clave_io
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
            lectura = leer_correo(correo, self._clave_io)
            estado = _estado(lectura)
            self._db.execute(
                "INSERT INTO correos VALUES (?, ?, ?, ?, ?, ?)",
                (id_correo, correo.remitente, correo.asunto, original, estado,
                 lectura.error or lectura.ignorado or lectura.nota),
            )
            if estado != "leido":
                return Counter({estado: 1})
            return self._registrar_lectura(lectura, id_correo)

    def releer_pendientes(self) -> Counter:
        """Vuelve a leer los correos por revisar, por si los lectores ya los entienden.

        También los de tarjetas que las primeras versiones ignoraban y los estados de cuenta cuyo
        PDF no se pudo leer.
        """
        total = Counter()
        with self._db:
            pendientes = self._db.execute(
                f"""SELECT id, original, estado FROM correos WHERE estado = 'revisar'
                    OR (estado = 'ignorado' AND motivo IN ('pago de tarjeta', 'estado de cuenta'))
                    OR ({_ESTADOS_IO} AND motivo IS NOT ?)""",
                (COMPRAS_LEIDAS,),
            ).fetchall()
            for fila in pendientes:
                lectura = leer_correo(Correo.desde_bytes(fila["original"]), self._clave_io)
                estado = _estado(lectura)
                self._db.execute(
                    "UPDATE correos SET estado = ?, motivo = ? WHERE id = ?",
                    (estado, lectura.error or lectura.ignorado or lectura.nota, fila["id"]),
                )
                if fila["estado"] == "leido" and lectura.nota != COMPRAS_LEIDAS:
                    continue  # sigue igual que antes
                if estado == "leido":
                    total.update(self._registrar_lectura(lectura, fila["id"]))
                else:
                    total[estado] += 1
        return total

    def pdf_sin_leer(self) -> list[str]:
        """Por qué no se leyeron las compras de algún estado de cuenta, sin repetir motivos."""
        return [fila["motivo"] for fila in self._db.execute(
            f"""SELECT DISTINCT motivo FROM correos
                WHERE {_ESTADOS_IO} AND motivo IS NOT NULL AND motivo <> ?""",
            (COMPRAS_LEIDAS,),
        )]

    def conoce(self, id_correo: str) -> bool:
        fila = self._db.execute("SELECT 1 FROM correos WHERE id = ?", (id_correo,)).fetchone()
        return fila is not None

    def leer_ajuste(self, nombre: str) -> str | None:
        fila = self._db.execute("SELECT valor FROM ajustes WHERE nombre = ?", (nombre,)).fetchone()
        return fila["valor"] if fila else None

    def guardar_ajuste(self, nombre: str, valor: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO ajustes VALUES (?, ?)", (nombre, valor))

    def empezar_en(self, dia: date) -> None:
        """Oculta los movimientos anteriores a ese día."""
        self.guardar_ajuste(_PRIMER_DIA, dia.isoformat())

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

    def corregir_manual(self, id_movimiento: int, nuevo: Movimiento) -> None:
        """Reemplaza un gasto escrito a mano. Quien llama comprueba que lo sea."""
        with self._db:
            self._db.execute(
                """UPDATE movimientos SET centimos = ?, moneda = ?, fecha = ?, contraparte = ?,
                                          detalle = ? WHERE id = ?""",
                (_centimos(nuevo.monto), nuevo.moneda, nuevo.fecha.isoformat(), nuevo.contraparte,
                 nuevo.detalle, id_movimiento),
            )

    def borrar_manual(self, id_movimiento: int) -> None:
        with self._db:
            # Lo que se creía un duplicado de este gasto deja de serlo.
            self._db.execute(
                "UPDATE movimientos SET posible_duplicado_de = NULL WHERE posible_duplicado_de = ?",
                (id_movimiento,),
            )
            for tabla in ("clasificaciones", "cuotas", "descripciones"):
                self._db.execute(f"DELETE FROM {tabla} WHERE movimiento_id = ?", (id_movimiento,))
            self._db.execute("DELETE FROM movimientos WHERE id = ?", (id_movimiento,))

    def describir(self, id_movimiento: int, texto: str) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO descripciones VALUES (?, ?)", (id_movimiento, texto)
            )

    def agregar_pago(self, pago: PagoTarjeta, id_correo: str | None = None) -> None:
        with self._db:
            self._guardar_pago(pago, id_correo)

    def _registrar_lectura(self, lectura: Lectura, id_correo: str) -> Counter:
        total = Counter(self._registrar(m, id_correo) for m in lectura.movimientos)
        for aviso in lectura.tarjeta:
            if isinstance(aviso, PagoTarjeta):
                self._guardar_pago(aviso, id_correo)
            else:
                self._guardar_estado_cuenta(aviso, id_correo)
            total["tarjeta"] += 1
        return total

    def _guardar_pago(self, pago: PagoTarjeta, id_correo: str | None) -> None:
        self._db.execute(
            """INSERT INTO pagos_tarjeta (emisor, centimos, moneda, fecha, correo_id)
               VALUES (?, ?, ?, ?, ?)""",
            (pago.emisor, _centimos(pago.monto), pago.moneda, pago.fecha.isoformat(), id_correo),
        )

    def _guardar_estado_cuenta(self, estado: EstadoCuenta, id_correo: str) -> None:
        montos = [
            _centimos(montos.get(moneda, Decimal(0)))
            for moneda in ("PEN", "USD")
            for montos in (estado.total, estado.minimo)
        ]
        self._db.execute(
            "INSERT OR REPLACE INTO estados_cuenta VALUES (?, ?, ?, ?, ?, ?, ?)",
            (estado.emisor, estado.vence.isoformat(), *montos, id_correo),
        )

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
               ORDER BY abs(julianday(substr(fecha, 1, 10)) - julianday(?)), id""",
            (_centimos(nuevo.monto), nuevo.moneda, nuevo.tipo,
             id_correo, nuevo.fuente, nuevo.operacion, nuevo.fecha.date().isoformat()),
        ).fetchall()

    def _completar(self, fila: sqlite3.Row, nuevo: Movimiento) -> None:
        self._db.execute(
            """UPDATE movimientos SET tarjeta = COALESCE(tarjeta, ?), detalle = COALESCE(detalle, ?)
               WHERE id = ?""",
            (nuevo.tarjeta, nuevo.detalle, fila["id"]),
        )
        if _a_movimiento(fila).sin_hora and not nuevo.sin_hora and fila["fuente"] == nuevo.fuente:
            # El estado de cuenta llegó antes que el correo de la compra, que sí da la hora.
            self._db.execute(
                "UPDATE movimientos SET fecha = ?, operacion = ? WHERE id = ?",
                (nuevo.fecha.isoformat(), nuevo.operacion, fila["id"]),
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
