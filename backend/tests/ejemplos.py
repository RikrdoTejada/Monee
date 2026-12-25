"""Correos inventados que copian el formato de los reales."""

from email.message import EmailMessage
from io import BytesIO

from openpyxl import Workbook

from monee.correo import Correo

BCP = "BCP Notificaciones <notificaciones@notificacionesbcp.com.pe>"
IO = "iO Notificaciones <notificaciones@io.pe>"
YAPE = "YAPE Notificaciones <notificaciones@yape.pe>"


def correo(remitente, asunto, campos=(), excel=None):
    return Correo.desde_bytes(crudo(remitente, asunto, campos, excel))


def crudo(remitente, asunto, campos=(), excel=None):
    filas = "".join(
        f"<tr>\n<td><span>{etiqueta}</span></td>\n<td><b>{valor}</b></td></tr>"
        for etiqueta, valor in campos
    )
    mensaje = EmailMessage()
    mensaje["From"], mensaje["Subject"] = remitente, asunto
    mensaje.set_content("versión de texto")
    mensaje.add_alternative(
        f"<html><head><style>td {{color: red}}</style></head><table>{filas}</table></html>",
        subtype="html",
    )
    if excel:
        mensaje.add_attachment(
            excel, maintype="application", subtype="octet-stream", filename="Reporte.xlsx"
        )
    return mensaje.as_bytes()


def consumo_bcp(monto="S/ 1,138.00", fecha="15 de diciembre de 2026 - 04:30 PM"):
    return correo(BCP, "Realizaste un consumo con tu Tarjeta de Débito BCP", [
        ("Total del consumo", monto),
        ("Operación realizada", "Consumo Tarjeta de Débito"),
        ("Fecha y hora", fecha),
        ("Número de Tarjeta de Débito", "************1234"),
        ("Empresa", "MP*TIENDA&nbsp;EJEMPLO SA"),
        ("Número de operación", "001234"),
    ])


def reporte(*filas, columnas=None):
    libro = Workbook()
    libro.active.append([None])
    libro.active.append(["Reporte de Movimientos"])
    libro.active.append(columnas or [
        "Tipo de Transacción", "Origen", "Destino", "Monto", "Mensaje", "Fecha de operación",
    ])
    for fila in filas:
        libro.active.append(fila)
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
