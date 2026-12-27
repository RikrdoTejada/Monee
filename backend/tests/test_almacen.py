import pytest

from ejemplos import BCP, YAPE, crudo, reporte
from monee.almacen import Almacen
from monee.modelos import Lectura


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    yield almacen
    almacen.cerrar()


def yapeo(nombre="Persona Ej*", operacion="111", monto="11.00"):
    return crudo(YAPE, "Por tu seguridad, te notificaremos por cada yapeo que realices", [
        ("Monto de yapeo*", f"S/ {monto}"),
        ("Fecha y Hora de la operación", "16 diciembre 2026 - 04:41 p. m."),
        ("Nombre del Beneficiario", nombre),
        ("Nº de operación", operacion),
    ])


def consumo(empresa, monto="S/ 11.00"):
    return crudo(BCP, "Realizaste un consumo con tu Tarjeta de Débito BCP", [
        ("Total del consumo", monto),
        ("Fecha y hora", "16 de diciembre de 2026 - 04:41 PM"),
        ("Número de Tarjeta de Débito", "****1234"),
        ("Empresa", empresa),
        ("Número de operación", "999"),
    ])


def historial(*pagos):
    filas = [["PAGASTE", "Yo", nombre, monto, None, f"16/12/2026 {hora}"] for nombre, monto, hora in pagos]
    return crudo(YAPE, "Historial de Movimientos", excel=reporte(*filas))


def test_un_correo_se_procesa_una_sola_vez(almacen):
    assert almacen.guardar("a", yapeo()) == {"nuevo": 1}
    assert almacen.guardar("a", yapeo()) == {"repetido": 1}
    assert len(almacen.movimientos()) == 1


def test_yapeo_y_reporte_son_el_mismo_gasto_en_cualquier_orden(almacen):
    almacen.guardar("reporte", historial(("Persona Ej*", "11.00", "16:41:35")))
    assert almacen.guardar("yapeo", yapeo()) == {"unido": 1}
    (m,) = almacen.movimientos()
    assert m["centimos"] == 1100


def test_correo_bcp_y_reporte_con_nombres_recortados(almacen):
    almacen.guardar("bcp", consumo("MP*TIENDA EJEMPLO SA"))
    assert almacen.guardar("reporte", historial(("TIENDA EJEMPLO SAC", "11.00", "16:41:09"))) == {"unido": 1}
    (m,) = almacen.movimientos()
    assert m["tarjeta"] == "1234"


def test_reportes_que_se_traslapan_no_repiten_gastos(almacen):
    pagos = [("Persona Ej*", "1.00", "10:00:10"), ("Otra Per*", "2.00", "11:00:20")]
    almacen.guardar("semana1", historial(*pagos))
    assert almacen.guardar("semana2", historial(*pagos, ("Tercera*", "3.00", "12:00:30"))) == {
        "unido": 2, "nuevo": 1,
    }


def test_dos_pagos_iguales_en_el_mismo_minuto_son_dos_gastos(almacen):
    pagos = [("Persona Ej*", "11.00", "16:41:10"), ("Persona Ej*", "11.00", "16:41:50")]
    assert almacen.guardar("reporte", historial(*pagos)) == {"nuevo": 2}
    assert almacen.guardar("yapeo1", yapeo(operacion="111")) == {"unido": 1}
    assert almacen.guardar("yapeo2", yapeo(operacion="222")) == {"unido": 1}
    avisos = almacen._db.execute("SELECT DISTINCT movimiento_id FROM avisos WHERE correo_id LIKE 'yapeo%'")
    assert len(avisos.fetchall()) == 2


def test_mismo_monto_y_minuto_con_otro_nombre_queda_en_duda(almacen):
    almacen.guardar("yapeo", yapeo())
    assert almacen.guardar("bcp", consumo("BODEGA DISTINTA")) == {"dudoso": 1}
    original, dudoso = almacen.movimientos()
    assert dudoso["posible_duplicado_de"] == original["id"]


def test_dolares_y_soles_no_se_mezclan(almacen):
    almacen.guardar("yapeo", yapeo())
    assert almacen.guardar("bcp", consumo("Persona Ejemplo", "$ 11.00")) == {"nuevo": 1}


def test_lo_que_no_se_entiende_se_conserva(almacen):
    assert almacen.guardar("raro", crudo(BCP, "Asunto nuevo")) == {"revisar": 1}
    assert almacen.guardar("rechazo", crudo(BCP, "Se rechazó tu compra")) == {"ignorado": 1}
    assert almacen.movimientos() == []


def test_relee_los_pendientes_cuando_los_lectores_mejoran(almacen, monkeypatch):
    with monkeypatch.context() as version_anterior:
        version_anterior.setattr("monee.almacen.leer_correo", lambda correo, _clave: Lectura(error="?"))
        almacen.guardar("gasto", yapeo())
        almacen.guardar("aviso", crudo(YAPE, "Cambios en monto de yapeo alto"))
        almacen.guardar("raro", crudo(BCP, "Asunto nuevo"))

    assert almacen.releer_pendientes() == {"nuevo": 1, "ignorado": 1, "revisar": 1}
    assert almacen.releer_pendientes() == {"revisar": 1}
    assert len(almacen.movimientos()) == 1
