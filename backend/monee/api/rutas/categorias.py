"""Categorías."""

from fastapi import APIRouter

from ..dependencias import Datos
from ..esquemas import CategoriaSalida

rutas = APIRouter()


@rutas.get("/categorias")
def categorias(datos: Datos) -> list[CategoriaSalida]:
    _, clasificador = datos
    return [CategoriaSalida(**dict(c)) for c in clasificador.categorias()]
