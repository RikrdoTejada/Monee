"""Lo que comparten las rutas."""

from collections.abc import Iterator
from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from ..almacen import Almacen
from ..dominio.tiempo import LIMA
from ..servicios.clasificacion import Clasificador


def _abrir(peticion: Request) -> Iterator[tuple[Almacen, Clasificador]]:
    almacen = Almacen(peticion.app.state.ruta)
    try:
        yield almacen, Clasificador(almacen, peticion.app.state.titular)
    finally:
        almacen.cerrar()


Datos = Annotated[tuple[Almacen, Clasificador], Depends(_abrir)]


def exigir_categoria(clasificador: Clasificador, id_categoria: int) -> None:
    if id_categoria not in {c["id"] for c in clasificador.categorias()}:
        raise HTTPException(422, "Esa categoría no existe")


def en_lima(fecha: datetime) -> datetime:
    return fecha.astimezone(LIMA) if fecha.tzinfo else fecha.replace(tzinfo=LIMA)
