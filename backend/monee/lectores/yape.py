import warnings
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from zipfile import BadZipFile

from openpyxl import load_workbook

from ..dominio.modelos import Lectura, Movimiento, Tipo
from ..dominio.tiempo import LIMA
from .correo import Correo
from .valores import FormatoDesconocido, leer_fecha, leer_monto, requerido

REMITENTE = "notificaciones@yape.pe"
_COLUMNAS = ("Tipo de Transacción", "Origen", "Destino", "Monto", "Mensaje", "Fecha de operación")


def leer(correo: Correo) -> Lectura:
    asunto = correo.asunto.lower()
    if "tu recarga en yape" in asunto:
        return Lectura((_recarga(correo),))
    if "te notificaremos por cada yapeo" in asunto:
        return Lectura((_yapeo(correo),))
    if "historial de movimientos" in asunto:
        for nombre, contenido in correo.adjuntos.items():
            if nombre.lower().endswith(".xlsx"):
                return Lectura(tuple(leer_reporte(contenido)))
        return Lectura(error="el historial de Yape no trae el Excel")
    if "cambios en monto de yapeo" in asunto:
        return Lectura(ignorado="aviso de seguridad o configuración")
    return Lectura(error="asunto de Yape no reconocido")


def _recarga(correo: Correo) -> Movimiento:
    monto, moneda = leer_monto(correo.campo("Total", lineas=2))
    operadora = requerido(correo.campo("Operadora"), "operadora")
    return Movimiento(
        tipo=Tipo.GASTO,
        monto=monto,
        moneda=moneda,
        fecha=leer_fecha(correo.campo("Fecha")),
        contraparte=f"Recarga {operadora}",
        fuente="yape",
        operacion=correo.campo("Nº de operación Yape"),
    )


def _yapeo(correo: Correo) -> Movimiento:
    monto, moneda = leer_monto(correo.campo("Monto de yapeo*", "Monto de yapeo", lineas=2))
    return Movimiento(
        tipo=Tipo.GASTO,
        monto=monto,
        moneda=moneda,
        fecha=leer_fecha(correo.campo("Fecha y Hora de la operación")),
        contraparte=requerido(correo.campo("Nombre del Beneficiario"), "beneficiario"),
        fuente="yape",
        operacion=correo.campo("Nº de operación"),
    )


def leer_reporte(contenido: bytes) -> list[Movimiento]:
    """Lee el Excel que Yape envía desde "Mostrar movimientos"."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # el archivo de Yape no define estilos
        try:
            hoja = load_workbook(BytesIO(contenido)).active
        except (BadZipFile, KeyError) as error:
            raise FormatoDesconocido("el Excel de Yape está dañado") from error
        filas = list(hoja.iter_rows(values_only=True))

    inicio = next((i for i, fila in enumerate(filas) if fila[:6] == _COLUMNAS), None)
    if inicio is None:
        raise FormatoDesconocido("el reporte de Yape cambió de columnas")
    return [_fila(fila) for fila in filas[inicio + 1 :] if any(fila)]


def _fila(fila: tuple) -> Movimiento:
    tipo, origen, destino, monto, mensaje, fecha = fila[:6]
    if tipo not in ("PAGASTE", "TE PAGÓ"):
        raise FormatoDesconocido(f"tipo de transacción de Yape no reconocido: {tipo!r}")
    es_pago = tipo == "PAGASTE"
    try:
        return Movimiento(
            tipo=Tipo.GASTO if es_pago else Tipo.INGRESO,
            monto=Decimal(str(monto).replace(",", "")),
            moneda="PEN",
            fecha=datetime.strptime(str(fecha), "%d/%m/%Y %H:%M:%S").replace(tzinfo=LIMA),
            contraparte=requerido(destino if es_pago else origen, "contraparte"),
            fuente="yape",
            detalle=mensaje,
        )
    except (InvalidOperation, ValueError) as error:
        raise FormatoDesconocido(f"fila de Yape no reconocida: {error}") from error
