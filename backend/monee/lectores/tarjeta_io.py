from ..dominio.modelos import EstadoCuenta, Lectura, Movimiento, PagoTarjeta, Tipo
from .correo import Correo
from .estado_io import leer_compras
from .valores import FormatoDesconocido, leer_dia, leer_fecha, leer_monto, requerido

REMITENTE = "notificaciones@io.pe"
COMPRAS_LEIDAS = "compras leídas"


def leer(correo: Correo, clave: str = "") -> Lectura:
    """`clave` abre el PDF del estado de cuenta."""
    asunto = correo.asunto.lower()
    if "pagaste con éxito tu tarjeta" in asunto:
        return Lectura(tarjeta=_pagos(correo))
    if "estado de cuenta" in asunto:
        compras, nota = _compras(correo, clave)
        return Lectura(compras, tarjeta=(_estado_cuenta(correo),), nota=nota)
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


def _compras(correo: Correo, clave: str) -> tuple[tuple[Movimiento, ...], str]:
    """Si el PDF no se puede leer, el total y la fecha del correo todavía sirven."""
    pdf = next((c for n, c in correo.adjuntos.items() if n.lower().endswith(".pdf")), None)
    if pdf is None:
        return (), "el correo no trae el PDF"
    if not clave:
        return (), "falta definir MONEE_CLAVE_IO"
    try:
        return leer_compras(pdf, clave), COMPRAS_LEIDAS
    except FormatoDesconocido as error:
        return (), str(error)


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
