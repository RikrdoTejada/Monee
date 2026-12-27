"""Pide permiso de solo lectura a Gmail y guarda el token. Se ejecuta una sola vez, en tu PC.

Uso: python -m monee.autorizar credentials.json datos/token.json
"""

import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

from .integraciones.gmail import PERMISOS


def main(argumentos: list[str]) -> int:
    if len(argumentos) != 2:
        print(__doc__)
        return 2
    credenciales, token = argumentos
    flujo = InstalledAppFlow.from_client_secrets_file(credenciales, PERMISOS)
    # Abre el navegador. `consent` asegura que Google entregue un token renovable.
    autorizado = flujo.run_local_server(port=0, prompt="consent")
    destino = Path(token)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.touch(mode=0o600)
    destino.write_text(autorizado.to_json(), encoding="utf-8")
    print(f"Listo. El token quedó en {destino}. No lo compartas ni lo subas al repositorio.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
