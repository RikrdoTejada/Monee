"""El gasto de los últimos meses y semanas."""

from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter

from ...dominio.tiempo import LIMA
from ...servicios.tendencias import por_mes, por_semana
from ..dependencias import Datos
from ..esquemas import SerieSalida, TendenciasSalida

rutas = APIRouter()


@rutas.get("/tendencias")
def tendencias(datos: Datos) -> TendenciasSalida:
    almacen, _ = datos
    hoy = datetime.now(LIMA).date()
    return TendenciasSalida(
        meses=SerieSalida(**asdict(por_mes(almacen, hoy))),
        semanas=SerieSalida(**asdict(por_semana(almacen, hoy))),
    )
