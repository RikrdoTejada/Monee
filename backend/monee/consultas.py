"""Lecturas que combinan movimientos, categorías y tipo de cambio."""

import sqlite3
from typing import Any

from .almacen import CENTIMOS_PEN, EN_PERIODO

_MOVIMIENTOS = f"""
    SELECT m.*, {CENTIMOS_PEN} AS centimos_pen, c.categoria_id,
           COALESCE(q.numero, 1) AS cuotas,
           -- En un gasto manual, `detalle` es el medio de pago; en Yape, el mensaje.
           NULLIF(COALESCE(d.texto, CASE WHEN m.fuente <> 'manual' THEN m.detalle END), '')
               AS descripcion,
           m.fuente = 'manual'
               AND NOT EXISTS (SELECT 1 FROM avisos AS a WHERE a.movimiento_id = m.id)
               AS editable,
           CASE
               WHEN m.tipo = 'ingreso' THEN 'no_cuenta'
               WHEN c.movimiento_id IS NULL THEN 'por_revisar'
               WHEN c.categoria_id IS NULL THEN 'no_cuenta'
               ELSE 'clasificado'
           END AS estado
    FROM movimientos AS m
    LEFT JOIN clasificaciones AS c ON c.movimiento_id = m.id
    LEFT JOIN cuotas AS q ON q.movimiento_id = m.id
    LEFT JOIN descripciones AS d ON d.movimiento_id = m.id
"""


# Cuántos meses pasaron desde la compra hasta el mes pedido.
# Las fechas se guardan en hora de Lima, así que basta leer el año y el mes del texto.
_MESES_DESDE_LA_COMPRA = """
    (:anio - CAST(substr(m.fecha, 1, 4) AS INTEGER)) * 12
    + :mes - CAST(substr(m.fecha, 6, 2) AS INTEGER)
"""


def movimientos_del_mes(db: sqlite3.Connection, mes: str) -> list[dict[str, Any]]:
    """Lo que cuenta en `mes` (AAAA-MM), del más reciente al más antiguo.

    Una compra en cuotas aparece en cada mes que le toca, desde el de la compra: `cuota` dice
    cuál es, `centimos_mes` cuánto vale y `suma_centimos` cuánto aporta al total.
    """
    anio, numero_mes = map(int, mes.split("-"))
    filas = db.execute(
        f"""{_MOVIMIENTOS}
            WHERE {_MESES_DESDE_LA_COMPRA} BETWEEN 0 AND COALESCE(q.numero, 1) - 1
              AND {EN_PERIODO}
            ORDER BY m.fecha DESC, m.id DESC""",
        {"anio": anio, "mes": numero_mes},
    ).fetchall()
    return [_en_el_mes(dict(fila), anio, numero_mes) for fila in filas]


def _en_el_mes(m: dict[str, Any], anio: int, mes: int) -> dict[str, Any]:
    cuota = (anio - int(m["fecha"][:4])) * 12 + mes - int(m["fecha"][5:7]) + 1
    total = m["centimos_pen"]
    centimos = None if total is None else monto_cuota(total, m["cuotas"], cuota)
    return m | {"cuota": cuota, "centimos_mes": centimos, "suma_centimos": _suma(m, centimos)}


def monto_cuota(total: int, cuotas: int, cuota: int) -> int:
    """La primera cuota lleva los céntimos que sobran al dividir."""
    base, resto = divmod(total, cuotas)
    return base + (resto if cuota == 1 else 0)


def movimiento(db: sqlite3.Connection, id_movimiento: int) -> sqlite3.Row | None:
    return db.execute(f"{_MOVIMIENTOS} WHERE m.id = ?", (id_movimiento,)).fetchone()


def _suma(m: dict[str, Any], centimos: int | None) -> int:
    """Lo que aporta al total del mes. Las devoluciones restan.

    Lo que está por revisar ya cuenta, salvo un posible duplicado: sumarlo inflaría el total.
    """
    dudoso = m["estado"] == "por_revisar" and m["posible_duplicado_de"]
    if centimos is None or m["estado"] == "no_cuenta" or dudoso:
        return 0
    return -centimos if m["tipo"] == "devolucion" else centimos
