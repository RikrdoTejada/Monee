"""Muestra qué entiende Monee de uno o más correos originales.

Uso: python -m monee.probar correo1.eml correo2.eml

MONEE_CLAVE_IO abre los PDF de los estados de cuenta de iO.
"""

import os
import sys
from pathlib import Path

from .correo import Correo
from .lectores import leer_correo


def main(rutas: list[str]) -> int:
    if not rutas:
        print(__doc__)
        return 2
    fallas = 0
    for ruta in rutas:
        correo = Correo.desde_bytes(Path(ruta).read_bytes())
        lectura = leer_correo(correo, os.environ.get("MONEE_CLAVE_IO", ""))
        print(f"\n{correo.asunto}")
        if lectura.error:
            fallas += 1
            print(f"  POR REVISAR: {lectura.error}")
        elif lectura.ignorado:
            print(f"  Ignorado: {lectura.ignorado}")
        for m in lectura.movimientos:
            print(f"  {m.tipo:<10} {m.moneda} {m.monto:>9}  {m.fecha:%d/%m/%Y %H:%M}  {m.contraparte}")
        for aviso in lectura.tarjeta:
            print(f"  Tarjeta: {aviso}")
        if lectura.nota:
            print(f"  PDF: {lectura.nota}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
