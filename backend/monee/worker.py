"""Revisa Gmail y el tipo de cambio cada cierto tiempo.

Uso: python -m monee.worker [--una-vez]

Variables de entorno:
  MONEE_DATOS      carpeta con token.json y monee.db (por defecto, "datos")
  MONEE_DESDE      fecha AAAA-MM-DD desde la que se leen correos (obligatoria)
  MONEE_INTERVALO  segundos entre revisiones (por defecto, 300)
"""

import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from google.auth.exceptions import GoogleAuthError, RefreshError
from requests import RequestException

from .almacen import Almacen
from .cambio import Bcrp, ErrorCambio, actualizar_cambio
from .gmail import ErrorGmail, Gmail
from .lectores.valores import LIMA
from .sincronizar import sincronizar

registro = logging.getLogger("monee")


def main(argumentos: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    datos = Path(os.environ.get("MONEE_DATOS", "datos"))
    try:
        inicio = datetime.strptime(os.environ["MONEE_DESDE"], "%Y-%m-%d").replace(tzinfo=LIMA)
        intervalo = int(os.environ.get("MONEE_INTERVALO", "300"))
        gmail = Gmail.desde_token(datos / "token.json")
    except (KeyError, ValueError, OSError) as error:
        registro.error("Configuración incompleta: %r", error)
        return 2

    almacen = Almacen(datos / "monee.db")
    if releidos := almacen.releer_pendientes():  # quizá esta versión entiende más correos
        registro.info("Correos por revisar leídos de nuevo: %s", dict(releidos))
    bcrp = Bcrp()
    while True:
        gmail_bien = _revisar(gmail, almacen, inicio)
        cambio_bien = _convertir(bcrp, almacen)
        if "--una-vez" in argumentos:
            return 0 if gmail_bien and cambio_bien else 1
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


def _convertir(bcrp: Bcrp, almacen: Almacen) -> bool:
    try:
        actualizar_cambio(bcrp, almacen)
    except (ErrorCambio, RequestException) as error:
        registro.warning("No se pudo leer el tipo de cambio (%s); se reintentará", error)
        return False
    return True


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
