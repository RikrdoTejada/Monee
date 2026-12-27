"""Correos inventados que copian el formato de los reales."""

from email.message import EmailMessage
from io import BytesIO

from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from monee.lectores.correo import Correo

BCP = "BCP Notificaciones <notificaciones@notificacionesbcp.com.pe>"
IO = "iO Notificaciones <notificaciones@io.pe>"
YAPE = "YAPE Notificaciones <notificaciones@yape.pe>"


def correo(remitente, asunto, campos=(), excel=None):
    return Correo.desde_bytes(crudo(remitente, asunto, campos, excel))


def crudo(remitente, asunto, campos=(), excel=None, pdf=None):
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
    if pdf:
        mensaje.add_attachment(
            pdf, maintype="application", subtype="pdf", filename="EECC_DICIEMBRE2026.PDF"
        )
    return mensaje.as_bytes()


CLAVE = "00000000"


def estado_io(*compras, abonos=(), subtotal=None, cuotas="0.00"):
    """PDF con el formato del estado de cuenta. Cada fila es (fecha, nombre, soles, dólares)."""
    def seccion(titulo, filas, subtotal=None):
        sumas = [f"{sum(float(f[i] or 0) for f in filas):,.2f}" for i in (2, 3)]
        return [
            [(200, titulo)],
            [(42, "FECHA "), (170, "DESCRIPCIÓN "), (439, "SOLES DÓLARES")],
            *([(42, f"{f[0]} "), (170, f"{f[1]} "), (450 if f[2] else 523, f[2] or f[3])]
              for f in filas),
            [(42, "SUBTOTAL "), (436, " ".join(subtotal or sumas))],
        ]

    lineas = [
        [(237, "26/11/2026 al 25/12/2026")],
        *seccion("Abonos", abonos),
        *seccion("Consumos directos (Sin cuotas)", compras, subtotal),
        *seccion("Consumos en cuotas", [], (cuotas, "0.00")),
    ]
    dibujo = "".join(
        f"BT /F1 9 Tf 1 0 0 1 {x} {780 - 20 * i} Tm ({texto}) Tj ET\n"
        for i, linea in enumerate(lineas) for x, texto in linea
        for texto in [texto.replace("(", "\\(").replace(")", "\\)")]
    )
    pdf = PdfWriter()
    pagina = pdf.add_blank_page(600, 800)
    contenido = DecodedStreamObject()
    contenido.set_data(dibujo.encode("cp1252"))
    fuente = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
    })
    pagina[NameObject("/Contents")] = pdf._add_object(contenido)
    pagina[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): pdf._add_object(fuente)})
    })
    pdf.encrypt(CLAVE, algorithm="RC4-128")
    salida = BytesIO()
    pdf.write(salida)
    return salida.getvalue()


def correo_estado_io(pdf=None):
    return crudo(IO, "Tarjeta iO - Envío de Estado de Cuenta", [
        ("Pago total del mes", "S/90.00"), ("Pago mínimo", "S/30.00"),
        ("Último día de pago: Martes, 12 de Ene. 2027", ""),
    ], pdf=pdf)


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
