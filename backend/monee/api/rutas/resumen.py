"""El resumen de la pantalla de inicio."""

from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, Request

from ...almacen.consultas import ultimo_reporte_yape
from ...dominio.tiempo import LIMA
from ...servicios.presupuesto import Presupuesto
from ...servicios.resumen import resumir
from ..dependencias import Datos
from ..esquemas import ResumenSalida

rutas = APIRouter()


@rutas.get("/resumen")
def resumen(datos: Datos, peticion: Request) -> ResumenSalida:
    almacen, _ = datos
    hoy = datetime.now(LIMA).date()
    return ResumenSalida(
        nombre=" ".join(peticion.app.state.titular.split()[:1]).capitalize(),
        limite_centimos=Presupuesto(almacen).limites(f"{hoy:%Y-%m}").general,
        ultimo_reporte_yape=ultimo_reporte_yape(almacen.conexion),
        **asdict(resumir(almacen.conexion, hoy)),
    )
