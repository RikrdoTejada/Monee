"""Lectura de Gmail. Solo pide permiso de lectura y solo descarga correos de los bancos."""

import base64
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials

PERMISOS = ["https://www.googleapis.com/auth/gmail.readonly"]
_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
_ESPERA = 30  # segundos por petición


class Gmail:
    def __init__(self, sesion) -> None:
        self._sesion = sesion

    @classmethod
    def desde_token(cls, ruta: str | Path) -> "Gmail":
        credenciales = Credentials.from_authorized_user_file(str(ruta), PERMISOS)
        return cls(AuthorizedSession(credenciales))

    def buscar(self, remitentes: tuple[str, ...], desde: datetime) -> Iterator[str]:
        """Devuelve los ids de los correos de esos remitentes, del más nuevo al más antiguo."""
        # Gmail interpreta las fechas en la zona horaria del Pacífico; los segundos evitan eso.
        consulta = f"from:({' OR '.join(remitentes)}) after:{int(desde.timestamp())}"
        parametros = {"q": consulta, "maxResults": 100}
        while True:
            pagina = self._pedir(_URL, parametros)
            yield from (mensaje["id"] for mensaje in pagina.get("messages", []))
            if not pagina.get("nextPageToken"):
                return
            parametros["pageToken"] = pagina["nextPageToken"]

    def original(self, id_correo: str) -> bytes:
        crudo = self._pedir(f"{_URL}/{id_correo}", {"format": "raw"})["raw"]
        return base64.urlsafe_b64decode(crudo + "=" * (-len(crudo) % 4))

    def _pedir(self, url: str, parametros: dict) -> dict:
        respuesta = self._sesion.get(url, params=parametros, timeout=_ESPERA)
        respuesta.raise_for_status()
        return respuesta.json()
