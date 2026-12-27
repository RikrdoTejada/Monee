"""Un módulo por grupo de operaciones."""

from . import categorias, movimientos, presupuesto, resumen, tarjetas, tendencias

_MODULOS = (categorias, movimientos, presupuesto, resumen, tarjetas, tendencias)
TODAS = [m.rutas for m in _MODULOS]
