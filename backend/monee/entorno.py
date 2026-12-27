"""Variables de entorno que comparten los comandos."""

import os
from pathlib import Path


def carpeta_datos() -> Path:
    return Path(os.environ.get("MONEE_DATOS", "datos"))


def ruta_base() -> Path:
    return carpeta_datos() / "monee.db"


def titular() -> str:
    return os.environ.get("MONEE_TITULAR", "")


def clave_io() -> str:
    return os.environ.get("MONEE_CLAVE_IO", "")
