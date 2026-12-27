"""Mantiene al día el tipo de cambio de los movimientos en dólares."""

from datetime import UTC, datetime, timedelta

from ..almacen import Almacen
from ..almacen.sql import DIAS_SIN_CAMBIO
from ..dominio.tiempo import LIMA
from ..integraciones.bcrp import Bcrp

_ULTIMA = "ultima_consulta_cambio"
_ESPERA = timedelta(hours=1)


def actualizar_cambio(bcrp: Bcrp, almacen: Almacen) -> None:
    """Pide los tipos de cambio que falten. Si no hay dólares pendientes, no consulta nada."""
    pendiente = almacen.primer_dia_sin_cambio()
    if pendiente is None:
        return

    # El cambio del día sale por la noche y no hay los fines de semana: basta mirar cada hora.
    ahora = datetime.now(UTC)
    ultima = almacen.leer_ajuste(_ULTIMA)
    if ultima and ahora - datetime.fromisoformat(ultima) < _ESPERA:
        return

    # Se empieza, como muy tarde, en el último día guardado para no dejar huecos.
    desde = pendiente - timedelta(days=DIAS_SIN_CAMBIO)
    ultimo_guardado = almacen.ultimo_dia_con_cambio()
    if ultimo_guardado:
        desde = min(desde, ultimo_guardado)

    almacen.guardar_cambios(bcrp.ventas(desde, ahora.astimezone(LIMA).date()))
    almacen.guardar_ajuste(_ULTIMA, ahora.isoformat())
