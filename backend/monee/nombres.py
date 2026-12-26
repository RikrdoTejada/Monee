"""Limpieza de los nombres de comercios y personas que escriben los bancos."""

import re
import unicodedata

# "MP*", "WL *" y similares identifican a la pasarela de pago, no al comercio.
_PREFIJO = re.compile(r"^(?:PLIN\s*-|[A-Z0-9]{2,4}\s*\*)\s*")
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
    """Yape oculta parte del nombre de las personas ("Ana Per*") y BCP antepone "PLIN-"."""
    return nombre.endswith("*") or nombre.upper().startswith("PLIN")


def es_titular(nombre: str, titular: str) -> bool:
    """Compara un nombre, quizá recortado, con el nombre completo del dueño de la cuenta."""
    if not es_persona(nombre):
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
