"""Inicia la API y, en el servidor, también la app.

Uso: python -m monee.api

No pide contraseña: debe quedar accesible solo desde tu red privada.

Variables de entorno: MONEE_DATOS y MONEE_TITULAR, igual que el worker, y
  MONEE_HOST       dirección donde escucha (por defecto, 127.0.0.1)
  MONEE_APP        carpeta de la app compilada; sin ella solo responde la API
"""

import os

import uvicorn

from .. import entorno
from .app import crear_app

if __name__ == "__main__":
    entorno.carpeta_datos().mkdir(parents=True, exist_ok=True)
    uvicorn.run(
        crear_app(entorno.ruta_base(), entorno.titular(), os.environ.get("MONEE_APP", "")),
        host=os.environ.get("MONEE_HOST", "127.0.0.1"),
        port=8000,
    )
