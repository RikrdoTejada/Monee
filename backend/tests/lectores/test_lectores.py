from datetime import date, datetime
from decimal import Decimal

import pytest

from ejemplos import BCP, IO, YAPE, consumo_bcp, correo, reporte
from monee.dominio.modelos import EstadoCuenta, PagoTarjeta, Tipo
from monee.dominio.tiempo import LIMA
from monee.lectores import leer_correo


def test_consumo_bcp_en_soles():
    (m,) = leer_correo(consumo_bcp()).movimientos
    assert m.tipo is Tipo.GASTO
    assert (m.monto, m.moneda) == (Decimal("1138.00"), "PEN")
    assert m.fecha == datetime(2026, 12, 15, 16, 30, tzinfo=LIMA)
    assert m.contraparte == "MP*TIENDA EJEMPLO SA"
    assert (m.operacion, m.tarjeta) == ("001234", "1234")


def test_consumo_bcp_en_dolares():
    (m,) = leer_correo(consumo_bcp("$ 1.01")).movimientos
    assert (m.monto, m.moneda) == (Decimal("1.01"), "USD")


@pytest.mark.parametrize("hora, esperada", [("12:05 AM", 0), ("12:05 PM", 12), ("07:05 AM", 7)])
def test_horas_de_doce(hora, esperada):
    (m,) = leer_correo(consumo_bcp(fecha=f"01 de setiembre de 2026 - {hora}")).movimientos
    assert (m.fecha.month, m.fecha.hour) == (9, esperada)


def test_devolucion_bcp():
    (m,) = leer_correo(correo(BCP, "Realizamos una devolución de una operación", [
        ("Total devuelto", "S/ 1.50"),
        ("Fecha y hora", "03 de agosto de 2026 - 08:10 AM"),
        ("Número de Tarjeta", "************1234"),
        ("Nombre del Comercio", "PLIN-PERSONA EJEMPLO"),
        ("Número de operación", "555001"),
    ])).movimientos
    assert (m.tipo, m.monto) == (Tipo.DEVOLUCION, Decimal("1.50"))


def test_compra_io():
    (m,) = leer_correo(correo(IO, "¡Compra exitosa con tu Tarjeta iO!", [
        ("Total de consumo", "S/ 45.00"),
        ("Fecha y hora", "14 de diciembre de 2026 - 09:20 AM"),
        ("Empresa", "LIBRERIA EJEMPLO"),
        ("Número de operación", "555002"),
    ])).movimientos
    assert (m.fuente, m.monto, m.contraparte) == ("io", Decimal("45.00"), "LIBRERIA EJEMPLO")


def test_recarga_yape():
    (m,) = leer_correo(correo(YAPE, "Tu recarga en Yape ha sido confirmada", [
        ("Fecha:", "07 ago. 2026 - 10:15 a. m."),
        ("Operadora:", "Claro"),
        ("Nº de operación Yape:", "00555003"),
        ("Total", ": S/ 3.0"),
    ])).movimientos
    assert (m.monto, m.contraparte, m.operacion) == (Decimal("3.0"), "Recarga Claro", "00555003")
    assert m.fecha == datetime(2026, 8, 7, 10, 15, tzinfo=LIMA)


def test_yapeo_con_simbolo_y_cifra_en_celdas_distintas():
    (m,) = leer_correo(correo(YAPE, "Por tu seguridad, te notificaremos por cada yapeo que realices", [
        ("Monto de yapeo*", "S/</b></td><td><b>11.00"),
        ("Yapero", "Yo Mis*"),
        ("Fecha y Hora de la operación", "16 diciembre 2026 - 04:41 p. m."),
        ("Nombre del Beneficiario", "Persona Ej*"),
        ("Nº de operación", "12345678"),
    ])).movimientos
    assert (m.monto, m.contraparte, m.operacion) == (Decimal("11.00"), "Persona Ej*", "12345678")
    assert m.fecha == datetime(2026, 12, 16, 16, 41, tzinfo=LIMA)


def test_reporte_yape():
    excel = reporte(
        ["PAGASTE", "Yo", "Persona Ej*", "1.00", None, "14/12/2026 15:20:23"],
        ["TE PAGÓ", "Otra Per*", "Yo", "30.00", "gracias", "13/12/2026 11:30:48"],
    )
    pago, ingreso = leer_correo(correo(YAPE, "Historial de Movimientos - 7 últimos días", excel=excel)).movimientos
    assert (pago.tipo, pago.monto, pago.contraparte) == (Tipo.GASTO, Decimal("1.00"), "Persona Ej*")
    assert (ingreso.tipo, ingreso.contraparte, ingreso.detalle) == (Tipo.INGRESO, "Otra Per*", "gracias")


@pytest.mark.parametrize("remitente, asunto", [
    (BCP, "Se rechazó tu compra por Clave PIN incorrecta"),
    ("Tienda <ofertas@example.com>", "Realizaste un consumo"),
    (BCP, "ENVIO AUTOMATICO - CONSTANCIA DE ENVIO DE OTP APPLE PAY"),
    (BCP, "ENVIO AUTOMATICO - CONSTANCIA DE ENVIO DE OTP GOOGLE PAY"),
    (BCP, "¡Le damos la bienvenida a su billetera digital! - Servicio de Notificaciones BCP"),
    (BCP, "CONFIRMACIÓN DE ACTIVACIÓN DE TU TARJETA DE CRÉDITO"),
    (BCP, "Constancia cambio de clave de Tarjeta - Banca Móvil BCP"),
    (BCP, "Constancia de Configuración de Clave - Servicio de Notificaciones BCP"),
    (BCP, "Constancia de Configuración de Tarjeta en Banca Móvil BCP"),
    (BCP, "Tu solicitud de Tarjeta de Crédito ha sido procesada exitosamente"),
    (YAPE, "Cambios en monto de yapeo alto"),
])
def test_correos_que_se_ignoran(remitente, asunto):
    lectura = leer_correo(correo(remitente, asunto))
    assert lectura.ignorado and not lectura.movimientos and not lectura.error


@pytest.mark.parametrize("dudoso", [
    correo(BCP, "Un asunto nuevo del banco"),
    correo(BCP, "Realizaste un consumo con tu Tarjeta", [("Otro formato", "S/ 5.00")]),
    consumo_bcp(monto="cinco soles"),
    correo(YAPE, "Historial de Movimientos"),
    correo(YAPE, "Historial de Movimientos", excel=b"no es un Excel"),
    correo(YAPE, "Historial de Movimientos", excel=reporte(columnas=["Otra", "tabla"])),
    correo(YAPE, "Historial de Movimientos",
           excel=reporte(["PAGASTE", "Yo", "Alguien", "abc", None, "14/12/2026 15:20:23"])),
])
def test_lo_que_no_se_entiende_va_a_revision(dudoso):
    lectura = leer_correo(dudoso)
    assert lectura.error and not lectura.movimientos


def test_pago_de_la_tarjeta_io():
    lectura = leer_correo(correo(IO, "Pagaste con éxito tu Tarjeta iO.", [
        ("Fecha:", "Miércoles, 09 de diciembre del 2026"),
        ("Hora:", "02:09 p.m."),
        ("Se realizó el pago:", "S/500.00"),
        ("Tarjeta de débito:", "****1234"),
    ]))
    fecha = datetime(2026, 12, 9, 14, 9, tzinfo=LIMA)
    assert lectura.tarjeta == (PagoTarjeta("io", Decimal("500.00"), "PEN", fecha),)
    assert not lectura.movimientos


def test_estado_de_cuenta_io():
    lectura = leer_correo(correo(IO, "Tarjeta iO - Envío de Estado de Cuenta", [
        ("Pago total del mes", "S/1,500.50"), ("Pago mínimo", "S/30.00"),
        ("Pago total del mes", "$2.50"), ("Pago mínimo", "$0.00"),
        ("Último día de pago: Jueves, 12 de Nov. 2026", ""),
    ]))
    assert lectura.tarjeta == (EstadoCuenta(
        emisor="io",
        vence=date(2026, 11, 12),
        total={"PEN": Decimal("1500.50"), "USD": Decimal("2.50")},
        minimo={"PEN": Decimal("30.00"), "USD": Decimal("0.00")},
    ),)


@pytest.mark.parametrize("asunto", ["Pagaste con éxito tu Tarjeta iO.", "Envío de Estado de Cuenta"])
def test_un_aviso_de_tarjeta_incompleto_se_revisa(asunto):
    assert leer_correo(correo(IO, asunto)).error
