"""Tipos que comparten los lectores y el resto de la aplicación."""

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum


class Tipo(StrEnum):
    GASTO = "gasto"
    DEVOLUCION = "devolucion"
    INGRESO = "ingreso"


@dataclass(frozen=True)
class Movimiento:
    tipo: Tipo
    monto: Decimal
    moneda: str  # "PEN" o "USD"
    fecha: datetime  # siempre con zona horaria de Lima
    contraparte: str  # comercio o persona, tal como llega
    fuente: str  # "bcp", "io" o "yape"
    operacion: str | None = None  # el reporte de Yape no la incluye
    tarjeta: str | None = None  # últimos cuatro dígitos
    detalle: str | None = None

    @property
    def sin_hora(self) -> bool:
        """El estado de cuenta de iO solo da el día; se guarda como medianoche."""
        return self.fecha.time() == time()


@dataclass(frozen=True)
class PagoTarjeta:
    """Pago de una tarjeta de crédito. No es un gasto: las compras ya se contaron."""

    emisor: str  # "io" o "bcp"
    monto: Decimal
    moneda: str
    fecha: datetime


@dataclass(frozen=True)
class EstadoCuenta:
    emisor: str
    vence: date
    total: dict[str, Decimal]  # por moneda
    minimo: dict[str, Decimal]


@dataclass(frozen=True)
class Lectura:
    """Resultado de leer un correo.

    - Con `movimientos`: se entendió.
    - Con `tarjeta`: trae pagos o un estado de cuenta, que no son gastos.
    - Con `nota`: qué pasó con el PDF de un estado de cuenta.
    - Con `ignorado`: se entendió y no es un gasto.
    - Con `error`: va a "Por revisar". Nunca se descarta en silencio.
    """

    movimientos: tuple[Movimiento, ...] = ()
    tarjeta: tuple[PagoTarjeta | EstadoCuenta, ...] = ()
    nota: str | None = None
    ignorado: str | None = None
    error: str | None = None
