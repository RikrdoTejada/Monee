from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from monee.almacen import Almacen
from monee.api import crear_app
from monee.clasificacion import Clasificador
from monee.lectores.valores import LIMA
from monee.modelos import Movimiento, Tipo
from monee.resumen import Comercio, resumir
from monee.tarjetas import Tarjetas

HOY = date(2027, 1, 3)


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    Clasificador(almacen)  # crea sus tablas, igual que la API
    Tarjetas(almacen)
    yield almacen
    almacen.cerrar()


def gastar(almacen, dia, nombre, monto, fuente="bcp", tipo=Tipo.GASTO, detalle=None, dudoso_de=None):
    n = almacen.conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]
    fecha = datetime(dia.year, dia.month, dia.day, 8, n, tzinfo=LIMA)
    tarjeta = "1234" if fuente == "bcp" else None
    movimiento = Movimiento(
        tipo, Decimal(monto), "PEN", fecha, nombre, fuente, str(n), tarjeta, detalle
    )
    with almacen.conexion:
        return almacen._insertar(movimiento, dudoso_de)


def test_los_dias_cruzan_el_cambio_de_mes(almacen):
    gastar(almacen, date(2026, 12, 27), "TIENDA", "90.00")  # hace 7 días: fuera
    gastar(almacen, date(2026, 12, 28), "TIENDA", "10.00")
    en_cuotas = gastar(almacen, date(2026, 12, 30), "TIENDA", "40.00")
    Tarjetas(almacen).fijar_cuotas(en_cuotas, 4)
    gastar(almacen, HOY, "TIENDA", "5.00")
    gastar(almacen, HOY, "CAFE", "12.00")
    gastar(almacen, HOY, "Ana Eje*", "99.00", tipo=Tipo.INGRESO)

    r = resumir(almacen.conexion, HOY)
    assert [d.centimos for d in r.dias] == [1000, 0, 1000, 0, 0, 0, 1700]
    assert r.dias[-1].fecha == HOY
    assert r.mayor_hoy["contraparte"] == "CAFE"
    # La segunda cuota cuenta en enero, pero no es un gasto de ninguno de sus días.
    assert r.total_centimos == 2700
    assert r.promedio_dia_centimos == 900
    assert [m["contraparte"] for m in r.ultimos] == ["Ana Eje*", "CAFE", "TIENDA", "TIENDA", "TIENDA"]


def test_medios_de_pago_con_mas_gasto(almacen):
    gastar(almacen, HOY, "TIENDA", "30.00")
    gastar(almacen, HOY, "TIENDA", "10.00", tipo=Tipo.DEVOLUCION)
    gastar(almacen, HOY, "Ana Eje*", "15.00", "yape", detalle="almuerzo")
    gastar(almacen, HOY, "Luis Mue*", "10.00", "yape", detalle="taxi")
    gastar(almacen, HOY, "BODEGA", "4.00", "manual", detalle="Efectivo")
    gastar(almacen, HOY, "BODEGA", "3.00", "manual", detalle="efectivo ")
    gastar(almacen, HOY, "BODEGA", "1.00", "manual", detalle="BBVA")

    medios = resumir(almacen.conexion, HOY).medios
    assert [(m.fuente, m.tarjeta, m.centimos) for m in medios] == [
        ("yape", None, 2500), ("bcp", "1234", 2000), ("manual", None, 700),
    ]
    assert medios[0].detalle is None  # el mensaje de Yape no es un medio de pago
    assert medios[2].detalle.strip().lower() == "efectivo"


def test_comercios_con_mas_compras(almacen):
    gastar(almacen, date(2026, 12, 31), "TIENDA", "10.00")  # otro mes
    original = gastar(almacen, HOY, "MP*TIENDA SAC", "10.00")
    gastar(almacen, HOY, "TIENDA", "20.00")
    gastar(almacen, HOY, "TIENDA", "10.00", dudoso_de=original)
    gastar(almacen, HOY, "MUEBLES", "900.00")
    gastar(almacen, HOY, "MUEBLES", "900.00", tipo=Tipo.DEVOLUCION)
    for _ in range(3):
        gastar(almacen, HOY, "Ana Eje*", "5.00", "yape")

    assert resumir(almacen.conexion, HOY).comercios == [
        Comercio("TIENDA", 2, 3000), Comercio("MUEBLES", 1, 90000),
    ]


def test_api_sin_movimientos(tmp_path):
    with TestClient(crear_app(tmp_path / "monee.db", "ANA EJEMPLO PRUEBA")) as api:
        r = api.get("/api/resumen").json()
    assert r["nombre"] == "Ana"
    assert (r["total_centimos"], r["limite_centimos"], r["mayor_hoy"]) == (0, None, None)
    assert len(r["dias"]) == 7
    assert r["medios"] == r["comercios"] == r["ultimos"] == []


def test_api_con_un_gasto_de_hoy(tmp_path):
    with TestClient(crear_app(tmp_path / "monee.db")) as api:
        api.post("/api/movimientos", json={
            "monto": "8.50", "fecha": f"{datetime.now(LIMA):%Y-%m-%dT%H:%M}",
            "contraparte": "BODEGA", "medio": "Efectivo",
            "categoria_id": api.get("/api/categorias").json()[0]["id"],
        })
        r = api.get("/api/resumen").json()
    assert r["nombre"] == ""
    assert r["mayor_hoy"]["contraparte"] == r["ultimos"][0]["contraparte"] == "BODEGA"
    assert r["dias"][-1]["centimos"] == 850
    assert r["comercios"] == [{"nombre": "BODEGA", "compras": 1, "centimos": 850}]
