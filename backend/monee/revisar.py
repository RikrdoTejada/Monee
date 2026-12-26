"""Clasifica desde la terminal los gastos por revisar, mientras llega la app.

Uso: python -m monee.revisar

Variables de entorno: MONEE_DATOS y MONEE_TITULAR, igual que el worker.
"""

import os
import sys
from pathlib import Path

from .almacen import Almacen
from .clasificacion import Clasificador


def main() -> int:
    ruta = Path(os.environ.get("MONEE_DATOS", "datos")) / "monee.db"
    if not ruta.exists():
        print(f"No existe {ruta}. Ejecuta primero el worker.")
        return 2
    almacen = Almacen(ruta)
    try:
        revisar(Clasificador(almacen, os.environ.get("MONEE_TITULAR", "")))
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        almacen.cerrar()
    return 0


def revisar(clasificador: Clasificador) -> None:
    clasificador.clasificar_pendientes()
    categorias = {c["id"]: c["nombre"] for c in clasificador.categorias()}
    print("  ".join(f"{numero}={nombre}" for numero, nombre in categorias.items()))
    print("Escribe un número, n = no cuenta, s = salir. Enter acepta la sugerencia o salta.\n")

    saltados = set()
    while True:
        # Se consulta de nuevo tras cada respuesta: una puede resolver varios gastos.
        pendientes = [p for p in clasificador.por_revisar() if p[0]["id"] not in saltados]
        if not pendientes:
            print("No queda nada por revisar." if not saltados else f"Saltados: {len(saltados)}")
            return
        m, sugerida = pendientes[0]
        respuesta = input(_pregunta(m, categorias.get(sugerida))).strip().lower()
        if respuesta == "s":
            return
        if respuesta == "n":
            clasificador.no_cuenta(m["id"])
        elif respuesta == "" and sugerida:
            clasificador.clasificar(m["id"], sugerida)
        elif respuesta == "":
            saltados.add(m["id"])
        elif respuesta.isdecimal() and int(respuesta) in categorias:
            clasificador.clasificar(m["id"], int(respuesta))
        else:
            print("No entendí esa respuesta.")
            continue
        clasificador.clasificar_pendientes()


def _pregunta(m, sugerencia: str | None) -> str:
    simbolo = "S/" if m["moneda"] == "PEN" else "US$"
    notas = [
        "devolución" if m["tipo"] == "devolucion" else "",
        "posible duplicado" if m["posible_duplicado_de"] else "",
        f"sugerencia: {sugerencia}" if sugerencia else "",
    ]
    extra = ", ".join(filter(None, notas))
    fecha = m["fecha"][:16].replace("T", " ")
    monto = f"{simbolo} {m['centimos'] / 100:.2f}"
    return f"{fecha}  {monto}  {m['contraparte']}{f' ({extra})' if extra else ''}: "


if __name__ == "__main__":
    sys.exit(main())
