"""Decide si dos avisos describen el mismo movimiento.

Un pago con Yape puede llegar hasta tres veces: en el correo de Yape, en el de BCP
y en el reporte semanal. El reporte no trae número de operación. Una compra con iO puede llegar
por correo y en el estado de cuenta, que solo da el día.
"""

from enum import Enum

from .modelos import Movimiento
from .nombres import sin_prefijo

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
    if a.sin_hora or b.sin_hora:
        return _comparar_por_dia(a, b)
    if not _misma_hora(a, b):
        return Parecido.DISTINTO
    return Parecido.IGUAL if _mismo_nombre(a.contraparte, b.contraparte) else Parecido.DUDOSO


def _comparar_por_dia(a: Movimiento, b: Movimiento) -> Parecido:
    # Solo se confunde con otro aviso de la misma tarjeta o con lo que se escribió a mano.
    if a.fuente != b.fuente and "manual" not in (a.fuente, b.fuente):
        return Parecido.DISTINTO
    dias = abs((a.fecha.date() - b.fecha.date()).days)
    mismo_nombre = _mismo_nombre(a.contraparte, b.contraparte)
    if dias == 0:
        return Parecido.IGUAL if mismo_nombre else Parecido.DUDOSO
    # Una compra de noche podría figurar al día siguiente. Entre dos estados de cuenta, no.
    if dias == 1 and mismo_nombre and not (a.sin_hora and b.sin_hora):
        return Parecido.DUDOSO
    return Parecido.DISTINTO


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
    return sin_prefijo(nombre).replace(" ", "")
