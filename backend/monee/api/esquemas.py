"""Lo que la API recibe y responde. Los montos viajan en céntimos para no perder precisión."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import Query
from pydantic import BaseModel, Field, StringConstraints

from ..dominio.modelos import Tipo

Mes = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-12"])]
Descripcion = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class CategoriaSalida(BaseModel):
    id: int
    nombre: str


class CategoriaNueva(BaseModel):
    nombre: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
    ]


class ReglaNueva(BaseModel):
    texto: Texto = Field(description="Se aplica a los comercios que contengan estas palabras")
    categoria_id: int


class Regla(BaseModel):
    texto: str
    exacta: bool = Field(description="True si la aprendió de una respuesta; compara todo el nombre")
    categoria_id: int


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
    ultimo_reporte_yape: date | None = Field(description="El día en que llegó el último")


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


class GastoSalida(BaseModel):
    total_centimos: int
    categorias: dict[int, int] = Field(
        description="Céntimos por id de categoría, sin lo que está por revisar"
    )


class PeriodoSalida(BaseModel):
    desde: date
    hasta: date
    gasto: GastoSalida
    limite_centimos: int | None = Field(description="El general; las semanas no tienen")
    limites: dict[int, int] = Field(description="Céntimos por id de categoría")


class SerieSalida(BaseModel):
    periodos: list[PeriodoSalida] = Field(
        description="Desde el primero con gastos hasta el que está en curso"
    )
    antes: GastoSalida | None = Field(
        description="Lo gastado en el periodo anterior a esta misma altura"
    )


class TendenciasSalida(BaseModel):
    meses: SerieSalida
    semanas: SerieSalida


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
