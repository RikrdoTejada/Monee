"""Trae de Gmail los correos que Monee todavía no conoce."""

from collections import Counter
from datetime import UTC, datetime, timedelta

from ..almacen import Almacen
from ..integraciones.gmail import Gmail
from ..lectores import REMITENTES

_ULTIMA = "ultima_sincronizacion"
# Se vuelve a mirar un poco hacia atrás por si un correo llegó con retraso.
# No cuesta casi nada: los correos conocidos no se descargan de nuevo.
_MARGEN = timedelta(days=2)


def sincronizar(gmail: Gmail, almacen: Almacen, inicio: datetime) -> Counter:
    """`inicio` es la fecha desde la que se leen correos la primera vez."""
    ahora = datetime.now(UTC)
    ultima = almacen.leer_ajuste(_ULTIMA)
    desde = datetime.fromisoformat(ultima) - _MARGEN if ultima else inicio

    total = Counter()
    for id_correo in gmail.buscar(REMITENTES, max(desde, inicio)):
        if not almacen.conoce(id_correo):
            total += almacen.guardar(id_correo, gmail.original(id_correo))

    # Solo se avanza si todo salió bien; si algo falla, el próximo intento repite el tramo.
    almacen.guardar_ajuste(_ULTIMA, ahora.isoformat())
    return total
