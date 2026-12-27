from datetime import date
from decimal import Decimal

import pytest

from ejemplos import CLAVE, IO, correo_estado_io, crudo, estado_io
from monee.almacen import Almacen
from monee.dominio.modelos import Tipo
from monee.lectores.estado_io import leer_compras
from monee.lectores.valores import FormatoDesconocido

TIENDA = ("24-DIC", "TIENDA EJEMPLO", "81.00", None)


def compra(nombre="TIENDA EJEMPLO SAC", dia="24", operacion="1", monto="81.00"):
    return crudo(IO, "¡Compra exitosa con tu Tarjeta iO!", [
        ("Total del consumo", f"S/ {monto}"), ("Empresa", nombre),
        ("Fecha y hora", f"{dia} de diciembre de 2026 - 10:16 AM"),
        ("Número de operación", operacion),
    ])


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "monee.db"


@pytest.fixture
def almacen(ruta):
    almacen = Almacen(ruta, CLAVE)
    yield almacen
    almacen.cerrar()


def test_lee_compras_en_soles_y_dolares():
    pdf = estado_io(
        ("25-NOV", "BODEGA UNO", "1100.50", None),
        ("28-NOV", "SERVICIO*WEB 01M", None, "3.99"),
        TIENDA,
        abonos=[("09-DIC", "PAGO DE TARJETA iO", "662.00", None),
                ("10-DIC", "DEVOLUCION TIENDA", "20.00", None)],
    )
    devolucion, bodega, web, tienda = leer_compras(pdf, CLAVE)
    assert (devolucion.tipo, devolucion.monto) == (Tipo.DEVOLUCION, Decimal("20.00"))
    assert (bodega.monto, bodega.moneda, bodega.contraparte) == (
        Decimal("1100.50"), "PEN", "BODEGA UNO"
    )
    assert (web.monto, web.moneda) == (Decimal("3.99"), "USD")
    assert tienda.fecha.date() == date(2026, 12, 24) and tienda.sin_hora


@pytest.mark.parametrize(("pdf", "clave", "motivo"), [
    (estado_io(TIENDA), "otra", "clave"),
    (estado_io(TIENDA, subtotal=("99.00", "0.00")), CLAVE, "subtotal"),
    (estado_io(TIENDA, cuotas="50.00"), CLAVE, "subtotal"),
    (b"no es un PDF", CLAVE, "abrir"),
])
def test_no_usa_un_pdf_dudoso(pdf, clave, motivo):
    with pytest.raises(FormatoDesconocido, match=motivo):
        leer_compras(pdf, clave)


@pytest.mark.parametrize("primero", ["compra", "estado"])
def test_une_la_compra_avisada_por_correo(almacen, primero):
    correos = [("compra", compra()), ("estado", correo_estado_io(
        estado_io(("20-DIC", "OTRA TIENDA", "95.00", None), TIENDA)
    ))]
    for id_correo, original in correos if primero == "compra" else reversed(correos):
        almacen.guardar(id_correo, original)
    otra, tienda = almacen.movimientos()
    assert (otra["contraparte"], otra["posible_duplicado_de"]) == ("OTRA TIENDA", None)
    assert (tienda["fecha"][11:16], tienda["operacion"]) == ("10:16", "1")


def test_dos_compras_iguales_son_dos(almacen):
    almacen.guardar("compra", compra())
    total = almacen.guardar("estado", correo_estado_io(estado_io(TIENDA, TIENDA)))
    assert total == {"unido": 1, "nuevo": 1, "tarjeta": 1}


def test_pregunta_si_solo_coincide_en_parte(almacen):
    almacen.guardar("compra", compra(nombre="NOMBRE DISTINTO"))
    almacen.guardar("vispera", compra(dia="19", operacion="2", monto="95.00"))
    total = almacen.guardar("estado", correo_estado_io(
        estado_io(("20-DIC", "TIENDA EJEMPLO", "95.00", None), TIENDA)
    ))
    assert total == {"dudoso": 2, "tarjeta": 1}


def test_relee_el_pdf_cuando_ya_tiene_la_clave(ruta):
    sin_clave = Almacen(ruta)
    assert sin_clave.guardar("e", correo_estado_io(estado_io(TIENDA))) == {"tarjeta": 1}
    assert sin_clave.releer_pendientes() == {}
    assert sin_clave.pdf_sin_leer() == ["falta definir MONEE_CLAVE_IO"]
    with sin_clave.conexion as db:
        db.execute("UPDATE correos SET motivo = NULL")  # como lo guardaban versiones anteriores
    sin_clave.cerrar()

    con_clave = Almacen(ruta, CLAVE)
    assert con_clave.releer_pendientes() == {"nuevo": 1, "tarjeta": 1}
    assert con_clave.releer_pendientes() == {}
    assert con_clave.pdf_sin_leer() == []
    con_clave.cerrar()
