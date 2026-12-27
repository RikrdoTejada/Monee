from ..dominio.modelos import Lectura, Movimiento, Tipo
from .correo import Correo
from .valores import leer_fecha, leer_monto, requerido

REMITENTE = "notificaciones@notificacionesbcp.com.pe"

# Avisos de seguridad y configuración. Las frases son específicas a propósito: ante un asunto
# nuevo es preferible revisar de más que ignorar un gasto.
_SIN_GASTO = (
    "constancia de envio de otp",
    "bienvenida a su billetera digital",
    "confirmación de activación de tu tarjeta",
    "constancia cambio de clave",
    "constancia de configuración de clave",
    "constancia de configuración de tarjeta",
    "tu solicitud de tarjeta de crédito ha sido procesada",
)


def leer(correo: Correo) -> Lectura:
    asunto = correo.asunto.lower()
    if "se rechazó tu compra" in asunto:
        return Lectura(ignorado="compra rechazada")
    if "realizaste un consumo" in asunto:
        return Lectura((_movimiento(correo, Tipo.GASTO, "Total del consumo"),))
    if "realizamos una devolución" in asunto:
        return Lectura((_movimiento(correo, Tipo.DEVOLUCION, "Total devuelto"),))
    if any(frase in asunto for frase in _SIN_GASTO):
        return Lectura(ignorado="aviso de seguridad o configuración")
    return Lectura(error="asunto de BCP no reconocido")


def _movimiento(correo: Correo, tipo: Tipo, etiqueta_monto: str) -> Movimiento:
    monto, moneda = leer_monto(correo.campo(etiqueta_monto, lineas=2))
    tarjeta = correo.campo(
        "Número de Tarjeta de Crédito", "Número de Tarjeta de Débito", "Número de Tarjeta"
    )
    return Movimiento(
        tipo=tipo,
        monto=monto,
        moneda=moneda,
        fecha=leer_fecha(correo.campo("Fecha y hora")),
        contraparte=requerido(correo.campo("Empresa", "Nombre del Comercio"), "comercio"),
        fuente="bcp",
        operacion=correo.campo("Número de operación"),
        tarjeta=tarjeta[-4:] if tarjeta else None,
    )
