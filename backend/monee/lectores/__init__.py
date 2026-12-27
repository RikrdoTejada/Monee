"""Un lector por fuente. Para sumar un banco, crea su módulo y agrégalo a `_LECTORES`."""

from ..dominio.modelos import Lectura
from . import bcp, tarjeta_io, yape
from .correo import Correo
from .valores import FormatoDesconocido

_LECTORES = {modulo.REMITENTE: modulo.leer for modulo in (bcp, tarjeta_io, yape)}
REMITENTES = tuple(_LECTORES)


def leer_correo(correo: Correo, clave_io: str = "") -> Lectura:
    lector = _LECTORES.get(correo.remitente)
    if lector is None:
        return Lectura(ignorado="remitente que Monee no sigue")
    try:
        if lector is tarjeta_io.leer:
            return lector(correo, clave_io)
        return lector(correo)
    except FormatoDesconocido as error:
        return Lectura(error=str(error))
    except Exception as error:  # un correo raro no debe frenar a los demás
        return Lectura(error=f"error inesperado: {type(error).__name__}")
