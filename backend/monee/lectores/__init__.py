"""Un lector por fuente. Para sumar un banco, crea su módulo y agrégalo a `_LECTORES`."""

from ..correo import Correo
from ..modelos import Lectura
from . import bcp, tarjeta_io, yape
from .valores import FormatoDesconocido

_LECTORES = {modulo.REMITENTE: modulo.leer for modulo in (bcp, tarjeta_io, yape)}
REMITENTES = tuple(_LECTORES)


def leer_correo(correo: Correo) -> Lectura:
    lector = _LECTORES.get(correo.remitente)
    if lector is None:
        return Lectura(ignorado="remitente que Monee no sigue")
    try:
        return lector(correo)
    except FormatoDesconocido as error:
        return Lectura(error=str(error))
