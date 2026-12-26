"""Asigna una categoría a cada gasto, o lo deja en "Por revisar"."""

import sqlite3
from collections import Counter

from .almacen import EN_PERIODO, Almacen
from .nombres import clave, es_persona, es_titular, palabras

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS categorias (
    id     INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE
);
-- exacta = 1: lo que clasificó el usuario; se compara el nombre completo del comercio.
-- exacta = 0: reglas iniciales; basta con que el nombre contenga esas palabras.
CREATE TABLE IF NOT EXISTS reglas (
    texto        TEXT NOT NULL,
    exacta       INTEGER NOT NULL,
    categoria_id INTEGER NOT NULL REFERENCES categorias (id),
    PRIMARY KEY (texto, exacta)
);
-- categoria_id es NULL si el movimiento no cuenta como gasto.
CREATE TABLE IF NOT EXISTS clasificaciones (
    movimiento_id INTEGER PRIMARY KEY REFERENCES movimientos (id),
    categoria_id  INTEGER REFERENCES categorias (id),
    origen        TEXT NOT NULL CHECK (origen IN ('usuario', 'regla'))
);
"""

# Categorías y comercios de partida. Solo se cargan la primera vez.
_INICIALES = {
    "Supermercado y bodega": ("TOTTUS", "PLAZA VEA", "PLAZAVEA", "WONG", "TAMBO", "OXXO"),
    "Restaurantes": (),
    "Transporte": ("UBER", "CABIFY", "INDRIVE", "PRIMAX"),
    "Vivienda y servicios": ("WIN", "CLARO"),
    "Entretenimiento": ("STEAM", "ENEBA", "CRUNCHYROLL", "DEEZER"),
    "Salud": (),
    "Compras": ("MERCADO LIBRE", "MERCADOLIBRE", "AMAZON"),
    "Educación": (),
    "Delivery": ("RAPPI", "PEDIDOSYA", "PEDIDOS YA"),
    "IA": ("CLAUDE", "ANTHROPIC", "GEMINI"),
    "Otros": (),
}

_PENDIENTES = f"""
    SELECT m.* FROM movimientos AS m
    LEFT JOIN clasificaciones AS c ON c.movimiento_id = m.id
    WHERE c.movimiento_id IS NULL AND m.tipo <> 'ingreso' AND {EN_PERIODO}
    ORDER BY m.fecha, m.id
"""


class Clasificador:
    def __init__(self, almacen: Almacen, titular: str = "") -> None:
        """`titular` es tu nombre completo: los pagos a ti mismo no cuentan como gasto."""
        self._db = almacen.conexion
        self._titular = titular
        self._db.executescript(_ESQUEMA)
        with self._db:
            self._cargar_iniciales()

    def categorias(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM categorias ORDER BY id").fetchall()

    def clasificar_pendientes(self) -> Counter:
        """Clasifica solo lo seguro. Las devoluciones siguen las mismas reglas que los gastos."""
        total = Counter()
        with self._db:
            for m in self._db.execute(_PENDIENTES).fetchall():
                nombre = m["contraparte"]
                if es_titular(nombre, self._titular):
                    self._anotar(m["id"], None, "regla")
                    total["no cuenta"] += 1
                elif m["posible_duplicado_de"] or es_persona(nombre):
                    total["por revisar"] += 1
                elif categoria := self._exacta(nombre) or self._inicial(nombre):
                    self._anotar(m["id"], categoria, "regla")
                    total["clasificado"] += 1
                else:
                    total["por revisar"] += 1
        return total

    def por_revisar(self) -> list[tuple[sqlite3.Row, int | None]]:
        """Movimientos sin categoría, cada uno con la categoría sugerida si la hay."""
        return [
            (m, self._exacta(m["contraparte"]))
            for m in self._db.execute(_PENDIENTES).fetchall()
        ]

    def clasificar(self, id_movimiento: int, id_categoria: int) -> None:
        """Guarda la respuesta del usuario y la recuerda para la próxima vez.

        En un comercio se aplicará sola; en una persona solo será la sugerencia.
        """
        fila = self._db.execute(
            "SELECT contraparte FROM movimientos WHERE id = ?", (id_movimiento,)
        ).fetchone()
        if fila is None:
            raise ValueError("ese movimiento no existe")
        with self._db:
            self._anotar(id_movimiento, id_categoria, "usuario")
            self._db.execute(
                "INSERT OR REPLACE INTO reglas VALUES (?, 1, ?)",
                (clave(fila["contraparte"]), id_categoria),
            )

    def no_cuenta(self, id_movimiento: int) -> None:
        """Marca un movimiento que no es un gasto, como un duplicado."""
        with self._db:
            self._anotar(id_movimiento, None, "usuario")

    def _anotar(self, id_movimiento: int, id_categoria: int | None, origen: str) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO clasificaciones VALUES (?, ?, ?)",
            (id_movimiento, id_categoria, origen),
        )

    def _exacta(self, nombre: str) -> int | None:
        fila = self._db.execute(
            "SELECT categoria_id FROM reglas WHERE exacta = 1 AND texto = ?", (clave(nombre),)
        ).fetchone()
        return fila["categoria_id"] if fila else None

    def _inicial(self, nombre: str) -> int | None:
        # Se usa el nombre completo: en "UBER *TRIP", lo que importa está antes del asterisco.
        fila = self._db.execute(
            """SELECT categoria_id FROM reglas
               WHERE exacta = 0 AND instr(?, ' ' || texto || ' ') > 0
               ORDER BY length(texto) DESC LIMIT 1""",
            (f" {palabras(nombre)} ",),
        ).fetchone()
        return fila["categoria_id"] if fila else None

    def _cargar_iniciales(self) -> None:
        if self._db.execute("SELECT 1 FROM categorias").fetchone():
            return
        for nombre, comercios in _INICIALES.items():
            id_categoria = self._db.execute(
                "INSERT INTO categorias (nombre) VALUES (?)", (nombre,)
            ).lastrowid
            self._db.executemany(
                "INSERT INTO reglas VALUES (?, 0, ?)",
                [(comercio, id_categoria) for comercio in comercios],
            )
