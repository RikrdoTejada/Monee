"""Lecturas que combinan movimientos, categorías y tipo de cambio."""

import sqlite3

from .almacen import CENTIMOS_PEN

_MOVIMIENTOS = f"""
    SELECT m.*, {CENTIMOS_PEN} AS centimos_pen, c.categoria_id,
           CASE
               WHEN m.tipo = 'ingreso' THEN 'no_cuenta'
               WHEN c.movimiento_id IS NULL THEN 'por_revisar'
               WHEN c.categoria_id IS NULL THEN 'no_cuenta'
               ELSE 'clasificado'
           END AS estado
    FROM movimientos AS m
    LEFT JOIN clasificaciones AS c ON c.movimiento_id = m.id
"""


def movimientos_del_mes(db: sqlite3.Connection, mes: str) -> list[sqlite3.Row]:
    """`mes` tiene la forma AAAA-MM. Del más reciente al más antiguo."""
    # Las fechas se guardan en hora de Lima, así que basta comparar el texto.
    return db.execute(
        f"{_MOVIMIENTOS} WHERE substr(m.fecha, 1, 7) = ? ORDER BY m.fecha DESC, m.id DESC", (mes,)
    ).fetchall()


def movimiento(db: sqlite3.Connection, id_movimiento: int) -> sqlite3.Row | None:
    return db.execute(f"{_MOVIMIENTOS} WHERE m.id = ?", (id_movimiento,)).fetchone()


def total_gastado(movimientos: list[sqlite3.Row]) -> int:
    """Suma en céntimos de sol. Las devoluciones restan.

    Lo que está por revisar ya cuenta, salvo un posible duplicado: sumarlo inflaría el total.
    """
    return sum(
        -m["centimos_pen"] if m["tipo"] == "devolucion" else m["centimos_pen"]
        for m in movimientos
        if m["estado"] == "clasificado"
        or (m["estado"] == "por_revisar" and not m["posible_duplicado_de"])
        if m["centimos_pen"] is not None
    )
