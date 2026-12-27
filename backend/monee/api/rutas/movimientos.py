"""Gastos, devoluciones e ingresos: verlos, clasificarlos y registrarlos a mano."""

from fastapi import APIRouter, HTTPException

from ...almacen import Almacen, consultas
from ...dominio.modelos import Movimiento, Tipo
from ...dominio.nombres import es_persona
from ...servicios.presupuesto import Presupuesto
from ...servicios.tarjetas import Tarjetas
from ..dependencias import Datos, en_lima, exigir_categoria
from ..esquemas import (
    CategoriaEntrada,
    CuotasEntrada,
    DescripcionEntrada,
    GastoEntrada,
    Mes,
    MesSalida,
    MovimientoDelMes,
    MovimientoSalida,
    PendienteSalida,
)

rutas = APIRouter()


@rutas.get("/movimientos")
def movimientos(datos: Datos, mes: Mes) -> MesSalida:
    almacen, _ = datos
    filas = consultas.movimientos_del_mes(almacen.conexion, mes)
    return MesSalida(
        mes=mes,
        total_centimos=sum(m["suma_centimos"] for m in filas),
        limite_centimos=Presupuesto(almacen).limites(mes).general,
        movimientos=[MovimientoDelMes(**m) for m in filas],
    )


@rutas.get("/movimientos/{id_movimiento}")
def movimiento(datos: Datos, id_movimiento: int) -> MovimientoSalida:
    return _buscar(datos[0], id_movimiento)


@rutas.get("/por-revisar")
def por_revisar(datos: Datos) -> list[PendienteSalida]:
    almacen, clasificador = datos
    return [
        PendienteSalida(
            movimiento=_buscar(almacen, m["id"]),
            sugerencia_id=sugerencia,
            motivo=_motivo(m),
        )
        for m, sugerencia in clasificador.por_revisar()
    ]


@rutas.put("/movimientos/{id_movimiento}/categoria")
def clasificar(
    datos: Datos, id_movimiento: int, entrada: CategoriaEntrada
) -> MovimientoSalida:
    almacen, clasificador = datos
    if _buscar(almacen, id_movimiento).tipo is Tipo.INGRESO:
        raise HTTPException(409, "Un ingreso no lleva categoría")
    if entrada.categoria_id is None:
        clasificador.no_cuenta(id_movimiento)
    else:
        exigir_categoria(clasificador, entrada.categoria_id)
        clasificador.clasificar(id_movimiento, entrada.categoria_id)
        clasificador.clasificar_pendientes()  # la respuesta puede resolver otros gastos
    return _buscar(almacen, id_movimiento)


@rutas.post("/movimientos", status_code=201)
def agregar(datos: Datos, entrada: GastoEntrada) -> MovimientoSalida:
    almacen, clasificador = datos
    exigir_categoria(clasificador, entrada.categoria_id)
    id_movimiento = almacen.agregar_manual(_a_mano(entrada))
    almacen.describir(id_movimiento, entrada.descripcion)
    clasificador.clasificar(id_movimiento, entrada.categoria_id)
    return _buscar(almacen, id_movimiento)


@rutas.put("/movimientos/{id_movimiento}")
def corregir(datos: Datos, id_movimiento: int, entrada: GastoEntrada) -> MovimientoSalida:
    almacen, clasificador = datos
    _exigir_editable(almacen, id_movimiento)
    exigir_categoria(clasificador, entrada.categoria_id)
    almacen.corregir_manual(id_movimiento, _a_mano(entrada))
    almacen.describir(id_movimiento, entrada.descripcion)
    clasificador.clasificar(id_movimiento, entrada.categoria_id)
    return _buscar(almacen, id_movimiento)


@rutas.delete("/movimientos/{id_movimiento}", status_code=204)
def borrar(datos: Datos, id_movimiento: int) -> None:
    almacen, _ = datos
    _exigir_editable(almacen, id_movimiento)
    almacen.borrar_manual(id_movimiento)


@rutas.put("/movimientos/{id_movimiento}/descripcion")
def describir(
    datos: Datos, id_movimiento: int, entrada: DescripcionEntrada
) -> MovimientoSalida:
    almacen, _ = datos
    _buscar(almacen, id_movimiento)
    almacen.describir(id_movimiento, entrada.texto)
    return _buscar(almacen, id_movimiento)


@rutas.put("/movimientos/{id_movimiento}/cuotas", status_code=204)
def fijar_cuotas(datos: Datos, id_movimiento: int, entrada: CuotasEntrada) -> None:
    almacen, _ = datos
    if _buscar(almacen, id_movimiento).tipo is not Tipo.GASTO:
        raise HTTPException(409, "Solo una compra puede tener cuotas")
    Tarjetas(almacen).fijar_cuotas(id_movimiento, entrada.numero)


def _buscar(almacen: Almacen, id_movimiento: int) -> MovimientoSalida:
    fila = consultas.movimiento(almacen.conexion, id_movimiento)
    if fila is None:
        raise HTTPException(404, "Ese movimiento no existe")
    return MovimientoSalida(**dict(fila))


def _exigir_editable(almacen: Almacen, id_movimiento: int) -> None:
    if not _buscar(almacen, id_movimiento).editable:
        raise HTTPException(409, "Los datos que avisó el banco no se cambian")


def _a_mano(entrada: GastoEntrada) -> Movimiento:
    return Movimiento(
        tipo=Tipo.GASTO,
        monto=entrada.monto,
        moneda=entrada.moneda,
        fecha=en_lima(entrada.fecha),
        contraparte=entrada.contraparte,
        fuente="manual",
        detalle=entrada.medio,
    )


def _motivo(m) -> str:
    if m["posible_duplicado_de"]:
        return "duplicado"
    return "persona" if es_persona(m["contraparte"]) else "comercio"
