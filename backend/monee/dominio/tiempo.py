"""La hora de Lima, en la que se guardan y muestran las fechas, y los meses abreviados."""

from zoneinfo import ZoneInfo

LIMA = ZoneInfo("America/Lima")

# Como los escriben los bancos y el BCRP. Septiembre aparece de las dos formas.
MESES = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7,
    "ago": 8, "set": 9, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}
