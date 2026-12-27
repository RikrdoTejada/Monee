"""Un módulo por grupo de operaciones."""

from . import categorias, movimientos, presupuesto, resumen, tarjetas

TODAS = [m.rutas for m in (categorias, movimientos, presupuesto, resumen, tarjetas)]
