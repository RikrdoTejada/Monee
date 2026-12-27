"""Cambios a las categorías y a las reglas que las asignan. Lo ya clasificado se conserva."""

import sqlite3

from ..almacen import Almacen
from ..dominio.nombres import palabras


class NoExiste(LookupError):
    pass


class Repetido(ValueError):
    pass


class Categorias:
    def __init__(self, almacen: Almacen) -> None:
        self._db = almacen.conexion

    def crear(self, nombre: str) -> int:
        with self._db:
            self._exigir_libre(nombre)
            return self._db.execute(
                "INSERT INTO categorias (nombre) VALUES (?)", (nombre,)
            ).lastrowid

    def renombrar(self, id_categoria: int, nombre: str) -> None:
        with self._db:
            self._exigir_libre(nombre, salvo=id_categoria)
            self._db.execute(
                "UPDATE categorias SET nombre = ? WHERE id = ?", (nombre, id_categoria)
            )

    def borrar(self, id_categoria: int, destino: int) -> None:
        """Pasa sus gastos y reglas a `destino`. Sus límites se pierden."""
        if id_categoria == destino:
            raise ValueError("el destino debe ser otra categoría")
        with self._db:
            for tabla in ("clasificaciones", "reglas"):
                self._db.execute(
                    f"UPDATE {tabla} SET categoria_id = ? WHERE categoria_id = ?",
                    (destino, id_categoria),
                )
            self._db.execute("DELETE FROM limites WHERE categoria_id = ?", (id_categoria,))
            self._db.execute("DELETE FROM categorias WHERE id = ?", (id_categoria,))

    def reglas(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM reglas ORDER BY texto, exacta").fetchall()

    def agregar_regla(self, texto: str, id_categoria: int) -> None:
        """Para los comercios cuyo nombre contenga esas palabras."""
        limpio = palabras(texto)
        if not limpio:
            raise ValueError("el texto necesita letras o números")
        try:
            with self._db:
                self._db.execute("INSERT INTO reglas VALUES (?, 0, ?)", (limpio, id_categoria))
        except sqlite3.IntegrityError as error:
            raise Repetido(limpio) from error

    def mover_regla(self, texto: str, exacta: bool, id_categoria: int) -> None:
        self._en_una_regla(
            "UPDATE reglas SET categoria_id = ? WHERE texto = ? AND exacta = ?",
            (id_categoria, texto, exacta),
        )

    def quitar_regla(self, texto: str, exacta: bool) -> None:
        self._en_una_regla("DELETE FROM reglas WHERE texto = ? AND exacta = ?", (texto, exacta))

    def _en_una_regla(self, sql: str, valores: tuple) -> None:
        with self._db:
            if not self._db.execute(sql, valores).rowcount:
                raise NoExiste("esa regla no existe")

    def _exigir_libre(self, nombre: str, salvo: int | None = None) -> None:
        """"Educacion" y "EDUCACIÓN" son la misma categoría."""
        for c in self._db.execute("SELECT id, nombre FROM categorias"):
            if c["id"] != salvo and _comparable(c["nombre"]) == _comparable(nombre):
                raise Repetido(nombre)


def _comparable(nombre: str) -> str:
    return palabras(nombre) or nombre  # puede ser solo un emoji
