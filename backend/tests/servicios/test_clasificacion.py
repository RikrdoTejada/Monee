from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from monee import revisar
from monee.dominio.modelos import Movimiento, Tipo
from monee.dominio.nombres import clave, es_persona, es_titular
from monee.dominio.tiempo import LIMA
from monee.servicios.clasificacion import Clasificador

TITULAR = "Juan Carlos Pérez Gómez"


@pytest.fixture
def clasificador(almacen):
    return Clasificador(almacen, TITULAR)


def agregar(almacen, *nombres, tipo=Tipo.GASTO):
    """Guarda un movimiento por nombre, cada uno a distinta hora."""
    with almacen.conexion as db:
        db.execute("INSERT OR IGNORE INTO correos VALUES ('c', 'r', 'a', x'', 'leido', NULL)")
        for nombre in nombres:
            n = db.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]
            fecha = datetime(2026, 12, 1, 8, tzinfo=LIMA) + timedelta(hours=n)
            almacen._registrar(
                Movimiento(tipo, Decimal("10.00"), "PEN", fecha, nombre, "bcp", str(n)), "c"
            )


def resultado(almacen):
    return dict(almacen.conexion.execute(
        """SELECT m.contraparte, COALESCE(k.nombre, 'no cuenta') FROM clasificaciones AS c
           JOIN movimientos AS m ON m.id = c.movimiento_id
           LEFT JOIN categorias AS k ON k.id = c.categoria_id"""
    ).fetchall())


def id_de(clasificador, nombre):
    return next(c["id"] for c in clasificador.categorias() if c["nombre"] == nombre)


@pytest.mark.parametrize("nombre, esperada", [
    ("MP*TIENDA EJEMPLO SA", "TIENDA EJEMPLO"),
    ("TIENDA EJEMPLO S.A.C.", "TIENDA EJEMPLO"),
    ("WL *STEAM PURCHASE", "STEAM PURCHASE"),
    ("Café Ejemplo E.I.R.L.", "CAFE EJEMPLO"),
    ("SA", "SA"),
])
def test_clave_de_un_comercio(nombre, esperada):
    assert clave(nombre) == esperada


def test_distingue_personas_de_comercios():
    assert es_persona("PLIN-ANA MARIA EJEM") and es_persona("Ana Eje*")
    assert not es_persona("MP*TIENDA") and not es_persona("TIENDA SAC")


@pytest.mark.parametrize("nombre, esperado", [
    ("EJEMPLO PRUEBA LUIS DAR", True),
    ("EJEMPLO PRUEBA ANA", True),
    ("DE LA PRUEBA EJEMPLO ANA", True),
    ("Ana María Ejemplo", True),
    ("EJEMPLO DEPRUEBA ALEXAN", True),  # recortado por el banco
    ("EJEMPLO PRUEBA ALEXAN", False),  # más corto: no está recortado
    ("POLLERIA DON LUIS", False),
    ("BODEGA EJEMPLO ANA", False),
    ("ANA EJEMPLO S.A.C.", False),
    ("Ana Ejemplo", True),  # Yape no siempre oculta el apellido
    ("EJEMPLO ANA", False),  # con dos palabras, el nombre va primero
    ("PLAZA VEA CENTRO", False),
    ("LUIS EJEMPLO 24 H", False),
])
def test_reconoce_cobros_con_tarjeta_a_nombre_de_una_persona(nombre, esperado):
    assert es_persona(nombre) is esperado


@pytest.mark.parametrize("nombre, esperado", [
    ("Juan Per*", True),
    ("PLIN-JUAN CARLOS PER", True),
    ("PLIN - JUAN CARLOS PEREZ GOMEZ", True),
    ("Juan Gom*", True),
    ("Juan Pal*", False),
    ("Juan*", False),
    ("PLIN-CARLOS PEREZ", False),
    ("PLIN-JUAN PER GOMEZ", False),
    ("JUAN PEREZ SAC", False),
    ("JUAN PEREZ GOMEZ", False),  # un cobro con tarjeta no se descarta solo
])
def test_reconoce_al_titular(nombre, esperado):
    assert es_titular(nombre, TITULAR) is esperado
    assert not es_titular(nombre, "")


def test_reglas_iniciales(almacen, clasificador):
    agregar(almacen, "WL *STEAM PURCHASE", "UBER *TRIP", "Recarga Claro", "PLAZA VEA CENTRO",
            "TIENDA NUEVA", "WINDOWS SHOP", "PLIN-ANA WONG", "Juan Per*")
    assert clasificador.clasificar_pendientes() == {
        "clasificado": 4, "por revisar": 3, "no cuenta": 1,
    }
    assert resultado(almacen) == {
        "WL *STEAM PURCHASE": "Entretenimiento",
        "UBER *TRIP": "Transporte",
        "Recarga Claro": "Vivienda y servicios",
        "PLAZA VEA CENTRO": "Supermercado y bodega",
        "Juan Per*": "no cuenta",
    }


def test_aprende_del_usuario_y_su_regla_gana_a_la_inicial(almacen, clasificador):
    agregar(almacen, "MP*TIENDA NUEVA SA", "TIENDA NUEVA SAC", "UBER *EATS")
    salud, delivery = id_de(clasificador, "Salud"), id_de(clasificador, "Delivery")
    clasificador.clasificar(1, salud)
    clasificador.clasificar(3, delivery)
    agregar(almacen, "UBER *EATS")
    clasificador.clasificar_pendientes()
    assert resultado(almacen) == {
        "MP*TIENDA NUEVA SA": "Salud", "TIENDA NUEVA SAC": "Salud", "UBER *EATS": "Delivery",
    }


@pytest.mark.parametrize("nombre", ["Ana Eje*", "EJEMPLO PRUEBA ANA MAR"])
def test_una_persona_siempre_se_revisa_con_sugerencia(almacen, clasificador, nombre):
    agregar(almacen, nombre, nombre)
    salud = id_de(clasificador, "Salud")
    clasificador.clasificar(1, salud)
    assert clasificador.clasificar_pendientes() == {"por revisar": 1}
    ((pendiente, sugerida),) = clasificador.por_revisar()
    assert (pendiente["id"], sugerida) == (2, salud)


def test_devoluciones_se_clasifican_e_ingresos_no(almacen, clasificador):
    agregar(almacen, "STEAM", tipo=Tipo.DEVOLUCION)
    agregar(almacen, "Ana Eje*", tipo=Tipo.INGRESO)
    assert clasificador.clasificar_pendientes() == {"clasificado": 1}
    assert clasificador.por_revisar() == []


def test_un_posible_duplicado_no_se_cuenta_solo(almacen, clasificador):
    agregar(almacen, "STEAM", "STEAM")
    with almacen.conexion as db:
        db.execute("UPDATE movimientos SET posible_duplicado_de = 1 WHERE id = 2")
    assert clasificador.clasificar_pendientes() == {"clasificado": 1, "por revisar": 1}
    clasificador.no_cuenta(2)
    assert clasificador.por_revisar() == []


def test_no_repone_las_categorias_que_se_cambien(almacen, clasificador):
    with almacen.conexion as db:
        db.execute("UPDATE categorias SET nombre = 'Bodega' WHERE id = 1")
    nombres = [c["nombre"] for c in Clasificador(almacen).categorias()]
    assert len(nombres) == 11 and nombres[0] == "Bodega"


def test_revisar_en_la_terminal(almacen, clasificador, monkeypatch, capsys):
    agregar(almacen, "TIENDA NUEVA", "Ana Eje*", "TIENDA NUEVA", "OTRA TIENDA")
    respuestas = iter(["99", "6", "n", ""])
    monkeypatch.setattr("builtins.input", lambda pregunta: next(respuestas))
    revisar.revisar(clasificador)
    assert resultado(almacen) == {"TIENDA NUEVA": "Salud", "Ana Eje*": "no cuenta"}
    assert "Saltados: 1" in capsys.readouterr().out
