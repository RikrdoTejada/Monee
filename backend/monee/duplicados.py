"""Decide si dos avisos describen el mismo movimiento.

Un pago con Yape puede llegar hasta tres veces: en el correo de Yape, en el de BCP
y en el reporte semanal. El reporte no trae número de operación.
"""

import re
import unicodedata
from enum import Enum

from .modelos import Movimiento

_PREFIJO = re.compile(r"^(?:PLIN\s*-|[A-Z0-9]{2,4}\s*\*)\s*")
_LARGO_MINIMO = 4


class Parecido(Enum):
    DISTINTO = 0
    DUDOSO = 1  # se guardan ambos y se pregunta en "Por revisar"
    IGUAL = 2


def comparar(a: Movimiento, b: Movimiento) -> Parecido:
    if (a.tipo, a.monto, a.moneda) != (b.tipo, b.monto, b.moneda):
        return Parecido.DISTINTO
    if a.fuente == b.fuente and a.operacion and b.operacion:
        return Parecido.IGUAL if a.operacion == b.operacion else Parecido.DISTINTO
    if not _misma_hora(a, b):
        return Parecido.DISTINTO
    return Parecido.IGUAL if _mismo_nombre(a.contraparte, b.contraparte) else Parecido.DUDOSO


def _misma_hora(a: Movimiento, b: Movimiento) -> bool:
    # Los correos solo dan el minuto; el reporte de Yape también da los segundos.
    if a.fecha.second and b.fecha.second:
        return a.fecha == b.fecha
    return a.fecha.replace(second=0) == b.fecha.replace(second=0)


def _mismo_nombre(a: str, b: str) -> bool:
    # Cada fuente recorta el nombre a su manera, así que basta con que uno empiece como el otro.
    corto, largo = sorted((_normalizar(a), _normalizar(b)), key=len)
    return len(corto) >= _LARGO_MINIMO and largo.startswith(corto)


def _normalizar(nombre: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", nombre.upper())
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]", "", _PREFIJO.sub("", sin_tildes))
