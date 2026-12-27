"""Categorías y las reglas que las asignan."""

from fastapi import APIRouter, HTTPException

from ...servicios.categorias import Categorias, NoExiste, Repetido
from ..dependencias import Datos, exigir_categoria
from ..esquemas import CategoriaNueva, CategoriaSalida, Regla, ReglaNueva

rutas = APIRouter()


@rutas.get("/categorias")
def categorias(datos: Datos) -> list[CategoriaSalida]:
    _, clasificador = datos
    return [CategoriaSalida(**dict(c)) for c in clasificador.categorias()]


@rutas.post("/categorias", status_code=201)
def crear(datos: Datos, entrada: CategoriaNueva) -> CategoriaSalida:
    try:
        id_categoria = Categorias(datos[0]).crear(entrada.nombre)
    except Repetido as error:
        raise HTTPException(409, "Ya existe esa categoría") from error
    return CategoriaSalida(id=id_categoria, nombre=entrada.nombre)


@rutas.put("/categorias/{id_categoria}", status_code=204)
def renombrar(datos: Datos, id_categoria: int, entrada: CategoriaNueva) -> None:
    almacen, clasificador = datos
    exigir_categoria(clasificador, id_categoria)
    try:
        Categorias(almacen).renombrar(id_categoria, entrada.nombre)
    except Repetido as error:
        raise HTTPException(409, "Ya existe esa categoría") from error


@rutas.delete("/categorias/{id_categoria}", status_code=204)
def borrar(datos: Datos, id_categoria: int, destino: int) -> None:
    """`destino` es la categoría que recibe sus gastos y reglas."""
    almacen, clasificador = datos
    exigir_categoria(clasificador, id_categoria)
    exigir_categoria(clasificador, destino)
    try:
        Categorias(almacen).borrar(id_categoria, destino)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@rutas.get("/reglas")
def reglas(datos: Datos) -> list[Regla]:
    return [Regla(**dict(r)) for r in Categorias(datos[0]).reglas()]


@rutas.post("/reglas", status_code=204)
def agregar_regla(datos: Datos, entrada: ReglaNueva) -> None:
    almacen, clasificador = datos
    exigir_categoria(clasificador, entrada.categoria_id)
    try:
        Categorias(almacen).agregar_regla(entrada.texto, entrada.categoria_id)
    except Repetido as error:
        raise HTTPException(409, "Ese comercio ya tiene una regla") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    clasificador.clasificar_pendientes()


@rutas.put("/reglas", status_code=204)
def mover_regla(datos: Datos, entrada: Regla) -> None:
    almacen, clasificador = datos
    exigir_categoria(clasificador, entrada.categoria_id)
    try:
        Categorias(almacen).mover_regla(entrada.texto, entrada.exacta, entrada.categoria_id)
    except NoExiste as error:
        raise HTTPException(404, "Esa regla no existe") from error


@rutas.delete("/reglas", status_code=204)
def quitar_regla(datos: Datos, texto: str, exacta: bool) -> None:
    try:
        Categorias(datos[0]).quitar_regla(texto, exacta)
    except NoExiste as error:
        raise HTTPException(404, "Esa regla no existe") from error
