from ..correo import Correo
from ..modelos import EstadoCuenta, Lectura, Movimiento, PagoTarjeta, Tipo
from .valores import FormatoDesconocido, leer_dia, leer_fecha, leer_monto, requerido

REMITENTE = "notificaciones@io.pe"


def leer(correo: Correo) -> Lectura:
    asunto = correo.asunto.lower()
    if "pagaste con éxito tu tarjeta" in asunto:
        return Lectura(tarjeta=_pagos(correo))
    if "estado de cuenta" in asunto:
        return Lectura(tarjeta=(_estado_cuenta(correo),))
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


def _pagos(correo: Correo) -> tuple[PagoTarjeta, ...]:
    # Soles y dólares se pagan por separado, así que podría haber un monto de cada uno.
    fecha = leer_fecha(f"{correo.campo('Fecha')} - {correo.campo('Hora')}")
    montos = [leer_monto(texto) for texto in correo.campos("Se realizó el pago", lineas=2)]
    if not montos:
        raise FormatoDesconocido("el pago de iO no trae el monto")
    return tuple(PagoTarjeta("io", monto, moneda, fecha) for monto, moneda in montos)


def _estado_cuenta(correo: Correo) -> EstadoCuenta:
    return EstadoCuenta(
        emisor="io",
        vence=leer_dia(correo.campo("Último día de pago")),
        total=_por_moneda(correo, "Pago total del mes"),
        minimo=_por_moneda(correo, "Pago mínimo"),
    )


def _por_moneda(correo: Correo, etiqueta: str) -> dict:
    montos = {}
    for texto in correo.campos(etiqueta, lineas=2):
        monto, moneda = leer_monto(texto)
        montos[moneda] = monto
    if "PEN" not in montos:
        raise FormatoDesconocido(f"el estado de cuenta no trae {etiqueta.lower()!r} en soles")
    return montos
