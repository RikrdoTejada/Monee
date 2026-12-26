import base64
from datetime import UTC, datetime

import pytest
import requests

from ejemplos import BCP, YAPE, crudo
from monee import worker
from monee.almacen import Almacen
from monee.gmail import ErrorGmail, Gmail
from monee.sincronizar import sincronizar

INICIO = datetime(2026, 12, 1, tzinfo=UTC)
RECHAZO = crudo(BCP, "Se rechazó tu compra")
RARO = crudo(YAPE, "Un asunto nuevo")


class SesionFalsa:
    """Imita la API de Gmail, con un correo por página."""

    def __init__(self, correos):
        self.correos = correos
        self.consultas = []
        self.descargas = []
        self.falla_en = None

    def get(self, url, params, timeout):
        respuesta = requests.Response()
        respuesta.status_code = 200
        id_correo = url.rpartition("/")[2]
        if id_correo == "messages":
            self.consultas.append(params["q"])
            ids, i = list(self.correos), int(params.get("pageToken", 0))
            datos = {"messages": [{"id": ids[i]}]} if ids else {"resultSizeEstimate": 0}
            if i + 1 < len(ids):
                datos["nextPageToken"] = str(i + 1)
        else:
            if id_correo == self.falla_en:
                respuesta.status_code = 503
            self.descargas.append(id_correo)
            datos = {"raw": base64.urlsafe_b64encode(self.correos[id_correo]).decode().rstrip("=")}
        respuesta.json = lambda: datos
        return respuesta


@pytest.fixture
def almacen(tmp_path):
    almacen = Almacen(tmp_path / "monee.db")
    yield almacen
    almacen.cerrar()


def test_recorre_todas_las_paginas_y_filtra_por_remitente(almacen):
    sesion = SesionFalsa({"a": RECHAZO, "b": RARO})
    assert sincronizar(Gmail(sesion), almacen, INICIO) == {"ignorado": 1, "revisar": 1}
    assert "notificaciones@io.pe" in sesion.consultas[0]
    assert sesion.consultas[0].endswith(f"after:{int(INICIO.timestamp())}")


def test_no_descarga_dos_veces_el_mismo_correo(almacen):
    sesion = SesionFalsa({"a": RECHAZO})
    sincronizar(Gmail(sesion), almacen, INICIO)
    sesion.correos["b"] = RARO
    assert sincronizar(Gmail(sesion), almacen, INICIO) == {"revisar": 1}
    assert sesion.descargas == ["a", "b"]


def test_nunca_busca_antes_del_inicio(almacen):
    sesion = SesionFalsa({})
    futuro = datetime(2999, 1, 1, tzinfo=UTC)
    sincronizar(Gmail(sesion), almacen, futuro)
    sincronizar(Gmail(sesion), almacen, futuro)
    assert sesion.consultas[1].endswith(f"after:{int(futuro.timestamp())}")


def test_si_falla_a_mitad_se_retoma_sin_perder_nada(almacen):
    sesion = SesionFalsa({"a": RECHAZO, "b": RARO})
    sesion.falla_en = "b"
    assert worker._revisar(Gmail(sesion), almacen, INICIO) is False
    assert almacen.conoce("a") and not almacen.conoce("b")
    assert almacen.leer_ajuste("ultima_sincronizacion") is None

    sesion.falla_en = None
    assert worker._revisar(Gmail(sesion), almacen, INICIO) is True
    assert almacen.conoce("b")


def test_sin_configuracion_el_worker_avisa_y_termina(monkeypatch, tmp_path):
    monkeypatch.delenv("MONEE_DESDE", raising=False)
    monkeypatch.setenv("MONEE_DATOS", str(tmp_path))
    assert worker.main(["--una-vez"]) == 2


@pytest.mark.parametrize(
    ("cuerpo", "esperado"),
    [
        ({"error": {"errors": [{"reason": "accessNotConfigured"}]}}, "activa la API de Gmail"),
        ({"error": {"errors": [{"reason": "insufficientPermissions"}]}}, "monee.autorizar"),
        ({"error": {"errors": [{"reason": "otro"}]}}, "código 403, otro"),
        ({}, "código 403, sin detalle"),
    ],
)
def test_explica_por_que_gmail_rechaza_la_consulta(cuerpo, esperado):
    respuesta = requests.Response()
    respuesta.status_code = 403
    respuesta.json = lambda: cuerpo

    class Sesion:
        def get(self, *args, **kwargs):
            return respuesta

    with pytest.raises(ErrorGmail, match=esperado):
        Gmail(Sesion()).original("a")
