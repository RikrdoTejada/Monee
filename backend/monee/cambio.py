"""Consigue el tipo de cambio del dólar publicado por el BCRP.

Se usa el tipo de cambio de venta de la SBS (serie PD04640PD). Es una referencia: el banco
aplica el suyo, así que el monto en soles puede diferir un poco del estado de cuenta.
"""

import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation

import requests

from .almacen import DIAS_SIN_CAMBIO, Almacen
from .lectores.valores import LIMA

_URL = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PD04640PD/json"
_MESES = {
    mes: numero
    for numero, mes in enumerate(
        "ene feb mar abr may jun jul ago set oct nov dic".split(), start=1
    )
} | {"sep": 9}
_DIA = re.compile(r"(\d{1,2})\.([a-z]{3})\.(\d{2})", re.IGNORECASE)

_ULTIMA = "ultima_consulta_cambio"
_ESPERA = timedelta(hours=1)


class ErrorCambio(Exception):
    """El BCRP respondió algo que Monee no entiende."""


class Bcrp:
    def __init__(self, sesion: requests.Session | None = None) -> None:
        self._sesion = sesion or requests.Session()

    def ventas(self, desde: date, hasta: date) -> dict[date, Decimal]:
        """Tipos de cambio por día. Los días sin publicación no aparecen."""
        respuesta = self._sesion.get(f"{_URL}/{desde}/{hasta}/esp", timeout=30)
        respuesta.raise_for_status()
        try:
            periodos = respuesta.json()["periods"]
            return {
                _fecha(periodo["name"]): Decimal(periodo["values"][0])
                for periodo in periodos
                if periodo["values"][0] != "n.d."
            }
        except (ValueError, KeyError, IndexError, TypeError, InvalidOperation) as error:
            raise ErrorCambio(f"respuesta inesperada del BCRP: {type(error).__name__}") from error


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


def _fecha(texto: str) -> date:
    partes = _DIA.fullmatch(texto.strip())
    if not partes:
        raise ValueError("fecha desconocida")
    dia, mes, anio = partes.groups()
    return date(2000 + int(anio), _MESES[mes.lower()], int(dia))
