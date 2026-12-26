from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from monee.almacen import Almacen
from monee.api import crear_app
from monee.lectores.valores import LIMA
from monee.modelos import Movimiento, Tipo


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    yield almacen
    almacen.cerrar()


@pytest.fixture
def api(almacen, tmp_path):
    with TestClient(crear_app(tmp_path / "monee.db")) as cliente:
        yield cliente


def agregar(almacen, nombre, monto="10.00", tipo=Tipo.GASTO, moneda="PEN", dudoso_de=None):
    n = almacen.conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]
    fecha = datetime(2026, 12, 1, 8, tzinfo=LIMA) + timedelta(hours=n)
    with almacen.conexion:
        return almacen._insertar(
            Movimiento(tipo, Decimal(monto), moneda, fecha, nombre, "bcp", str(n)), dudoso_de
        )


def categoria(api, nombre):
    return next(c["id"] for c in api.get("/api/categorias").json() if c["nombre"] == nombre)


def test_total_del_mes(api, almacen):
    api.get("/api/categorias")
    original = agregar(almacen, "TIENDA", "100.00")
    agregar(almacen, "TIENDA", "30.00", Tipo.DEVOLUCION)
    agregar(almacen, "Ana Eje*", "500.00", Tipo.INGRESO)
    agregar(almacen, "TIENDA B", "100.00", dudoso_de=original)
    agregar(almacen, "STEAM", "5.00", moneda="USD")  # sin tipo de cambio todavía
    excluido = agregar(almacen, "OTRA", "7.00")
    api.put(f"/api/movimientos/{excluido}/categoria", json={"categoria_id": None})

    mes = api.get("/api/movimientos", params={"mes": "2026-12"}).json()
    assert mes["total_centimos"] == 7000
    assert len(mes["movimientos"]) == 6
    assert mes["movimientos"][0]["estado"] == "no_cuenta"
    assert api.get("/api/movimientos", params={"mes": "2026-11"}).json()["movimientos"] == []


def test_clasificar_resuelve_los_demas_del_mismo_comercio(api, almacen):
    primero = agregar(almacen, "TIENDA NUEVA")
    agregar(almacen, "TIENDA NUEVA")
    agregar(almacen, "Ana Eje*")
    salud = categoria(api, "Salud")
    assert len(api.get("/api/por-revisar").json()) == 3

    respuesta = api.put(f"/api/movimientos/{primero}/categoria", json={"categoria_id": salud})
    assert respuesta.json()["estado"] == "clasificado"
    (pendiente,) = api.get("/api/por-revisar").json()
    assert pendiente["movimiento"]["contraparte"] == "Ana Eje*"
    assert pendiente["sugerencia_id"] is None


def test_agregar_un_gasto_a_mano(api):
    gasto = {
        "monto": "42.50", "fecha": "2026-12-26T11:40", "contraparte": " FARMACIA EJEMPLO ",
        "medio": "BBVA", "categoria_id": categoria(api, "Salud"),
    }
    respuesta = api.post("/api/movimientos", json=gasto)
    assert respuesta.status_code == 201
    creado = respuesta.json()
    assert creado["centimos"] == 4250 and creado["fuente"] == "manual"
    assert creado["contraparte"] == "FARMACIA EJEMPLO"
    assert creado["fecha"] == "2026-12-26T11:40:00-05:00"
    assert api.get(f"/api/movimientos/{creado['id']}").json() == creado


def test_un_gasto_enviado_en_utc_cae_en_el_mes_de_lima(api):
    gasto = {
        "monto": "1", "fecha": "2027-01-01T03:00:00Z", "contraparte": "BODEGA",
        "medio": "Efectivo", "categoria_id": categoria(api, "Otros"),
    }
    assert api.post("/api/movimientos", json=gasto).json()["fecha"].startswith("2026-12-31T22")


@pytest.mark.parametrize("cambio", [
    {"monto": "0"}, {"monto": "1.234"}, {"monto": "abc"}, {"moneda": "EUR"},
    {"contraparte": "  "}, {"categoria_id": 999},
])
def test_rechaza_gastos_invalidos(api, cambio):
    gasto = {
        "monto": "5", "fecha": "2026-12-26T11:40", "contraparte": "BODEGA", "medio": "BBVA",
        "categoria_id": 1,
    }
    assert api.post("/api/movimientos", json=gasto | cambio).status_code == 422
    assert api.get("/api/por-revisar").json() == []


def test_errores_al_clasificar(api, almacen):
    ingreso = agregar(almacen, "Ana Eje*", tipo=Tipo.INGRESO)
    gasto = agregar(almacen, "TIENDA")
    poner = lambda id_, c: api.put(f"/api/movimientos/{id_}/categoria", json={"categoria_id": c})
    assert poner(999, 1).status_code == 404
    assert poner(ingreso, 1).status_code == 409
    assert poner(gasto, 999).status_code == 422
    assert api.get("/api/movimientos", params={"mes": "2026-13"}).status_code == 422


def test_por_revisar_dice_el_motivo(api, almacen):
    original = agregar(almacen, "TIENDA NUEVA")
    agregar(almacen, "Ana Eje*")
    agregar(almacen, "TIENDA NUEVA", dudoso_de=original)
    motivos = [p["motivo"] for p in api.get("/api/por-revisar").json()]
    assert motivos == ["comercio", "persona", "duplicado"]
