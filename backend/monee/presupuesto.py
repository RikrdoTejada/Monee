"""Límites de gasto mensuales, el general y los de cada categoría.

Un límite rige desde el mes en que se guarda hasta que se cambia, así que los meses anteriores
conservan el que tenían.
"""

import sqlite3
from collections import Counter
from dataclasses import dataclass
from typing import Any

from .almacen import Almacen

_GENERAL = 0  # ninguna categoría tiene este id

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS limites (
    categoria_id INTEGER NOT NULL,  -- 0 es el límite general
    desde        TEXT NOT NULL,     -- AAAA-MM
    centimos     INTEGER,           -- NULL si desde ese mes ya no hay límite
    PRIMARY KEY (categoria_id, desde)
);
"""


@dataclass(frozen=True)
class Limites:
    general: int | None
    por_categoria: dict[int, int]


class Presupuesto:
    def __init__(self, almacen: Almacen) -> None:
        self._db: sqlite3.Connection = almacen.conexion
        self._db.executescript(_ESQUEMA)

    def limites(self, mes: str) -> Limites:
        """Los que rigen en `mes` (AAAA-MM)."""
        vigentes = {
            f["categoria_id"]: f["centimos"]
            for f in self._db.execute(
                "SELECT categoria_id, centimos FROM limites WHERE desde <= ? ORDER BY desde",
                (mes,),
            )
        }
        general = vigentes.pop(_GENERAL, None)
        return Limites(general, {c: v for c, v in vigentes.items() if v is not None})

    def guardar(self, nuevos: Limites, mes: str) -> None:
        """Reemplaza todos los límites desde `mes`. Los que no vienen se quitan."""
        actuales = self.limites(mes)
        ids = actuales.por_categoria.keys() | nuevos.por_categoria.keys()
        filas = [(_GENERAL, mes, nuevos.general)]
        filas += [(i, mes, nuevos.por_categoria.get(i)) for i in sorted(ids)]
        with self._db:
            self._db.executemany("INSERT OR REPLACE INTO limites VALUES (?, ?, ?)", filas)


def gasto_por_categoria(movimientos: list[dict[str, Any]]) -> Counter:
    """Suma lo del mes por categoría. En `None` queda lo que falta revisar."""
    total: Counter = Counter()
    for m in movimientos:
        total[m["categoria_id"]] += m["suma_centimos"]
    return total
