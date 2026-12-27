"""Revisa Gmail y el tipo de cambio cada cierto tiempo.

Uso: python -m monee.worker [--una-vez]

Variables de entorno:
  MONEE_DATOS      carpeta con token.json y monee.db (por defecto, "datos")
  MONEE_DESDE      fecha AAAA-MM-DD desde la que se leen correos y se cuentan gastos (obligatoria)
  MONEE_INTERVALO  segundos entre revisiones (por defecto, 300)
  MONEE_COPIAS     carpeta para la copia diaria de la base (sin ella no se hacen copias)
  MONEE_TITULAR    tu nombre completo; los pagos a ti mismo no cuentan como gasto
  MONEE_CLAVE_IO   clave de los PDF de iO; sin ella no se leen las compras del estado de cuenta
"""

import logging
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

from google.auth.exceptions import GoogleAuthError, RefreshError
from requests import RequestException

from . import entorno
from .almacen import Almacen
from .almacen.copias import copiar_si_toca
from .dominio.tiempo import LIMA
from .integraciones.bcrp import Bcrp, ErrorCambio
from .integraciones.gmail import ErrorGmail, Gmail
from .servicios.cambio import actualizar_cambio
from .servicios.clasificacion import Clasificador
from .servicios.sincronizar import sincronizar

registro = logging.getLogger("monee")


def main(argumentos: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        inicio = datetime.strptime(os.environ["MONEE_DESDE"], "%Y-%m-%d").replace(tzinfo=LIMA)
        intervalo = int(os.environ.get("MONEE_INTERVALO", "300"))
        gmail = Gmail.desde_token(entorno.carpeta_datos() / "token.json")
    except (KeyError, ValueError, OSError) as error:
        registro.error("Configuración incompleta: %r", error)
        return 2

    almacen = Almacen(entorno.ruta_base(), entorno.clave_io())
    almacen.empezar_en(inicio.date())
    if releidos := almacen.releer_pendientes():  # quizá esta versión entiende más correos
        registro.info("Correos pendientes leídos de nuevo: %s", dict(releidos))
    avisados: set[str] = set()
    bcrp = Bcrp()
    copias = os.environ.get("MONEE_COPIAS")
    clasificador = Clasificador(almacen, entorno.titular())
    while True:
        gmail_bien = _revisar(gmail, almacen, inicio)
        for motivo in set(almacen.pdf_sin_leer()) - avisados:
            registro.warning("No se leyeron compras de un estado de cuenta de iO: %s", motivo)
            avisados.add(motivo)
        _clasificar(clasificador)
        cambio_bien = _convertir(bcrp, almacen)
        copia_bien = _copiar(almacen, Path(copias)) if copias else True
        if "--una-vez" in argumentos:
            return 0 if gmail_bien and cambio_bien and copia_bien else 1
        time.sleep(intervalo)


def _revisar(gmail: Gmail, almacen: Almacen, inicio: datetime) -> bool:
    # Se registran cantidades, nunca montos ni nombres.
    try:
        total = sincronizar(gmail, almacen, inicio)
    except RefreshError:
        registro.error("Gmail rechazó el token. Ejecuta de nuevo: python -m monee.autorizar")
        return False
    except ErrorGmail as error:
        registro.warning("Gmail rechazó la consulta (%s)", error)
        return False
    except (GoogleAuthError, RequestException) as error:
        registro.warning("No se pudo leer Gmail (%s); se reintentará", type(error).__name__)
        return False
    registro.info("Revisión terminada: %s", dict(total) or "sin novedades")
    return True


def _clasificar(clasificador: Clasificador) -> None:
    total = clasificador.clasificar_pendientes()
    if total["clasificado"] or total["no cuenta"]:  # sin esto se repetiría en cada revisión
        registro.info("Clasificación: %s", dict(total))


def _convertir(bcrp: Bcrp, almacen: Almacen) -> bool:
    try:
        actualizar_cambio(bcrp, almacen)
    except (ErrorCambio, RequestException) as error:
        registro.warning("No se pudo leer el tipo de cambio (%s); se reintentará", error)
        return False
    return True


def _copiar(almacen: Almacen, carpeta: Path) -> bool:
    try:
        copia = copiar_si_toca(almacen, carpeta, datetime.now(LIMA).date())
    except (OSError, sqlite3.Error) as error:
        registro.error("No se pudo guardar la copia de seguridad: %s", error)
        return False
    if copia:
        registro.info("Copia de seguridad guardada: %s", copia.name)
    return True


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
