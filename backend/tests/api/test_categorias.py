import pytest

from ayudas import agregar
from monee.servicios.clasificacion import Clasificador
from monee.servicios.presupuesto import Limites, Presupuesto


def ids(api):
    return {c["nombre"]: c["id"] for c in api.get("/api/categorias").json()}


def reglas(api, id_categoria):
    return {r["texto"]: r["exacta"] for r in api.get("/api/reglas").json() if r["categoria_id"] == id_categoria}


def test_crear_y_renombrar(api):
    nueva = api.post("/api/categorias", json={"nombre": "  Mascotas "}).json()
    assert ids(api)["Mascotas"] == nueva["id"]
    ruta = f"/api/categorias/{nueva['id']}"
    assert api.put(ruta, json={"nombre": "mascotas"}).status_code == 204  # puede ser la misma
    assert api.put(ruta, json={"nombre": "EDUCACION"}).status_code == 409
    assert api.post("/api/categorias", json={"nombre": "educación"}).status_code == 409
    assert api.post("/api/categorias", json={"nombre": " "}).status_code == 422
    assert api.put("/api/categorias/999", json={"nombre": "Otra"}).status_code == 422


def test_borrar_pasa_los_gastos_y_reglas_a_otra(almacen, api):
    categorias = ids(api)
    transporte, otros = categorias["Transporte"], categorias["Otros"]
    gasto = agregar(almacen, "TIENDA NUEVA")
    Clasificador(almacen).clasificar(gasto, transporte)
    Presupuesto(almacen).guardar(Limites(None, {transporte: 5000, otros: 7000}), "2026-12")

    ruta = f"/api/categorias/{transporte}"
    assert api.delete(ruta, params={"destino": transporte}).status_code == 422
    assert api.delete(ruta).status_code == 422
    assert api.delete(ruta, params={"destino": otros}).status_code == 204
    assert "Transporte" not in ids(api)
    assert api.get(f"/api/movimientos/{gasto}").json()["categoria_id"] == otros
    assert reglas(api, otros) == {
        "CABIFY": False, "INDRIVE": False, "PRIMAX": False, "TIENDA NUEVA": True, "UBER": False,
    }
    assert Presupuesto(almacen).limites("2026-12").por_categoria == {otros: 7000}


def test_una_regla_nueva_clasifica_lo_pendiente(almacen, api):
    salud = ids(api)["Salud"]
    gasto = agregar(almacen, "BOTICA EJEMPLO LIMA")
    nueva = {"texto": "botica ejemplo", "categoria_id": salud}
    assert api.post("/api/reglas", json=nueva).status_code == 204
    assert api.get(f"/api/movimientos/{gasto}").json()["categoria_id"] == salud
    assert api.post("/api/reglas", json=nueva).status_code == 409
    assert api.post("/api/reglas", json=nueva | {"texto": "**"}).status_code == 422


@pytest.mark.parametrize("exacta", [True, False])
def test_mover_y_quitar_una_regla(almacen, api, exacta):
    categorias = ids(api)
    if exacta:
        Clasificador(almacen).clasificar(agregar(almacen, "UBER"), categorias["Salud"])
    regla = {"texto": "UBER", "exacta": exacta}
    movida = regla | {"categoria_id": categorias["Delivery"]}
    assert api.put("/api/reglas", json=movida).status_code == 204
    assert reglas(api, categorias["Delivery"])["UBER"] is exacta
    # Si hay otra regla con el mismo texto, no se toca.
    assert ("UBER" in reglas(api, categorias["Transporte"])) is exacta
    assert api.delete("/api/reglas", params=regla).status_code == 204
    assert api.delete("/api/reglas", params=regla).status_code == 404
    assert api.put("/api/reglas", json=movida).status_code == 404


def test_lo_ya_clasificado_no_cambia_con_la_regla(almacen, api):
    categorias = ids(api)
    gasto = agregar(almacen, "STEAM")
    Clasificador(almacen).clasificar_pendientes()
    api.put("/api/reglas", json={"texto": "STEAM", "exacta": False, "categoria_id": categorias["Otros"]})
    detalle = api.get(f"/api/movimientos/{gasto}").json()
    assert detalle["categoria_id"] == categorias["Entretenimiento"]
