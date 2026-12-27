from datetime import date, datetime, timedelta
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


def a_mano(api, **cambios):
    return {
        "monto": "42.50", "fecha": "2026-12-26T11:40", "contraparte": "FARMACIA", "medio": "BBVA",
        "categoria_id": categoria(api, "Salud"),
    } | cambios


def test_la_descripcion_empieza_con_el_mensaje_de_yape(api, almacen):
    with almacen.conexion:
        yapeo = almacen._insertar(Movimiento(
            Tipo.GASTO, Decimal("8"), "PEN", datetime(2026, 12, 1, tzinfo=LIMA), "Ana Eje*", "yape",
            detalle="menú",
        ))
    ruta = f"/api/movimientos/{yapeo}"
    assert api.get(ruta).json()["descripcion"] == "menú"
    cambiada = api.put(f"{ruta}/descripcion", json={"texto": " almuerzo "}).json()
    assert (cambiada["descripcion"], cambiada["detalle"]) == ("almuerzo", "menú")
    assert api.put(f"{ruta}/descripcion", json={"texto": ""}).json()["descripcion"] is None
    assert api.put(f"{ruta}/descripcion", json={"texto": "a" * 201}).status_code == 422
    assert api.put("/api/movimientos/999/descripcion", json={"texto": "x"}).status_code == 404


def test_corregir_y_borrar_un_gasto_manual(api, almacen):
    gasto = api.post("/api/movimientos", json=a_mano(api, descripcion="vitaminas")).json()
    assert (gasto["descripcion"], gasto["editable"]) == ("vitaminas", True)
    ruta = f"/api/movimientos/{gasto['id']}"

    nuevo = a_mano(api, monto="24.50", contraparte="BOTICA", medio="Efectivo", descripcion="")
    corregido = api.put(ruta, json=nuevo).json()
    assert (corregido["centimos"], corregido["contraparte"], corregido["detalle"]) == (
        2450, "BOTICA", "Efectivo"
    )
    assert corregido["descripcion"] is None

    dudoso = agregar(almacen, "BOTICA X", dudoso_de=gasto["id"])
    api.put(f"{ruta}/cuotas", json={"numero": 3})
    assert api.delete(ruta).status_code == 204
    assert api.get(ruta).status_code == 404
    assert api.get(f"/api/movimientos/{dudoso}").json()["posible_duplicado_de"] is None


def test_lo_que_aviso_el_banco_no_se_corrige_ni_se_borra(api, almacen):
    del_banco = agregar(almacen, "TIENDA")
    # Un gasto manual que después avisó el banco tampoco: borrarlo perdería el aviso.
    avisado = api.post("/api/movimientos", json=a_mano(api)).json()["id"]
    with almacen.conexion as db:
        db.execute("INSERT INTO correos VALUES ('c', 'r', 'a', x'', 'leido', NULL)")
        db.execute("INSERT INTO avisos VALUES (?, 'c', 'bcp', '1')", (avisado,))
    for id_movimiento in (del_banco, avisado):
        ruta = f"/api/movimientos/{id_movimiento}"
        assert api.put(ruta, json=a_mano(api)).status_code == 409
        assert api.delete(ruta).status_code == 409


def test_oculta_lo_anterior_al_primer_dia(api, almacen):
    with almacen.conexion:
        for dia in (datetime(2026, 11, 30, 23, 59), datetime(2026, 12, 1)):
            almacen._insertar(Movimiento(
                Tipo.GASTO, Decimal("8"), "PEN", dia.replace(tzinfo=LIMA), "Ana Eje*", "yape"
            ))
    api.post("/api/movimientos", json=a_mano(api, fecha="2026-11-15T10:00"))

    def visibles():
        noviembre = api.get("/api/movimientos", params={"mes": "2026-11"}).json()
        return len(api.get("/api/por-revisar").json()), noviembre["total_centimos"]

    assert visibles() == (2, 5050)
    almacen.empezar_en(date(2026, 12, 1))
    assert visibles() == (1, 4250)  # en noviembre queda lo escrito a mano
    almacen.empezar_en(date(2026, 11, 1))
    assert visibles() == (2, 5050)


def test_sirve_la_app_junto_a_la_api(tmp_path):
    carpeta = tmp_path / "app"
    (carpeta / "assets").mkdir(parents=True)
    (carpeta / "index.html").write_text("Monee")
    (carpeta / "assets" / "app-abc.js").write_text("1")
    cliente = TestClient(crear_app(tmp_path / "monee.db", carpeta_app=str(carpeta)))

    inicio = cliente.get("/")
    assert (inicio.text, inicio.headers["cache-control"]) == ("Monee", "no-cache")
    assert "immutable" in cliente.get("/assets/app-abc.js").headers["cache-control"]
    assert cliente.get("/api/categorias").status_code == 200
    assert cliente.get("/api/no-existe").status_code == 404
    assert cliente.get("/monee.db").status_code == 404
