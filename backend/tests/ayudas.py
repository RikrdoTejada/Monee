"""Movimientos de prueba, sin pasar por un correo."""

from datetime import datetime, timedelta
from decimal import Decimal

from monee.dominio.modelos import Movimiento, Tipo
from monee.dominio.tiempo import LIMA


def agregar(almacen, nombre, monto="10.00", tipo=Tipo.GASTO, moneda="PEN", dudoso_de=None):
    n = almacen.conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]
    fecha = datetime(2026, 12, 1, 8, tzinfo=LIMA) + timedelta(hours=n)
    with almacen.conexion:
        return almacen._insertar(
            Movimiento(tipo, Decimal(monto), moneda, fecha, nombre, "bcp", str(n)), dudoso_de
        )
