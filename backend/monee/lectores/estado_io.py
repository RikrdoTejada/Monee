"""Lee las compras del PDF del estado de cuenta de iO.

Cada sección termina con un subtotal. Si lo leído no suma lo mismo, no se usa nada del PDF:
es mejor avisar que guardar compras incompletas.
"""

import re
from collections import defaultdict
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from pypdf import PageObject, PdfReader
from pypdf.errors import PyPdfError

from ..dominio.modelos import Movimiento, Tipo
from ..dominio.tiempo import LIMA, MESES
from .valores import FormatoDesconocido

_CICLO = re.compile(r"\d{2}/\d{2}/\d{4}\s+al\s+(\d{2}/\d{2}/\d{4})")
_FILA = re.compile(r"(\d{2})-([A-Z]{3})\s+(.+?)\s+(-?[\d,]+\.\d{2})$")
_SUBTOTAL = re.compile(r"SUBTOTAL\s+(-?[\d,]+\.\d{2})\s+(-?[\d,]+\.\d{2})$")
_SECCIONES = ("Abonos", "Consumos directos", "Consumos en cuotas")
# El título "SOLES DÓLARES" es un solo texto. La columna de dólares empieza a unos 74 puntos del
# título y la de soles termina a unos 26, así que el límite está en medio.
_HASTA_DOLARES = 50


def leer_compras(contenido: bytes, clave: str) -> tuple[Movimiento, ...]:
    try:
        pdf = PdfReader(BytesIO(contenido))
        if pdf.is_encrypted and not pdf.decrypt(clave):
            raise FormatoDesconocido("la clave del PDF no es correcta")
        lineas = [linea for pagina in pdf.pages for linea in _lineas(pagina)]
    except PyPdfError as error:
        raise FormatoDesconocido("el PDF no se pudo abrir") from error

    ciclo = _CICLO.search(" ".join(texto for texto, _ in lineas))
    if not ciclo:
        raise FormatoDesconocido("el PDF no trae el ciclo de facturación")
    cierre = datetime.strptime(ciclo[1], "%d/%m/%Y").date()

    secciones = _secciones(lineas, cierre)
    if "Consumos directos" not in secciones:
        raise FormatoDesconocido("el PDF no trae los consumos")
    if secciones.get("Consumos en cuotas"):
        raise FormatoDesconocido("el PDF trae consumos en cuotas, que aún no se leen")
    abonos = [
        _movimiento(dia, nombre, -monto, moneda)
        for dia, nombre, monto, moneda in secciones.get("Abonos", [])
        if "pago de tarjeta" not in nombre.lower()  # el pago ya llega en su propio correo
    ]
    return (*abonos, *(_movimiento(*fila) for fila in secciones["Consumos directos"]))


_Fila = tuple[date, str, Decimal, str]


def _secciones(lineas: list[tuple[str, float]], cierre: date) -> dict[str, list[_Fila]]:
    secciones: dict[str, list[_Fila]] = {}
    actual, limite = None, 0.0
    for texto, x in lineas:
        if titulo := next((s for s in _SECCIONES if texto.startswith(s)), None):
            actual = titulo
            secciones[actual] = []
        elif actual is None:
            continue
        elif texto.endswith("SOLES DÓLARES"):
            limite = x + _HASTA_DOLARES
        elif fila := _FILA.match(texto):
            moneda = "PEN" if x < limite else "USD"
            dia = _dia(fila[1], fila[2], cierre)
            secciones[actual].append((dia, fila[3], _monto(fila[4]), moneda))
        elif subtotal := _SUBTOTAL.match(texto):
            for moneda, esperado in zip(("PEN", "USD"), subtotal.groups(), strict=True):
                if sum(f[2] for f in secciones[actual] if f[3] == moneda) != _monto(esperado):
                    raise FormatoDesconocido("las compras del PDF no suman su subtotal")
            actual = None
    if actual:
        raise FormatoDesconocido("falta el subtotal de una sección del PDF")
    return secciones


def _lineas(pagina: PageObject) -> Iterator[tuple[str, float]]:
    """Cada línea con la posición horizontal de su último texto.

    El texto solo no dice si un monto está en la columna de soles o en la de dólares.
    """
    textos: dict[int, str] = defaultdict(str)
    posiciones: dict[int, float] = {}

    def punto(cm: list[float], tm: list[float]) -> tuple[float, int]:
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
        return x, round(y)

    def al_dibujar(operador, _operandos, cm, tm) -> None:
        if operador in (b"Tj", b"TJ"):
            x, y = punto(cm, tm)
            posiciones[y] = max(x, posiciones.get(y, x))

    def al_leer(texto, cm, tm, _fuente, _tamano) -> None:
        textos[punto(cm, tm)[1]] += texto + " "

    pagina.extract_text(visitor_operand_before=al_dibujar, visitor_text=al_leer)
    for y in sorted(textos, reverse=True):
        if texto := " ".join(textos[y].split()):
            yield texto, posiciones.get(y, 0.0)


def _dia(dia: str, mes: str, cierre: date) -> date:
    """El PDF no da el año: es el último en que esa fecha no pasa del cierre."""
    numero_mes = MESES.get(mes.lower())
    if numero_mes is None:
        raise FormatoDesconocido("una fecha del PDF no se reconoce")
    anio = cierre.year if (numero_mes, int(dia)) <= (cierre.month, cierre.day) else cierre.year - 1
    return date(anio, numero_mes, int(dia))


def _monto(texto: str) -> Decimal:
    return Decimal(texto.replace(",", ""))


def _movimiento(dia: date, nombre: str, monto: Decimal, moneda: str) -> Movimiento:
    return Movimiento(
        tipo=Tipo.GASTO if monto > 0 else Tipo.DEVOLUCION,
        monto=abs(monto),
        moneda=moneda,
        fecha=datetime(dia.year, dia.month, dia.day, tzinfo=LIMA),  # el PDF no da la hora
        contraparte=nombre,
        fuente="io",
    )
