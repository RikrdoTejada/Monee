"""Conversión de montos y fechas escritos por los bancos."""

import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

LIMA = ZoneInfo("America/Lima")
_MONEDAS = {"S/": "PEN", "$": "USD", "US$": "USD"}
_MESES = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7,
    "ago": 8, "set": 9, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}
_MONTO = re.compile(r"(S/|US\$|\$)\s*(\d[\d,]*(?:\.\d+)?)")
_FECHA = re.compile(
    r"(\d{1,2})\s+(?:de\s+)?([a-z]{3})[a-z]*\.?\s+(?:del?\s+)?(\d{4})"
    r"\s*[-–]\s*(\d{1,2}):(\d{2})\s*([ap])\.?\s*m",
    re.IGNORECASE,
)
_DIA = re.compile(r"(\d{1,2})\s+de\s+([a-z]{3})[a-z]*\.?\s+(?:del?\s+)?(\d{4})", re.IGNORECASE)


class FormatoDesconocido(ValueError):
    """El correo no tiene el formato esperado."""


def leer_monto(texto: str | None) -> tuple[Decimal, str]:
    coincide = _MONTO.search(texto or "")
    if not coincide:
        raise FormatoDesconocido(f"monto no reconocido: {texto!r}")
    return Decimal(coincide[2].replace(",", "")), _MONEDAS[coincide[1]]


def leer_fecha(texto: str | None) -> datetime:
    coincide = _FECHA.search(texto or "")
    if not coincide or coincide[2].lower() not in _MESES:
        raise FormatoDesconocido(f"fecha no reconocida: {texto!r}")
    dia, mes, anio, hora, minuto, periodo = coincide.groups()
    hora_24 = int(hora) % 12 + (12 if periodo.lower() == "p" else 0)
    return datetime(int(anio), _MESES[mes.lower()], int(dia), hora_24, int(minuto), tzinfo=LIMA)


def leer_dia(texto: str | None) -> date:
    coincide = _DIA.search(texto or "")
    if not coincide or coincide[2].lower() not in _MESES:
        raise FormatoDesconocido(f"día no reconocido: {texto!r}")
    return date(int(coincide[3]), _MESES[coincide[2].lower()], int(coincide[1]))


def requerido(valor: str | None, nombre: str) -> str:
    if not valor:
        raise FormatoDesconocido(f"falta el campo {nombre}")
    return valor
