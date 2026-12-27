# Arquitectura

Monee es un monolito modular: un solo código de backend con dos procesos, `worker` y `api`, que
comparten una base SQLite.

```text
Gmail -> worker -> SQLite <- api <- app
```

## Backend

Cada capa solo usa las que están debajo de ella.

| Carpeta en `backend/monee/` | Qué contiene |
| --- | --- |
| `worker.py`, `revisar.py`, `autorizar.py`, `probar.py` | Los comandos de terminal |
| `api/` | La API: `rutas/` por recurso, `esquemas.py` y `dependencias.py` |
| `servicios/` | Las reglas: clasificación, presupuesto, tarjetas, resumen, tipo de cambio y sincronización |
| `integraciones/` | Los clientes de Gmail y del BCRP |
| `almacen/` | SQLite: esquema, consultas y copias de seguridad |
| `lectores/` | Un lector por fuente, que convierte un correo en movimientos |
| `dominio/` | Modelos, nombres, duplicados y fechas; no depende de nada más |

Un correo termina en uno de tres resultados: movimientos, ignorado o error. Los errores quedan por
revisar; nunca se descartan en silencio, y se vuelven a leer cada vez que arranca el worker.

El dinero se guarda en céntimos enteros y las fechas se muestran en hora de Lima.

## Frontend

| Carpeta en `frontend/src/` | Qué contiene |
| --- | --- |
| `App.tsx` | Decide qué pantalla mostrar según la dirección |
| `pantallas/` | Una carpeta por sección, con sus componentes y pruebas |
| `componentes/` | Lo que usan varias pantallas |
| `api/` | El cliente de la API y sus tipos |
| `utiles/` | Formato de montos y fechas, y carga de datos |
| `estilos/` | Un archivo por tema, en el orden de `index.css` |
| `pruebas/` | El servidor simulado que comparten las pruebas |

`@/` equivale a `src/`. Se usa entre carpetas; dentro de una misma carpeta se usa `./`.

## Dónde va lo nuevo

- **Otro banco:** un lector en `lectores/`, registrado en `lectores/__init__.py`, con un correo
  inventado en las pruebas.
- **Otra operación de la API:** la regla en `servicios/` y la ruta en `api/rutas/`.
- **Otra tabla:** en `almacen/esquema.py`.
- **Otra pantalla:** una carpeta en `pantallas/` y su dirección en `App.tsx`. Un componente pasa a
  `componentes/` cuando lo usa una segunda pantalla.
