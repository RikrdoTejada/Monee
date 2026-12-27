"""Une las rutas de la API y, en el servidor, los archivos de la app."""

from pathlib import Path

from fastapi import FastAPI

from .estaticos import ArchivosApp
from .rutas import TODAS


def crear_app(ruta: Path, titular: str = "", carpeta_app: str = "") -> FastAPI:
    app = FastAPI(title="Monee")
    app.state.ruta = ruta
    app.state.titular = titular
    for rutas in TODAS:
        app.include_router(rutas, prefix="/api")
    if carpeta_app:
        app.mount("/", ArchivosApp(directory=carpeta_app, html=True))  # después de /api
    return app
