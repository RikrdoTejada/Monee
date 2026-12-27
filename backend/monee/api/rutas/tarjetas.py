"""Tarjetas de crédito y sus pagos."""

from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, HTTPException

from ...dominio.modelos import PagoTarjeta
from ...dominio.tiempo import LIMA
from ...servicios.tarjetas import Configuracion, Resumen, Tarjetas
from ..dependencias import Datos, en_lima
from ..esquemas import Emisor, PagoEntrada, TarjetaEntrada, TarjetaSalida

rutas = APIRouter()


@rutas.get("/tarjetas")
def tarjetas(datos: Datos) -> list[TarjetaSalida]:
    return [_tarjeta(r) for r in Tarjetas(datos[0]).resumenes(datetime.now(LIMA))]


@rutas.put("/tarjetas/{emisor}", status_code=204)
def configurar_tarjeta(datos: Datos, emisor: Emisor, entrada: TarjetaEntrada) -> None:
    if emisor == "bcp" and entrada.ultimos4 is None:
        raise HTTPException(422, "Faltan los últimos 4 dígitos de la tarjeta")
    valores = entrada.model_dump()
    if emisor == "io":
        valores["ultimos4"] = None  # sus correos no traen el número
    Tarjetas(datos[0]).configurar(Configuracion(emisor, **valores), datetime.now(LIMA))


@rutas.post("/tarjetas/{emisor}/pagos", status_code=204)
def registrar_pago(datos: Datos, emisor: Emisor, entrada: PagoEntrada) -> None:
    almacen, _ = datos
    if not Tarjetas(almacen).existe(emisor):
        raise HTTPException(404, "Esa tarjeta no está configurada")
    almacen.agregar_pago(
        PagoTarjeta(emisor, entrada.monto, entrada.moneda, en_lima(entrada.fecha))
    )


def _tarjeta(r: Resumen) -> TarjetaSalida:
    return TarjetaSalida(
        **asdict(r.configuracion) | {
            "deuda_centimos": r.deuda_centimos,
            "disponible_centimos": r.disponible_centimos,
            "ultimo": asdict(r.ultimo),
            "en_curso": asdict(r.en_curso),
            "compras_sin_convertir": r.compras_sin_convertir,
        }
    )
