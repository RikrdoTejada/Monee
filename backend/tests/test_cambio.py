from datetime import date, datetime
from decimal import Decimal

import pytest
import requests

from monee import worker
from monee.almacen import Almacen
from monee.cambio import Bcrp, ErrorCambio, actualizar_cambio
from monee.lectores.valores import LIMA
from monee.modelos import Movimiento, Tipo

VIERNES, DOMINGO, LUNES = date(2026, 12, 11), date(2026, 12, 13), date(2026, 12, 14)


class SesionFalsa:
    def __init__(self, datos):
        self.datos = datos
        self.urls = []

    def get(self, url, timeout):
        self.urls.append(url)
        respuesta = requests.Response()
        respuesta.status_code = 200
        respuesta.json = lambda: self.datos
        return respuesta


def periodos(**valores):
    """periodos(d11_Dic_26="3.75") imita la respuesta del BCRP."""
    return {
        "periods": [
            {"name": nombre[1:].replace("_", "."), "values": [valor]}
            for nombre, valor in valores.items()
        ]
    }


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    yield almacen
    almacen.cerrar()


def comprar(almacen, dia, monto="10.00", moneda="USD"):
    fecha = datetime(dia.year, dia.month, dia.day, 23, 30, tzinfo=LIMA)
    with almacen._db:
        almacen._db.execute(
            "INSERT OR IGNORE INTO correos VALUES ('c', 'r', 'a', x'', 'leido', NULL)"
        )
        almacen._registrar(
            Movimiento(Tipo.GASTO, Decimal(monto), moneda, fecha, "TIENDA", "bcp", str(dia)), "c"
        )


def soles(almacen):
    return [fila["centimos_pen"] for fila in almacen.movimientos()]


def test_lee_fechas_y_omite_dias_sin_dato():
    sesion = SesionFalsa(periodos(d11_Dic_26="3.751", d08_Dic_26="n.d.", d01_Set_26="3.7"))
    assert Bcrp(sesion).ventas(VIERNES, LUNES) == {
        VIERNES: Decimal("3.751"),
        date(2026, 9, 1): Decimal("3.7"),
    }
    assert sesion.urls[0].endswith("/PD04640PD/json/2026-12-11/2026-12-14/esp")


@pytest.mark.parametrize("datos", [{}, [], periodos(d11_Xyz_26="3.7"), periodos(d11_Dic_26="?")])
def test_avisa_si_la_respuesta_cambia_de_formato(datos):
    with pytest.raises(ErrorCambio):
        Bcrp(SesionFalsa(datos)).ventas(VIERNES, LUNES)


def test_convierte_sin_tocar_el_monto_original(almacen):
    comprar(almacen, VIERNES, "19.99")
    comprar(almacen, VIERNES, "5.00", "PEN")
    assert soles(almacen) == [None, 500]
    almacen.guardar_cambios({VIERNES: Decimal("3.751")})
    assert soles(almacen) == [7498, 500]  # 19.99 × 3.751 = 74.98249
    assert almacen.movimientos()[0]["centimos"] == 1999


def test_el_domingo_usa_el_cambio_del_viernes(almacen):
    comprar(almacen, DOMINGO)
    almacen.guardar_cambios({VIERNES: Decimal("3.70"), LUNES: Decimal("3.90")})
    assert soles(almacen) == [3700]
    assert almacen.primer_dia_sin_cambio() is None


def test_el_cambio_provisional_se_corrige_al_publicarse_el_del_dia(almacen):
    comprar(almacen, LUNES)
    almacen.guardar_cambios({VIERNES: Decimal("3.70")})
    assert soles(almacen) == [3700]
    assert almacen.primer_dia_sin_cambio() == LUNES
    almacen.guardar_cambios({LUNES: Decimal("3.90")})
    assert soles(almacen) == [3900]


def test_no_usa_un_cambio_demasiado_antiguo(almacen):
    comprar(almacen, LUNES)
    almacen.guardar_cambios({date(2026, 11, 30): Decimal("3.70")})
    assert soles(almacen) == [None]


def test_solo_consulta_si_hay_dolares_y_como_mucho_cada_hora(almacen):
    sesion = SesionFalsa(periodos(d11_Dic_26="3.70"))
    comprar(almacen, LUNES, moneda="PEN")
    actualizar_cambio(Bcrp(sesion), almacen)
    assert sesion.urls == []

    comprar(almacen, LUNES)
    actualizar_cambio(Bcrp(sesion), almacen)
    actualizar_cambio(Bcrp(sesion), almacen)
    assert len(sesion.urls) == 1
    assert "/2026-12-04/" in sesion.urls[0]


def test_no_deja_huecos_desde_el_ultimo_cambio_guardado(almacen):
    almacen.guardar_cambios({date(2026, 11, 2): Decimal("3.70")})
    comprar(almacen, LUNES)
    sesion = SesionFalsa(periodos(d14_Dic_26="3.70"))
    actualizar_cambio(Bcrp(sesion), almacen)
    assert "/2026-11-02/" in sesion.urls[0]


def test_un_fallo_del_bcrp_no_detiene_al_worker(almacen):
    comprar(almacen, LUNES)
    assert worker._convertir(Bcrp(SesionFalsa({})), almacen) is False
    assert soles(almacen) == [None]
