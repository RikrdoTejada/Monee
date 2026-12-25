# Monee

Registro automático de gastos personales a partir de los correos de BCP, iO y Yape.

## Estado

Fase 2: lee correos, une duplicados y guarda en SQLite. Todavía no se conecta a Gmail.

## Probar

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

Para ver qué entiende Monee de un correo real, ábrelo en Gmail, elige
"Descargar mensaje" en el menú de tres puntos y ejecuta:

```powershell
python -m monee.probar "C:\ruta\al\correo.eml"
```

## Estructura

| Archivo | Qué hace |
| --- | --- |
| `monee/correo.py` | Convierte el correo original en líneas de texto y adjuntos |
| `monee/modelos.py` | Define `Movimiento` y `Lectura` |
| `monee/lectores/` | Un lector por fuente: `bcp`, `tarjeta_io` y `yape` |
| `monee/duplicados.py` | Decide si dos avisos son el mismo movimiento |
| `monee/almacen.py` | Guarda correos y movimientos en SQLite |
| `monee/probar.py` | Muestra el resultado de leer un `.eml` |

Un correo termina en uno de tres resultados: movimientos, ignorado o error. Los
errores irán a "Por revisar"; nunca se descartan en silencio.

Los correos, los Excel y las credenciales están excluidos en `.gitignore`.
