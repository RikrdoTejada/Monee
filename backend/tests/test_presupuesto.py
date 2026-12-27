from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from monee.almacen import Almacen
from monee.api import crear_app
from monee.lectores.valores import LIMA
from monee.presupuesto import Limites, Presupuesto
from test_api import agregar

MES = datetime.now(LIMA).strftime("%Y-%m")


@pytest.fixture
def api(tmp_path):
    with TestClient(crear_app(tmp_path / "monee.db")) as cliente:
        yield cliente


def test_un_cambio_no_toca_los_meses_anteriores(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    presupuesto = Presupuesto(almacen)
    presupuesto.guardar(Limites(180000, {1: 50000, 2: 30000}), "2026-12")
    presupuesto.guardar(Limites(200000, {1: 60000}), "2027-02")

    assert presupuesto.limites("2026-11") == Limites(None, {})
    assert presupuesto.limites("2027-01") == Limites(180000, {1: 50000, 2: 30000})
    assert presupuesto.limites("2027-03") == Limites(200000, {1: 60000})

    presupuesto.guardar(Limites(None, {2: 100}), "2027-02")  # corregir en el mismo mes
    assert presupuesto.limites("2027-02") == Limites(None, {2: 100})
    almacen.cerrar()


def test_compara_el_gasto_con_los_limites(api):
    def gastar(monto, categoria):
        api.post("/api/movimientos", json={
            "monto": monto, "fecha": f"{MES}-01T00:30", "contraparte": "TIENDA", "medio": "BBVA",
            "categoria_id": categoria,
        }).raise_for_status()

    gastar("80.00", 1)
    gastar("20.50", 2)
    entrada = {"general_centimos": 100000, "categorias": {"1": 7000}}
    assert api.put("/api/presupuesto", json=entrada).status_code == 204

    r = api.get("/api/presupuesto", params={"mes": MES}).json()
    assert (r["gastado_centimos"], r["limite_centimos"], r["por_revisar_centimos"]) == (
        10050, 100000, 0
    )
    assert r["categorias"][:2] == [
        {"categoria_id": 1, "gastado_centimos": 8000, "limite_centimos": 7000},
        {"categoria_id": 2, "gastado_centimos": 2050, "limite_centimos": None},
    ]
    mes = api.get("/api/movimientos", params={"mes": MES}).json()
    assert mes["limite_centimos"] == 100000


def test_lo_que_falta_revisar_va_aparte(api, tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    agregar(almacen, "COMERCIO NUEVO", "30.00")
    almacen.cerrar()
    r = api.get("/api/presupuesto", params={"mes": "2026-12"}).json()
    assert (r["gastado_centimos"], r["por_revisar_centimos"]) == (3000, 3000)
    assert sum(c["gastado_centimos"] for c in r["categorias"]) == 0


@pytest.mark.parametrize("entrada", [
    {"general_centimos": 0, "categorias": {}},
    {"general_centimos": None, "categorias": {"1": -5}},
    {"general_centimos": None, "categorias": {"999": 100}},
])
def test_rechaza_limites_invalidos(api, entrada):
    assert api.put("/api/presupuesto", json=entrada).status_code == 422
