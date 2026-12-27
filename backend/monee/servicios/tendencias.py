"""Cuánto se gastó en cada uno de los últimos meses y semanas, en total y por categoría."""

from calendar import monthrange
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from ..almacen import Almacen
from ..almacen.consultas import movimientos_del_mes
from .presupuesto import Presupuesto, gasto_por_categoria

MESES = 6
SEMANAS = 8

Fila = dict[str, Any]


@dataclass(frozen=True)
class Gasto:
    total_centimos: int
    categorias: dict[int, int]  # sin lo que está por revisar, que sí cuenta en el total


@dataclass(frozen=True)
class Periodo:
    desde: date
    hasta: date
    gasto: Gasto
    limite_centimos: int | None = None
    limites: dict[int, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Serie:
    periodos: list[Periodo]  # del más antiguo al que está en curso
    # Lo que se llevaba en el periodo anterior a esta misma altura. None si no hay datos de él.
    antes: Gasto | None


def por_mes(almacen: Almacen, hoy: date) -> Serie:
    """Cada cuota cuenta en su mes, igual que en el presupuesto."""
    presupuesto = Presupuesto(almacen)
    periodos, filas = [], []
    for inicio in _ultimos_meses(hoy, MESES):
        mes = f"{inicio:%Y-%m}"
        del_mes = movimientos_del_mes(almacen.conexion, mes)
        limites = presupuesto.limites(mes)
        fin = inicio.replace(day=monthrange(inicio.year, inicio.month)[1])
        periodos.append(
            Periodo(inicio, fin, _gasto(del_mes), limites.general, limites.por_categoria)
        )
        filas.append(del_mes)
    es_fin_de_mes = hoy == periodos[-1].hasta
    # Una cuota de un mes anterior se cobra desde el día 1.
    a_esta_altura = [
        m for m in filas[-2] if es_fin_de_mes or m["cuota"] > 1 or _dia(m).day <= hoy.day
    ]
    return _serie(periodos, filas, a_esta_altura)


def por_semana(almacen: Almacen, hoy: date) -> Serie:
    """De lunes a domingo. Una compra en cuotas solo suma la primera, el día en que se hizo."""
    lunes = hoy - timedelta(days=hoy.weekday())
    inicios = [lunes - timedelta(weeks=n) for n in reversed(range(SEMANAS))]
    meses = {f"{inicio + timedelta(days=n):%Y-%m}" for inicio in inicios for n in (0, 6)}
    compras = [
        m
        for mes in sorted(meses)
        for m in movimientos_del_mes(almacen.conexion, mes)
        if m["cuota"] == 1
    ]
    periodos, filas = [], []
    for inicio in inicios:
        fin = inicio + timedelta(days=6)
        de_la_semana = [m for m in compras if inicio <= _dia(m) <= fin]
        periodos.append(Periodo(inicio, fin, _gasto(de_la_semana)))
        filas.append(de_la_semana)
    a_esta_altura = [m for m in filas[-2] if _dia(m) <= hoy - timedelta(weeks=1)]
    return _serie(periodos, filas, a_esta_altura)


def _serie(periodos: list[Periodo], filas: list[list[Fila]], a_esta_altura: list[Fila]) -> Serie:
    """Quita los periodos anteriores al primer gasto: no son meses sin gastar, faltan datos."""
    con_gastos = (i for i, f in enumerate(filas) if any(m["suma_centimos"] for m in f))
    primero = min(next(con_gastos, len(filas)), len(filas) - 1)
    hay_anterior = primero < len(filas) - 1
    return Serie(periodos[primero:], _gasto(a_esta_altura) if hay_anterior else None)


def _gasto(movimientos: Iterable[Fila]) -> Gasto:
    suma: Counter = gasto_por_categoria(movimientos)
    return Gasto(suma.total(), {c: v for c, v in suma.items() if c is not None and v})


def _ultimos_meses(hoy: date, cuantos: int) -> list[date]:
    meses = [hoy.replace(day=1)]
    while len(meses) < cuantos:
        meses.insert(0, (meses[0] - timedelta(days=1)).replace(day=1))
    return meses


def _dia(m: Fila) -> date:
    return date.fromisoformat(m["fecha"][:10])
