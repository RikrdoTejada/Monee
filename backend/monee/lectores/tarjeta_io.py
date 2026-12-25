from ..correo import Correo
from ..modelos import Lectura, Movimiento, Tipo
from .valores import leer_fecha, leer_monto, requerido

REMITENTE = "notificaciones@io.pe"


def leer(correo: Correo) -> Lectura:
    asunto = correo.asunto.lower()
    if "pagaste con éxito tu tarjeta" in asunto:
        # Las compras ya se cuentan una por una; sumar el pago las duplicaría.
        return Lectura(ignorado="pago de tarjeta")
    if "estado de cuenta" in asunto:
        return Lectura(ignorado="estado de cuenta")
    if "compra exitosa" not in asunto:
        return Lectura(error="asunto de iO no reconocido")

    monto, moneda = leer_monto(correo.campo("Total de consumo", "Total del consumo", lineas=2))
    return Lectura((
        Movimiento(
            tipo=Tipo.GASTO,
            monto=monto,
            moneda=moneda,
            fecha=leer_fecha(correo.campo("Fecha y hora")),
            contraparte=requerido(correo.campo("Empresa"), "comercio"),
            fuente="io",
            operacion=correo.campo("Número de operación"),
        ),
    ))
