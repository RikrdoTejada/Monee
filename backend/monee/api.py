"""API que usa la app. Los montos viajan en céntimos para no perder precisión.

Uso: python -m monee.api

No pide contraseña: debe quedar accesible solo desde tu red privada.

Variables de entorno: MONEE_DATOS y MONEE_TITULAR, igual que el worker, y
  MONEE_HOST       dirección donde escucha (por defecto, 127.0.0.1)
"""

import os
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints

from . import consultas
from .almacen import Almacen
from .clasificacion import Clasificador
from .lectores.valores import LIMA
from .modelos import Movimiento, Tipo

Mes = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-12"])]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class CategoriaSalida(BaseModel):
    id: int
    nombre: str


class MovimientoSalida(BaseModel):
    id: int
    tipo: Tipo
    centimos: int
    moneda: str
    centimos_pen: int | None = Field(description="Null si aún no hay tipo de cambio")
    fecha: datetime
    contraparte: str
    fuente: str
    operacion: str | None
    tarjeta: str | None
    detalle: str | None
    estado: Literal["por_revisar", "clasificado", "no_cuenta"]
    categoria_id: int | None
    posible_duplicado_de: int | None


class MesSalida(BaseModel):
    mes: str
    total_centimos: int
    movimientos: list[MovimientoSalida]


class PendienteSalida(BaseModel):
    movimiento: MovimientoSalida
    sugerencia_id: int | None


class CategoriaEntrada(BaseModel):
    categoria_id: int | None = Field(description="Null si no cuenta como gasto")


class GastoEntrada(BaseModel):
    monto: Annotated[Decimal, Field(gt=0, max_digits=9, decimal_places=2)]
    moneda: Literal["PEN", "USD"] = "PEN"
    fecha: datetime = Field(description="Sin zona horaria se entiende como hora de Lima")
    contraparte: Texto
    medio: Texto = Field(examples=["BBVA", "Efectivo"])
    categoria_id: int


def crear_app(ruta: Path, titular: str = "") -> FastAPI:
    app = FastAPI(title="Monee")

    def abrir() -> Iterator[tuple[Almacen, Clasificador]]:
        almacen = Almacen(ruta)
        try:
            yield almacen, Clasificador(almacen, titular)
        finally:
            almacen.cerrar()

    Datos = Annotated[tuple[Almacen, Clasificador], Depends(abrir)]

    @app.get("/api/categorias")
    def categorias(datos: Datos) -> list[CategoriaSalida]:
        _, clasificador = datos
        return [CategoriaSalida(**dict(c)) for c in clasificador.categorias()]

    @app.get("/api/movimientos")
    def movimientos(datos: Datos, mes: Mes) -> MesSalida:
        almacen, _ = datos
        filas = consultas.movimientos_del_mes(almacen.conexion, mes)
        return MesSalida(
            mes=mes,
            total_centimos=consultas.total_gastado(filas),
            movimientos=[_salida(m) for m in filas],
        )

    @app.get("/api/movimientos/{id_movimiento}")
    def movimiento(datos: Datos, id_movimiento: int) -> MovimientoSalida:
        return _buscar(datos[0], id_movimiento)

    @app.get("/api/por-revisar")
    def por_revisar(datos: Datos) -> list[PendienteSalida]:
        almacen, clasificador = datos
        return [
            PendienteSalida(movimiento=_buscar(almacen, m["id"]), sugerencia_id=sugerencia)
            for m, sugerencia in clasificador.por_revisar()
        ]

    @app.put("/api/movimientos/{id_movimiento}/categoria")
    def clasificar(
        datos: Datos, id_movimiento: int, entrada: CategoriaEntrada
    ) -> MovimientoSalida:
        almacen, clasificador = datos
        if _buscar(almacen, id_movimiento).tipo is Tipo.INGRESO:
            raise HTTPException(409, "Un ingreso no lleva categoría")
        if entrada.categoria_id is None:
            clasificador.no_cuenta(id_movimiento)
        else:
            _exigir_categoria(clasificador, entrada.categoria_id)
            clasificador.clasificar(id_movimiento, entrada.categoria_id)
            clasificador.clasificar_pendientes()  # la respuesta puede resolver otros gastos
        return _buscar(almacen, id_movimiento)

    @app.post("/api/movimientos", status_code=201)
    def agregar(datos: Datos, entrada: GastoEntrada) -> MovimientoSalida:
        almacen, clasificador = datos
        _exigir_categoria(clasificador, entrada.categoria_id)
        fecha = entrada.fecha
        fecha = fecha.astimezone(LIMA) if fecha.tzinfo else fecha.replace(tzinfo=LIMA)
        id_movimiento = almacen.agregar_manual(Movimiento(
            tipo=Tipo.GASTO,
            monto=entrada.monto,
            moneda=entrada.moneda,
            fecha=fecha,
            contraparte=entrada.contraparte,
            fuente="manual",
            detalle=entrada.medio,
        ))
        clasificador.clasificar(id_movimiento, entrada.categoria_id)
        return _buscar(almacen, id_movimiento)

    return app


def _buscar(almacen: Almacen, id_movimiento: int) -> MovimientoSalida:
    fila = consultas.movimiento(almacen.conexion, id_movimiento)
    if fila is None:
        raise HTTPException(404, "Ese movimiento no existe")
    return _salida(fila)


def _salida(fila) -> MovimientoSalida:
    return MovimientoSalida(**dict(fila))


def _exigir_categoria(clasificador: Clasificador, id_categoria: int) -> None:
    if id_categoria not in {c["id"] for c in clasificador.categorias()}:
        raise HTTPException(422, "Esa categoría no existe")


if __name__ == "__main__":
    datos = Path(os.environ.get("MONEE_DATOS", "datos"))
    datos.mkdir(parents=True, exist_ok=True)
    uvicorn.run(
        crear_app(datos / "monee.db", os.environ.get("MONEE_TITULAR", "")),
        host=os.environ.get("MONEE_HOST", "127.0.0.1"),
        port=8000,
    )
