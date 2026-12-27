# Cómo contribuir

## Ramas

`main` siempre funciona. Cada cambio va en una rama corta que sale de `main`, con un prefijo:

| Prefijo | Para |
| --- | --- |
| `feat/` | Algo nuevo, como `feat/tendencias` |
| `fix/` | Corregir un error |
| `refactor/` | Ordenar código sin cambiar lo que hace |
| `docs/` | Solo documentación |

La rama se borra al fusionar su pull request. Para limpiar las que ya no existen en GitHub:
`git fetch --prune`.

## Commits y pull requests

- Un pull request resuelve una sola cosa y se entiende por su título.
- El mensaje del commit dice qué hace el cambio: "Agrega el presupuesto mensual".
- Antes de subirlo, ejecuta lo mismo que GitHub:

```powershell
cd backend
ruff check .
pytest
cd ../frontend
npm test
npm run build
```

## Datos personales

El repositorio es público. No subas correos, nombres, números de tarjeta u operación, montos
reales ni credenciales, tampoco en las pruebas o capturas: inventa los datos.
