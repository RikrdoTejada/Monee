from datetime import date, timedelta

import pytest

from ejemplos import BCP, crudo
from monee import worker
from monee.almacen import Almacen
from monee.copias import copiar_si_toca

HOY = date(2026, 12, 20)


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    yield almacen
    almacen.cerrar()


@pytest.fixture
def carpeta(tmp_path):
    carpeta = tmp_path / "copias"
    carpeta.mkdir()
    return carpeta


def test_la_copia_se_puede_abrir_y_tiene_los_datos(almacen, carpeta):
    almacen.guardar("a", crudo(BCP, "Asunto nuevo"))
    copia = Almacen(copiar_si_toca(almacen, carpeta, HOY))
    assert copia.conoce("a")
    copia.cerrar()


def test_hace_una_sola_copia_por_dia(almacen, carpeta):
    assert copiar_si_toca(almacen, carpeta, HOY)
    assert copiar_si_toca(almacen, carpeta, HOY) is None


def test_conserva_las_14_mas_recientes(almacen, carpeta):
    for dias in range(20):
        copiar_si_toca(almacen, carpeta, HOY + timedelta(days=dias))
    nombres = sorted(archivo.name for archivo in carpeta.iterdir())
    assert len(nombres) == 14
    assert nombres[0] == "monee-2026-12-26.db"


def test_si_falla_la_copia_el_worker_sigue(almacen, tmp_path):
    assert worker._copiar(almacen, tmp_path / "no-existe") is False
