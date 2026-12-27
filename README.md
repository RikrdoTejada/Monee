# Monee

[![Pruebas](https://github.com/RikrdoTejada/Monee/actions/workflows/pruebas.yml/badge.svg)](https://github.com/RikrdoTejada/Monee/actions/workflows/pruebas.yml)

Registro automático de gastos personales a partir de los correos de BCP, iO y Yape: los
clasifica, une los avisos repetidos y los compara con tu presupuesto y tus tarjetas.

- **Backend:** Python, FastAPI y SQLite. Un worker lee Gmail y una API sirve los datos.
- **Frontend:** React y TypeScript, instalable en el iPhone.

## Empezar

Necesitas Python 3.11 o posterior y [Node.js](https://nodejs.org) 22.22 o posterior.

En una terminal, la API:

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
$env:MONEE_TITULAR = "Tu nombre completo"
python -m monee.api
```

En otra, la app, que se abre en http://localhost:5173:

```powershell
cd frontend
npm install
npm run dev
```

Para que haya gastos, primero [conecta Gmail](docs/gmail.md).

## Comandos

Desde `backend/`:

| Comando | Qué hace |
| --- | --- |
| `python -m monee.api` | Sirve la API; sus operaciones están en <http://127.0.0.1:8000/docs> |
| `python -m monee.worker` | Lee los correos nuevos cada 5 minutos; con `--una-vez`, solo una vez |
| `python -m monee.revisar` | Clasifica desde la terminal lo que está por revisar |
| `python -m monee.autorizar` | Obtiene el permiso de Gmail |
| `python -m monee.probar correo.eml` | Muestra qué entiende Monee de un correo |
| `pytest` y `ruff check .` | Pruebas y revisión de estilo |

Desde `frontend/`: `npm run dev`, `npm test` y `npm run build`.

La API no pide contraseña, así que solo escucha en el propio equipo. No abras el puerto 8000 a
internet.

## Carpetas

```text
backend/
  monee/       código, por capas
  tests/       pruebas, con las mismas carpetas
frontend/
  src/         código, por pantallas, con sus pruebas al lado
docs/          guías
.github/       pruebas automáticas y plantilla de pull request
```

## Documentación

- [Arquitectura](docs/arquitectura.md): qué hay en cada carpeta y dónde va el código nuevo
- [Conectar Gmail](docs/gmail.md)
- [Cómo calcula Monee](docs/uso.md): categorías, tarjetas, presupuesto y dólares
- [Instalar en el servidor](docs/servidor.md) y abrir la app en el iPhone
- [Cómo contribuir](CONTRIBUTING.md): ramas, commits y pull requests

Los correos, los Excel, los PDF y las credenciales están excluidos en `.gitignore`.
