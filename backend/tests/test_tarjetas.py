from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from ejemplos import IO, crudo
from monee.almacen import Almacen
from monee.api import crear_app
from monee.clasificacion import Clasificador
from monee.lectores.valores import LIMA
from monee.modelos import Lectura, Movimiento, PagoTarjeta, Tipo
from monee.tarjetas import Configuracion, Tarjetas, previo, proximo


def dia(mes, d, hora=12, anio=2026):
    return datetime(anio, mes, d, hora, tzinfo=LIMA)


HOY = dia(12, 26)


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    Clasificador(almacen)  # crea las tablas de categorías
    yield almacen
    almacen.cerrar()


@pytest.fixture
def tarjetas(almacen):
    tarjetas = Tarjetas(almacen)
    # Cierra el 20 y vence el 5. La deuda se indicó el 1 de diciembre.
    tarjetas.configurar(Configuracion("bcp", "Clásica", "1234", 300000, 20, 5, 10000), dia(12, 1))
    return tarjetas


def comprar(almacen, fecha, monto, tarjeta="1234", tipo=Tipo.GASTO, moneda="PEN", fuente="bcp"):
    operacion = str(almacen.conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0])
    with almacen.conexion as db:
        db.execute("INSERT OR IGNORE INTO correos VALUES ('c', 'r', 'a', x'', 'leido', NULL)")
        almacen._registrar(Movimiento(
            tipo, Decimal(monto), moneda, fecha, f"TIENDA {operacion}", fuente, operacion, tarjeta
        ), "c")
        return db.execute("SELECT MAX(id) FROM movimientos").fetchone()[0]


def resumen(tarjetas, ahora=HOY):
    (r,) = tarjetas.resumenes(ahora)
    return r


def test_fechas_de_cierre():
    assert proximo(20, date(2026, 12, 20)) == date(2026, 12, 20)
    assert proximo(20, date(2026, 12, 21)) == date(2027, 1, 20)
    assert proximo(31, date(2027, 2, 1)) == date(2027, 2, 28)
    assert previo(31, date(2027, 3, 31)) == date(2027, 2, 28)
    assert previo(20, date(2027, 1, 20)) == date(2026, 12, 20)


def test_deuda_y_disponible(almacen, tarjetas):
    comprar(almacen, dia(11, 30), "999.00")  # anterior a la deuda indicada
    comprar(almacen, dia(12, 10), "200.00")
    comprar(almacen, dia(12, 11), "50.00", tipo=Tipo.DEVOLUCION)
    comprar(almacen, dia(12, 12), "70.00", tarjeta="9999")  # débito
    almacen.agregar_pago(PagoTarjeta("bcp", Decimal("100.00"), "PEN", dia(12, 5)))
    r = resumen(tarjetas)
    assert r.deuda_centimos == 15000
    assert r.disponible_centimos == 285000


def test_reparte_las_compras_por_cierre(almacen, tarjetas):
    comprar(almacen, dia(12, 20, 23), "80.00")  # el mismo día del cierre
    comprar(almacen, dia(12, 21), "30.00")
    r = resumen(tarjetas)
    assert (r.ultimo.cierre, r.ultimo.vence) == (date(2026, 12, 20), date(2027, 1, 5))
    assert (r.ultimo.centimos_pen, r.ultimo.estimado, r.ultimo.pagado) == (8000, True, False)
    assert (r.en_curso.cierre, r.en_curso.vence) == (date(2027, 1, 20), date(2027, 2, 5))
    assert r.en_curso.centimos_pen == 3000

    almacen.agregar_pago(PagoTarjeta("bcp", Decimal("80.00"), "PEN", dia(12, 26)))
    assert resumen(tarjetas).ultimo.pagado


def test_cuotas_ocupan_toda_la_linea_y_se_cobran_por_partes(almacen, tarjetas):
    compra = comprar(almacen, dia(12, 10), "100.00")
    tarjetas.fijar_cuotas(compra, 3)
    r = resumen(tarjetas)
    assert r.deuda_centimos == 20000
    assert (r.ultimo.centimos_pen, r.en_curso.centimos_pen) == (3334, 3333)
    assert resumen(tarjetas, dia(3, 1, anio=2027)).en_curso.centimos_pen == 0

    tarjetas.fijar_cuotas(compra, 1)
    assert resumen(tarjetas).ultimo.centimos_pen == 10000


def test_un_duplicado_descartado_no_ocupa_linea(almacen, tarjetas):
    comprar(almacen, dia(12, 10), "40.00")
    repetida = comprar(almacen, dia(12, 11), "40.00")
    with almacen.conexion as db:
        db.execute("UPDATE movimientos SET posible_duplicado_de = 1 WHERE id = ?", (repetida,))
    assert resumen(tarjetas).deuda_centimos == 14000
    Clasificador(almacen).clasificar(repetida, 1)  # el usuario dice que sí es otra compra
    assert resumen(tarjetas).deuda_centimos == 18000


def test_avisa_de_dolares_sin_convertir(almacen, tarjetas):
    comprar(almacen, dia(12, 22), "10.00", moneda="USD")
    assert resumen(tarjetas).compras_sin_convertir == 1
    almacen.guardar_cambios({date(2026, 12, 22): Decimal("3.50")})
    r = resumen(tarjetas)
    assert (r.compras_sin_convertir, r.en_curso.centimos_pen) == (0, 3500)


def test_io_usa_el_estado_de_cuenta_del_correo(almacen):
    tarjetas = Tarjetas(almacen)
    tarjetas.configurar(Configuracion("io", "iO", None, 200000, 25, 12, 0), dia(12, 1))
    comprar(almacen, dia(12, 24), "81.00", tarjeta=None, fuente="io")
    estado = crudo(IO, "Tarjeta iO - Envío de Estado de Cuenta", [
        ("Pago total del mes", "S/90.00"), ("Pago mínimo", "S/30.00"),
        ("Pago total del mes", "$2.00"), ("Pago mínimo", "$0.00"),
        ("Último día de pago: Martes, 12 de Ene. 2027", ""),
    ])
    assert almacen.guardar("estado", estado) == {"tarjeta": 1}
    r = resumen(tarjetas)
    assert (r.ultimo.centimos_pen, r.ultimo.centimos_usd) == (9000, 200)
    assert not r.ultimo.estimado and not r.ultimo.pagado

    ahora = dia(1, 10, anio=2027)
    almacen.agregar_pago(PagoTarjeta("io", Decimal("90.00"), "PEN", dia(1, 9, anio=2027)))
    assert not resumen(tarjetas, ahora).ultimo.pagado  # faltan los dólares
    almacen.agregar_pago(PagoTarjeta("io", Decimal("2.00"), "USD", dia(1, 9, anio=2027)))
    assert resumen(tarjetas, ahora).ultimo.pagado


def test_relee_los_avisos_de_tarjeta_ignorados_por_versiones_anteriores(almacen, monkeypatch):
    pago = crudo(IO, "Pagaste con éxito tu Tarjeta iO.", [
        ("Fecha:", "Miércoles, 09 de diciembre del 2026"), ("Hora:", "02:09 p.m."),
        ("Se realizó el pago:", "S/500.00"),
    ])
    with monkeypatch.context() as antes:
        antes.setattr("monee.almacen.leer_correo", lambda c, _clave: Lectura(ignorado="pago de tarjeta"))
        almacen.guardar("pago", pago)
    assert almacen.releer_pendientes() == {"tarjeta": 1}
    assert almacen.releer_pendientes() == {}


def test_api_de_tarjetas(almacen, tmp_path):
    api = TestClient(crear_app(tmp_path / "monee.db"))
    datos = {
        "nombre": "Clásica", "linea_centimos": 300000, "dia_cierre": 20, "dia_pago": 5,
        "deuda_centimos": 10000,
    }
    pago = {"monto": "40.00", "fecha": "2099-01-01T10:00"}
    assert api.put("/api/tarjetas/bcp", json=datos).status_code == 422  # faltan los dígitos
    assert api.put("/api/tarjetas/bbva", json=datos).status_code == 422
    assert api.post("/api/tarjetas/bcp/pagos", json=pago).status_code == 404
    assert api.put("/api/tarjetas/bcp", json=datos | {"ultimos4": "1234"}).status_code == 204
    assert api.post("/api/tarjetas/bcp/pagos", json=pago).status_code == 204
    (tarjeta,) = api.get("/api/tarjetas").json()
    assert tarjeta["disponible_centimos"] == 294000
    assert tarjeta["ultimo"]["estimado"] is True

    compra = comprar(almacen, dia(12, 10), "100.00")
    assert api.put(f"/api/movimientos/{compra}/cuotas", json={"numero": 3}).status_code == 204
    assert api.put(f"/api/movimientos/{compra}/cuotas", json={"numero": 0}).status_code == 422
    assert api.put("/api/movimientos/999/cuotas", json={"numero": 3}).status_code == 404


def test_cada_cuota_cuenta_en_su_mes(almacen, tmp_path):
    api = TestClient(crear_app(tmp_path / "monee.db"))
    compra = comprar(almacen, dia(11, 30, 23), "100.00")
    comprar(almacen, dia(12, 5), "20.00")
    assert api.put(f"/api/movimientos/{compra}/cuotas", json={"numero": 3}).status_code == 204

    def mes(texto):
        return api.get("/api/movimientos", params={"mes": texto}).json()

    totales = [mes(m)["total_centimos"] for m in ("2026-10", "2026-11", "2026-12", "2027-01")]
    assert totales == [0, 3334, 5333, 3333]
    assert mes("2027-02")["movimientos"] == []
    en_diciembre = mes("2026-12")["movimientos"][-1]
    assert (en_diciembre["id"], en_diciembre["cuota"], en_diciembre["cuotas"]) == (compra, 2, 3)
    assert (en_diciembre["centimos_pen"], en_diciembre["centimos_mes"]) == (10000, 3333)

    api.put(f"/api/movimientos/{compra}/cuotas", json={"numero": 1})
    assert mes("2026-11")["total_centimos"] == 10000
    assert mes("2026-12")["total_centimos"] == 2000
