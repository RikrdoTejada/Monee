"""API y archivos de la app. Los montos viajan en céntimos para no perder precisión.

Uso: python -m monee.api

No pide contraseña: debe quedar accesible solo desde tu red privada.

Variables de entorno: MONEE_DATOS y MONEE_TITULAR, igual que el worker, y
  MONEE_HOST       dirección donde escucha (por defecto, 127.0.0.1)
  MONEE_APP        carpeta de la app compilada; sin ella solo responde la API
"""

import os
from collections.abc import Iterator
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import consultas
from .almacen import Almacen
from .clasificacion import Clasificador
from .lectores.valores import LIMA
from .modelos import Movimiento, PagoTarjeta, Tipo
from .nombres import es_persona
from .presupuesto import Limites, Presupuesto, gasto_por_categoria
from .resumen import resumir
from .tarjetas import Configuracion, Resumen, Tarjetas

Mes = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-12"])]
Descripcion = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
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
    cuotas: int
    descripcion: str | None = Field(description="La del usuario o, si no hay, el mensaje de Yape")
    editable: bool = Field(description="Solo lo escrito a mano y sin aviso del banco")


class MovimientoDelMes(MovimientoSalida):
    cuota: int = Field(description="Cuál de las cuotas cuenta en el mes pedido")
    centimos_mes: int | None = Field(description="El valor de esa cuota, en soles")
    suma_centimos: int = Field(description="Lo que aporta al total; negativo si es devolución")


class MesSalida(BaseModel):
    mes: str
    total_centimos: int
    limite_centimos: int | None = Field(description="Null si no hay presupuesto general")
    movimientos: list[MovimientoDelMes]


class DiaSalida(BaseModel):
    fecha: date
    centimos: int


class MedioSalida(BaseModel):
    fuente: str
    tarjeta: str | None
    detalle: str | None = Field(description="El medio de pago, si se escribió a mano")
    centimos: int


class ComercioSalida(BaseModel):
    nombre: str
    compras: int
    centimos: int


class ResumenSalida(BaseModel):
    nombre: str = Field(description="El primer nombre del titular, o vacío")
    total_centimos: int
    limite_centimos: int | None
    promedio_dia_centimos: int
    dias: list[DiaSalida] = Field(description="Los últimos 7 días; el último es hoy")
    mayor_hoy: MovimientoDelMes | None
    medios: list[MedioSalida] = Field(description="Los 3 con más gasto en el mes")
    comercios: list[ComercioSalida] = Field(description="Los 5 con más compras en el mes")
    ultimos: list[MovimientoDelMes]


class CategoriaDelMes(BaseModel):
    categoria_id: int
    gastado_centimos: int
    limite_centimos: int | None


class PresupuestoSalida(BaseModel):
    mes: str
    gastado_centimos: int
    limite_centimos: int | None
    por_revisar_centimos: int = Field(description="Está en el total, pero en ninguna categoría")
    categorias: list[CategoriaDelMes]


Limite = Annotated[int, Field(gt=0, le=1_000_000_000)]


class PresupuestoEntrada(BaseModel):
    """Los límites rigen desde el mes en curso. Los que faltan se quitan."""

    general_centimos: Limite | None
    categorias: dict[int, Limite] = Field(description="Céntimos por id de categoría")


class PendienteSalida(BaseModel):
    movimiento: MovimientoSalida
    sugerencia_id: int | None
    motivo: Literal["comercio", "persona", "duplicado"]


class CategoriaEntrada(BaseModel):
    categoria_id: int | None = Field(description="Null si no cuenta como gasto")


class GastoEntrada(BaseModel):
    monto: Annotated[Decimal, Field(gt=0, max_digits=9, decimal_places=2)]
    moneda: Literal["PEN", "USD"] = "PEN"
    fecha: datetime = Field(description="Sin zona horaria se entiende como hora de Lima")
    contraparte: Texto
    medio: Texto = Field(examples=["BBVA", "Efectivo"])
    categoria_id: int
    descripcion: Descripcion = ""


class DescripcionEntrada(BaseModel):
    texto: Descripcion


Emisor = Literal["io", "bcp"]
Dia = Annotated[int, Field(ge=1, le=31)]


class CobroSalida(BaseModel):
    cierre: date
    vence: date
    centimos_pen: int
    centimos_usd: int
    estimado: bool = Field(description="False si viene del estado de cuenta")
    pagado: bool


class TarjetaSalida(BaseModel):
    emisor: Emisor
    nombre: str
    ultimos4: str | None
    linea_centimos: int
    dia_cierre: int
    dia_pago: int
    deuda_centimos: int = Field(description="Calculada con las compras y los pagos")
    disponible_centimos: int
    ultimo: CobroSalida
    en_curso: CobroSalida
    compras_sin_convertir: int


class TarjetaEntrada(BaseModel):
    nombre: Texto
    ultimos4: Annotated[str, Field(pattern=r"^\d{4}$")] | None = Field(
        default=None, description="Obligatorio en BCP, para no mezclar crédito y débito"
    )
    linea_centimos: Annotated[int, Field(gt=0)]
    dia_cierre: Dia
    dia_pago: Dia
    deuda_centimos: Annotated[int, Field(ge=0)] = Field(description="La que muestra hoy el banco")


class PagoEntrada(BaseModel):
    monto: Annotated[Decimal, Field(gt=0, max_digits=9, decimal_places=2)]
    moneda: Literal["PEN", "USD"] = "PEN"
    fecha: datetime = Field(description="Sin zona horaria se entiende como hora de Lima")


class CuotasEntrada(BaseModel):
    numero: Annotated[int, Field(ge=1, le=36)]


class ArchivosApp(StaticFiles):
    """Hace que el teléfono pida la versión nueva después de actualizar el servidor."""

    async def get_response(self, path, scope):
        respuesta = await super().get_response(path, scope)
        # Vite cambia el nombre de cada archivo de assets/ cuando cambia su contenido.
        fijo = path.startswith("assets/") and respuesta.status_code == 200
        respuesta.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if fijo else "no-cache"
        )
        return respuesta


def crear_app(ruta: Path, titular: str = "", carpeta_app: str = "") -> FastAPI:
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
            total_centimos=sum(m["suma_centimos"] for m in filas),
            limite_centimos=Presupuesto(almacen).limites(mes).general,
            movimientos=[MovimientoDelMes(**m) for m in filas],
        )

    @app.get("/api/resumen")
    def resumen(datos: Datos) -> ResumenSalida:
        almacen, _ = datos
        hoy = datetime.now(LIMA).date()
        return ResumenSalida(
            nombre=" ".join(titular.split()[:1]).capitalize(),
            limite_centimos=Presupuesto(almacen).limites(f"{hoy:%Y-%m}").general,
            **asdict(resumir(almacen.conexion, hoy)),
        )

    @app.get("/api/presupuesto")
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

    @app.put("/api/presupuesto", status_code=204)
    def guardar_presupuesto(datos: Datos, entrada: PresupuestoEntrada) -> None:
        almacen, clasificador = datos
        for id_categoria in entrada.categorias:
            _exigir_categoria(clasificador, id_categoria)
        Presupuesto(almacen).guardar(
            Limites(entrada.general_centimos, entrada.categorias),
            datetime.now(LIMA).strftime("%Y-%m"),
        )

    @app.get("/api/movimientos/{id_movimiento}")
    def movimiento(datos: Datos, id_movimiento: int) -> MovimientoSalida:
        return _buscar(datos[0], id_movimiento)

    @app.get("/api/por-revisar")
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
        id_movimiento = almacen.agregar_manual(_a_mano(entrada))
        almacen.describir(id_movimiento, entrada.descripcion)
        clasificador.clasificar(id_movimiento, entrada.categoria_id)
        return _buscar(almacen, id_movimiento)

    @app.put("/api/movimientos/{id_movimiento}")
    def corregir(datos: Datos, id_movimiento: int, entrada: GastoEntrada) -> MovimientoSalida:
        almacen, clasificador = datos
        _exigir_editable(almacen, id_movimiento)
        _exigir_categoria(clasificador, entrada.categoria_id)
        almacen.corregir_manual(id_movimiento, _a_mano(entrada))
        almacen.describir(id_movimiento, entrada.descripcion)
        clasificador.clasificar(id_movimiento, entrada.categoria_id)
        return _buscar(almacen, id_movimiento)

    @app.delete("/api/movimientos/{id_movimiento}", status_code=204)
    def borrar(datos: Datos, id_movimiento: int) -> None:
        almacen, _ = datos
        _exigir_editable(almacen, id_movimiento)
        almacen.borrar_manual(id_movimiento)

    @app.put("/api/movimientos/{id_movimiento}/descripcion")
    def describir(
        datos: Datos, id_movimiento: int, entrada: DescripcionEntrada
    ) -> MovimientoSalida:
        almacen, _ = datos
        _buscar(almacen, id_movimiento)
        almacen.describir(id_movimiento, entrada.texto)
        return _buscar(almacen, id_movimiento)

    @app.put("/api/movimientos/{id_movimiento}/cuotas", status_code=204)
    def fijar_cuotas(datos: Datos, id_movimiento: int, entrada: CuotasEntrada) -> None:
        almacen, _ = datos
        if _buscar(almacen, id_movimiento).tipo is not Tipo.GASTO:
            raise HTTPException(409, "Solo una compra puede tener cuotas")
        Tarjetas(almacen).fijar_cuotas(id_movimiento, entrada.numero)

    @app.get("/api/tarjetas")
    def tarjetas(datos: Datos) -> list[TarjetaSalida]:
        return [_tarjeta(r) for r in Tarjetas(datos[0]).resumenes(datetime.now(LIMA))]

    @app.put("/api/tarjetas/{emisor}", status_code=204)
    def configurar_tarjeta(datos: Datos, emisor: Emisor, entrada: TarjetaEntrada) -> None:
        if emisor == "bcp" and entrada.ultimos4 is None:
            raise HTTPException(422, "Faltan los últimos 4 dígitos de la tarjeta")
        valores = entrada.model_dump()
        if emisor == "io":
            valores["ultimos4"] = None  # sus correos no traen el número
        Tarjetas(datos[0]).configurar(Configuracion(emisor, **valores), datetime.now(LIMA))

    @app.post("/api/tarjetas/{emisor}/pagos", status_code=204)
    def registrar_pago(datos: Datos, emisor: Emisor, entrada: PagoEntrada) -> None:
        almacen, _ = datos
        if not Tarjetas(almacen).existe(emisor):
            raise HTTPException(404, "Esa tarjeta no está configurada")
        almacen.agregar_pago(
            PagoTarjeta(emisor, entrada.monto, entrada.moneda, _en_lima(entrada.fecha))
        )

    if carpeta_app:
        app.mount("/", ArchivosApp(directory=carpeta_app, html=True))  # después de /api
    return app


def _a_mano(entrada: GastoEntrada) -> Movimiento:
    return Movimiento(
        tipo=Tipo.GASTO,
        monto=entrada.monto,
        moneda=entrada.moneda,
        fecha=_en_lima(entrada.fecha),
        contraparte=entrada.contraparte,
        fuente="manual",
        detalle=entrada.medio,
    )


def _exigir_editable(almacen: Almacen, id_movimiento: int) -> None:
    if not _buscar(almacen, id_movimiento).editable:
        raise HTTPException(409, "Los datos que avisó el banco no se cambian")


def _en_lima(fecha: datetime) -> datetime:
    return fecha.astimezone(LIMA) if fecha.tzinfo else fecha.replace(tzinfo=LIMA)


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


def _buscar(almacen: Almacen, id_movimiento: int) -> MovimientoSalida:
    fila = consultas.movimiento(almacen.conexion, id_movimiento)
    if fila is None:
        raise HTTPException(404, "Ese movimiento no existe")
    return _salida(fila)


def _motivo(m) -> str:
    if m["posible_duplicado_de"]:
        return "duplicado"
    return "persona" if es_persona(m["contraparte"]) else "comercio"


def _salida(fila) -> MovimientoSalida:
    return MovimientoSalida(**dict(fila))


def _exigir_categoria(clasificador: Clasificador, id_categoria: int) -> None:
    if id_categoria not in {c["id"] for c in clasificador.categorias()}:
        raise HTTPException(422, "Esa categoría no existe")


if __name__ == "__main__":
    datos = Path(os.environ.get("MONEE_DATOS", "datos"))
    datos.mkdir(parents=True, exist_ok=True)
    uvicorn.run(
        crear_app(
            datos / "monee.db",
            os.environ.get("MONEE_TITULAR", ""),
            os.environ.get("MONEE_APP", ""),
        ),
        host=os.environ.get("MONEE_HOST", "127.0.0.1"),
        port=8000,
    )
