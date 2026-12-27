"""Límites de gasto del mes."""

from datetime import datetime

from fastapi import APIRouter

from ...almacen import consultas
from ...dominio.tiempo import LIMA
from ...servicios.presupuesto import Limites, Presupuesto, gasto_por_categoria
from ..dependencias import Datos, exigir_categoria
from ..esquemas import CategoriaDelMes, Mes, PresupuestoEntrada, PresupuestoSalida

rutas = APIRouter()


@rutas.get("/presupuesto")
def presupuesto(datos: Datos, mes: Mes) -> PresupuestoSalida:
    almacen, clasificador = datos
    gastado = gasto_por_categoria(consultas.movimientos_del_mes(almacen.conexion, mes))
    limites = Presupuesto(almacen).limites(mes)
    return PresupuestoSalida(
        mes=mes,
        gastado_centimos=gastado.total(),
        limite_centimos=limites.general,
        por_revisar_centimos=gastado[None],
        categorias=[
            CategoriaDelMes(
                categoria_id=c["id"],
                gastado_centimos=gastado[c["id"]],
                limite_centimos=limites.por_categoria.get(c["id"]),
            )
            for c in clasificador.categorias()
        ],
    )


@rutas.put("/presupuesto", status_code=204)
def guardar_presupuesto(datos: Datos, entrada: PresupuestoEntrada) -> None:
    almacen, clasificador = datos
    for id_categoria in entrada.categorias:
        exigir_categoria(clasificador, id_categoria)
    Presupuesto(almacen).guardar(
        Limites(entrada.general_centimos, entrada.categorias),
        datetime.now(LIMA).strftime("%Y-%m"),
    )
