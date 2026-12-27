"""Consigue el tipo de cambio del dólar publicado por el BCRP.

Se usa el tipo de cambio de venta de la SBS (serie PD04640PD). Es una referencia: el banco
aplica el suyo, así que el monto en soles puede diferir un poco del estado de cuenta.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

import requests

from ..dominio.tiempo import MESES

_URL = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PD04640PD/json"
_DIA = re.compile(r"(\d{1,2})\.([a-z]{3})\.(\d{2})", re.IGNORECASE)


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


def _fecha(texto: str) -> date:
    partes = _DIA.fullmatch(texto.strip())
    if not partes:
        raise ValueError("fecha desconocida")
    dia, mes, anio = partes.groups()
    return date(2000 + int(anio), MESES[mes.lower()], int(dia))
