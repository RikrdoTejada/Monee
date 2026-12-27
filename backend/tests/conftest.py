import pytest
from fastapi.testclient import TestClient

from monee.almacen import Almacen
from monee.api import crear_app


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    yield almacen
    almacen.cerrar()


@pytest.fixture
def api(tmp_path):
    """Usa la misma base que `almacen`."""
    with TestClient(crear_app(tmp_path / "monee.db")) as cliente:
        yield cliente
