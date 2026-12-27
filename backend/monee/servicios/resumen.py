"""Los datos de la pantalla de inicio: el día, los medios de pago y los comercios del mes."""

import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from ..almacen.consultas import movimientos_del_mes
from ..dominio.nombres import clave, es_persona, palabras

DIAS = 7
MEDIOS = 3
COMERCIOS = 5
ULTIMOS = 5

Fila = dict[str, Any]


@dataclass(frozen=True)
class Dia:
    fecha: date
    centimos: int


@dataclass(frozen=True)
class Medio:
    fuente: str
    tarjeta: str | None
    detalle: str | None  # el medio escrito a mano
    centimos: int


@dataclass(frozen=True)
class Comercio:
    nombre: str
    compras: int
    centimos: int


@dataclass(frozen=True)
class Resumen:
    total_centimos: int
    promedio_dia_centimos: int
    dias: list[Dia]  # los últimos 7; el último es hoy
    mayor_hoy: Fila | None
    medios: list[Medio]
    comercios: list[Comercio]
    ultimos: list[Fila]


def resumir(db: sqlite3.Connection, hoy: date) -> Resumen:
    mes_anterior = hoy.replace(day=1) - timedelta(days=1)
    del_mes = movimientos_del_mes(db, f"{hoy:%Y-%m}")
    # Una compra en cuotas solo pertenece al día en que se hizo, el de su primera cuota.
    recientes = [
        m for m in del_mes + movimientos_del_mes(db, f"{mes_anterior:%Y-%m}") if m["cuota"] == 1
    ]
    total = sum(m["suma_centimos"] for m in del_mes)
    de_hoy = [m for m in recientes if _dia(m) == hoy and m["suma_centimos"] > 0]
    return Resumen(
        total_centimos=total,
        promedio_dia_centimos=round(total / hoy.day),
        dias=_por_dia(recientes, hoy),
        mayor_hoy=max(de_hoy, key=lambda m: m["suma_centimos"], default=None),
        medios=_medios(del_mes),
        comercios=_comercios(del_mes),
        ultimos=recientes[:ULTIMOS],
    )


def _dia(m: Fila) -> date:
    return date.fromisoformat(m["fecha"][:10])


def _por_dia(movimientos: Iterable[Fila], hoy: date) -> list[Dia]:
    suma: Counter = Counter()
    for m in movimientos:
        suma[_dia(m)] += m["suma_centimos"]
    fechas = (hoy - timedelta(days=n) for n in reversed(range(DIAS)))
    return [Dia(f, suma[f]) for f in fechas]


def _medios(movimientos: Iterable[Fila]) -> list[Medio]:
    suma: Counter = Counter()
    escrito: dict[tuple, str | None] = {}
    for m in movimientos:
        # En lo escrito a mano `detalle` es el medio; en Yape, el mensaje.
        detalle = m["detalle"] if m["fuente"] == "manual" else None
        medio = (m["fuente"], m["tarjeta"], palabras(detalle or ""))
        escrito.setdefault(medio, detalle)
        suma[medio] += m["suma_centimos"]
    return [
        Medio(medio[0], medio[1], escrito[medio], centimos)
        for medio, centimos in suma.most_common(MEDIOS)
        if centimos > 0
    ]


def _comercios(movimientos: Iterable[Fila]) -> list[Comercio]:
    """Los comercios con más compras hechas en el mes. No incluye pagos a personas."""
    compras: Counter = Counter()
    suma: Counter = Counter()
    nombres: dict[str, str] = {}
    for m in movimientos:
        dudoso = m["estado"] == "por_revisar" and m["posible_duplicado_de"]
        if m["tipo"] != "gasto" or m["cuota"] > 1 or m["estado"] == "no_cuenta" or dudoso:
            continue
        if es_persona(m["contraparte"]):
            continue
        comercio = clave(m["contraparte"])
        nombres.setdefault(comercio, m["contraparte"])  # el más reciente
        compras[comercio] += 1
        suma[comercio] += m["suma_centimos"]
    orden = sorted(compras, key=lambda c: (-compras[c], -suma[c], c))
    return [Comercio(nombres[c], compras[c], suma[c]) for c in orden[:COMERCIOS]]
