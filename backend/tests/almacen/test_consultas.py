from datetime import date

from ejemplos import YAPE, crudo, reporte
from monee.almacen.consultas import ultimo_reporte_yape

PAGO = ("PAGASTE", "Yo", "Ana Eje*", "5.00", "", "01/12/2026 10:00:00")


def historial(fecha=None, excel=None):
    original = crudo(YAPE, "Historial de Movimientos - 7 últimos días", excel=excel or reporte(PAGO))
    return (f"Date: {fecha}\r\n".encode() if fecha else b"") + original


def test_ultimo_reporte_de_yape(almacen):
    assert ultimo_reporte_yape(almacen.conexion) is None
    almacen.guardar("sin fecha", historial())
    assert ultimo_reporte_yape(almacen.conexion) is None
    # Las 02:00 UTC del 15 son las 21:00 del 14 en Lima.
    almacen.guardar("reciente", historial("Tue, 15 Dec 2026 02:00:00 +0000"))
    almacen.guardar("anterior", historial("Tue, 08 Dec 2026 15:00:00 +0000"))
    almacen.guardar("ilegible", historial("Mon, 21 Dec 2026 15:00:00 +0000", excel=b"no es un Excel"))
    assert ultimo_reporte_yape(almacen.conexion) == date(2026, 12, 14)
