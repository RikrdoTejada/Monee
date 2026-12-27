"""Fragmentos de SQL que comparten varias consultas. `m` es siempre un movimiento."""

# Un feriado largo no pasa de unos días. Con un cambio más antiguo es mejor no convertir.
DIAS_SIN_CAMBIO = 10

# El último cambio publicado hasta el día del movimiento, para que un domingo use el del viernes.
CAMBIO_DEL_DIA = f"""
    SELECT millonesimas FROM cambios
    WHERE dia BETWEEN date(substr(m.fecha, 1, 10), '-{DIAS_SIN_CAMBIO} days')
                  AND substr(m.fecha, 1, 10)
    ORDER BY dia DESC LIMIT 1
"""

# Monto en soles de un movimiento `m`. Es NULL si aún no hay tipo de cambio.
CENTIMOS_PEN = f"""
    CASE m.moneda
        WHEN 'PEN' THEN m.centimos
        WHEN 'USD' THEN (m.centimos * ({CAMBIO_DEL_DIA}) + 500000) / 1000000
    END
"""

PRIMER_DIA = "primer_dia"

# Un reporte de Yape puede traer meses anteriores a los que se quieren llevar. Se guardan, por si
# la fecha cambia, pero no se muestran. Lo escrito a mano siempre se ve.
EN_PERIODO = f"""
    (m.fuente = 'manual' OR m.fecha >= COALESCE(
        (SELECT valor FROM ajustes WHERE nombre = '{PRIMER_DIA}'), ''))
"""
