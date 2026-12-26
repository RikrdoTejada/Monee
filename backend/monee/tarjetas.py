"""Línea disponible, fechas y pagos de las tarjetas de crédito.

El banco no publica la deuda, así que se calcula: la deuda que escribió el usuario, más las
compras posteriores, menos los pagos. El usuario puede corregirla cuando quiera.
"""

import calendar
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .almacen import CENTIMOS_PEN, Almacen

EMISORES = ("io", "bcp")

_ESQUEMA = """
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
-- Solo las compras en más de una cuota.
CREATE TABLE IF NOT EXISTS cuotas (
    movimiento_id INTEGER PRIMARY KEY REFERENCES movimientos (id),
    numero        INTEGER NOT NULL CHECK (numero BETWEEN 2 AND 36)
);
"""

# Un movimiento es de la tarjeta si su correo lo dice, aunque Yape haya avisado primero.
# No se suman los ingresos ni los posibles duplicados sin resolver o descartados.
_COMPRAS = f"""
    SELECT m.id, m.tipo, m.fecha, {CENTIMOS_PEN} AS centimos_pen, COALESCE(q.numero, 1) AS cuotas
    FROM movimientos AS m
    LEFT JOIN cuotas AS q ON q.movimiento_id = m.id
    LEFT JOIN clasificaciones AS c ON c.movimiento_id = m.id
    WHERE m.tipo <> 'ingreso'
      AND EXISTS (SELECT 1 FROM avisos AS a WHERE a.movimiento_id = m.id AND a.fuente = :emisor)
      AND (:ultimos4 IS NULL OR m.tarjeta = :ultimos4)
      AND NOT (m.posible_duplicado_de IS NOT NULL AND c.categoria_id IS NULL)
"""


@dataclass(frozen=True)
class Configuracion:
    emisor: str
    nombre: str
    ultimos4: str | None
    linea_centimos: int
    dia_cierre: int
    dia_pago: int
    deuda_centimos: int


@dataclass(frozen=True)
class Cobro:
    """Lo que se paga por un ciclo de facturación."""

    cierre: date
    vence: date
    centimos_pen: int
    centimos_usd: int  # iO cobra los dólares aparte; en un estimado ya van sumados en soles
    estimado: bool  # False si viene del estado de cuenta
    pagado: bool


@dataclass(frozen=True)
class Resumen:
    configuracion: Configuracion
    deuda_centimos: int
    disponible_centimos: int
    ultimo: Cobro  # el ciclo ya cerrado
    en_curso: Cobro
    compras_sin_convertir: int  # dólares que aún no tienen tipo de cambio


class Tarjetas:
    def __init__(self, almacen: Almacen) -> None:
        self._db = almacen.conexion
        self._db.executescript(_ESQUEMA)

    def configurar(self, c: Configuracion, ahora: datetime) -> None:
        """Crea la tarjeta o la corrige. La deuda indicada es la de este momento."""
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO tarjetas VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (c.emisor, c.nombre, c.ultimos4, c.linea_centimos, c.dia_cierre, c.dia_pago,
                 c.deuda_centimos, ahora.isoformat()),
            )

    def fijar_cuotas(self, id_movimiento: int, numero: int) -> None:
        with self._db:
            self._db.execute("DELETE FROM cuotas WHERE movimiento_id = ?", (id_movimiento,))
            if numero > 1:
                self._db.execute("INSERT INTO cuotas VALUES (?, ?)", (id_movimiento, numero))

    def existe(self, emisor: str) -> bool:
        return self._db.execute(
            "SELECT 1 FROM tarjetas WHERE emisor = ?", (emisor,)
        ).fetchone() is not None

    def resumenes(self, ahora: datetime) -> list[Resumen]:
        filas = self._db.execute("SELECT * FROM tarjetas ORDER BY nombre").fetchall()
        return [self._resumir(fila, ahora) for fila in filas]

    def _resumir(self, t: sqlite3.Row, ahora: datetime) -> Resumen:
        todas = self._db.execute(
            _COMPRAS, {"emisor": t["emisor"], "ultimos4": t["ultimos4"]}
        ).fetchall()
        compras = [c for c in todas if c["centimos_pen"] is not None]
        pagos = self._pagos(t["emisor"])

        desde = datetime.fromisoformat(t["deuda_al"])
        deuda = (
            t["deuda_centimos"]
            + sum(_con_signo(c) for c in compras if _fecha(c) > desde)
            - sum(p["centimos_pen"] or 0 for p in pagos if _fecha(p) > desde)
        )

        hoy = ahora.date()
        cierre = proximo(t["dia_cierre"], hoy)
        anterior = previo(t["dia_cierre"], cierre)
        return Resumen(
            configuracion=Configuracion(
                **{campo: t[campo] for campo in Configuracion.__dataclass_fields__}
            ),
            deuda_centimos=deuda,
            disponible_centimos=t["linea_centimos"] - deuda,
            ultimo=self._cobro(t, anterior, compras, pagos),
            en_curso=self._cobro(t, cierre, compras, pagos),
            compras_sin_convertir=len(todas) - len(compras),
        )

    def _cobro(self, t: sqlite3.Row, cierre: date, compras: list, pagos: list) -> Cobro:
        siguiente = proximo(t["dia_cierre"], cierre + timedelta(days=1))
        estado = self._db.execute(
            """SELECT * FROM estados_cuenta WHERE emisor = ? AND vence > ? AND vence <= ?
               ORDER BY vence LIMIT 1""",
            (t["emisor"], cierre.isoformat(), siguiente.isoformat()),
        ).fetchone()
        if estado:
            vence = date.fromisoformat(estado["vence"])
            pen, usd = estado["total_pen"], estado["total_usd"]
        else:
            vence = proximo(t["dia_pago"], cierre + timedelta(days=1))
            pen, usd = max(0, sum(_parte(c, t["dia_cierre"], cierre) for c in compras)), 0

        def pagado_en(moneda: str) -> int:
            return sum(
                p["centimos"] for p in pagos
                if p["moneda"] == moneda and cierre < _fecha(p).date() <= siguiente
            )

        return Cobro(
            cierre=cierre, vence=vence, centimos_pen=pen, centimos_usd=usd,
            estimado=estado is None,
            pagado=pen + usd > 0 and pagado_en("PEN") >= pen and pagado_en("USD") >= usd,
        )

    def _pagos(self, emisor: str) -> list[sqlite3.Row]:
        return self._db.execute(
            f"SELECT m.*, {CENTIMOS_PEN} AS centimos_pen FROM pagos_tarjeta AS m WHERE emisor = ?",
            (emisor,),
        ).fetchall()


def proximo(dia: int, desde: date) -> date:
    """La primera fecha con ese día, contando `desde`. El 31 pasa a ser el fin de mes."""
    fecha = _en_mes(desde.year, desde.month, dia)
    if fecha >= desde:
        return fecha
    return _en_mes(desde.year + desde.month // 12, desde.month % 12 + 1, dia)


def previo(dia: int, cierre: date) -> date:
    """El cierre del mes anterior."""
    fin_anterior = cierre.replace(day=1) - timedelta(days=1)
    return _en_mes(fin_anterior.year, fin_anterior.month, dia)


def _en_mes(anio: int, mes: int, dia: int) -> date:
    return date(anio, mes, min(dia, calendar.monthrange(anio, mes)[1]))


def _parte(compra: sqlite3.Row, dia_cierre: int, cierre: date) -> int:
    """Cuánto de una compra se cobra en ese cierre. La primera cuota va en el primero."""
    primero = proximo(dia_cierre, _fecha(compra).date())
    cuota = (cierre.year - primero.year) * 12 + cierre.month - primero.month
    n = compra["cuotas"]
    if not 0 <= cuota < n:
        return 0
    base, resto = divmod(compra["centimos_pen"], n)
    parte = base + (resto if cuota == 0 else 0)
    return -parte if compra["tipo"] == "devolucion" else parte


def _con_signo(compra: sqlite3.Row) -> int:
    return -compra["centimos_pen"] if compra["tipo"] == "devolucion" else compra["centimos_pen"]


def _fecha(fila: sqlite3.Row) -> datetime:
    return datetime.fromisoformat(fila["fecha"])
