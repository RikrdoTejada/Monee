"""Guarda una copia diaria de la base y borra las más antiguas."""

from datetime import date
from pathlib import Path

from .almacen import Almacen

_CONSERVAR = 14


def copiar_si_toca(almacen: Almacen, carpeta: Path, hoy: date) -> Path | None:
    """Devuelve la copia creada, o None si ya existía la de hoy."""
    destino = carpeta / f"monee-{hoy}.db"
    if destino.exists():
        return None

    # Se escribe con otro nombre para que una copia a medias nunca parezca completa.
    parcial = carpeta / "parcial.db"
    parcial.unlink(missing_ok=True)
    almacen.copiar(parcial)
    parcial.replace(destino)

    for antigua in sorted(carpeta.glob("monee-*.db"))[:-_CONSERVAR]:
        antigua.unlink()
    return destino
