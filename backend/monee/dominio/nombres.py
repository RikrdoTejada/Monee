"""Limpieza de los nombres de comercios y personas que escriben los bancos."""

import re
import unicodedata

from .nombres_de_pila import NOMBRES_DE_PILA, PALABRAS_DE_NEGOCIO

# "MP*", "WL *" y similares identifican a la pasarela de pago, no al comercio.
_PREFIJO = re.compile(r"^(?:PLIN\s*-|[A-Z0-9]{2,4}\s*\*)\s*")
_LARGO_RECORTADO = 22  # desde aquí la última palabra puede estar incompleta
_SOCIEDAD = re.compile(r" (?:S ?A ?C?|S ?R ?L|E ?I ?R ?L)$")


def palabras(nombre: str) -> str:
    """Mayúsculas, sin tildes ni signos y con un solo espacio entre palabras."""
    sin_tildes = unicodedata.normalize("NFKD", nombre.upper())
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(re.findall(r"[A-Z0-9]+", sin_tildes))


def sin_prefijo(nombre: str) -> str:
    return palabras(_PREFIJO.sub("", nombre.upper()))


def clave(nombre: str) -> str:
    """Identifica a un comercio aunque cada banco lo escriba distinto."""
    limpio = sin_prefijo(nombre)
    return _SOCIEDAD.sub("", limpio) or limpio


def es_persona(nombre: str) -> bool:
    """Incluye los cobros con tarjeta a nombre de alguien: "EJEMPLO PRUEBA ANA MAR"."""
    return _marcado_como_persona(nombre) or _parece_persona(nombre)


def _marcado_como_persona(nombre: str) -> bool:
    """Yape oculta parte del nombre de las personas ("Ana Per*") y BCP antepone "PLIN-"."""
    return nombre.endswith("*") or nombre.upper().startswith("PLIN")


def _parece_persona(nombre: str) -> bool:
    """Apellidos y luego nombres, o al revés. El banco corta los nombres largos."""
    partes = palabras(nombre).split()
    if not 2 <= len(partes) <= 6 or not all(p.isalpha() for p in partes):
        return False
    if PALABRAS_DE_NEGOCIO.intersection(partes) or _SOCIEDAD.search(" ".join(partes)):
        return False
    if NOMBRES_DE_PILA.intersection((partes[0], *partes[2:])):
        return True
    recortado = partes[-1] if len(nombre) >= _LARGO_RECORTADO and len(partes[-1]) >= 4 else None
    return recortado is not None and any(n.startswith(recortado) for n in NOMBRES_DE_PILA)


def es_titular(nombre: str, titular: str) -> bool:
    """Compara un nombre, quizá recortado, con el nombre completo del dueño de la cuenta."""
    # Exige la marca: por un parecido no se debe descartar un gasto.
    if not _marcado_como_persona(nombre):
        return False
    partes, completo = sin_prefijo(nombre).split(), palabras(titular).split()
    if len(partes) < 2 or not completo or partes[0] != completo[0]:
        return False
    # Las demás palabras deben aparecer en orden; solo la última puede estar recortada.
    resto = iter(completo[1:])
    return all(
        any(p == c or (i == len(partes) - 2 and c.startswith(p)) for c in resto)
        for i, p in enumerate(partes[1:])
    )
