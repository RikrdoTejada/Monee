# Monee

Registro automático de gastos personales a partir de los correos de BCP, iO y Yape.

## Estado

Fase 2: lee Gmail, une duplicados, convierte dólares y guarda los gastos en SQLite. La app
ya muestra el mes y permite clasificar y agregar gastos.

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

## Abrir la app en tu PC

Necesitas [Node.js](https://nodejs.org) 22.22 o posterior. En una terminal, la API:

```powershell
cd backend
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

`npm test` ejecuta sus pruebas.

## Conectar Gmail

Se hace una vez, en tu PC y con la misma cuenta que recibe los avisos.

1. Crea un proyecto en [Google Cloud](https://console.cloud.google.com/projectcreate).
2. Activa la [API de Gmail](https://console.cloud.google.com/apis/library/gmail.googleapis.com).
3. Abre la [configuración en modo Personal](https://console.cloud.google.com/auth/overview/personal)
   y crea un cliente de tipo "Desktop app". Este modo solo autoriza a tu cuenta y evita que el
   permiso caduque a los 7 días. Se elige al configurar la app y no se puede cambiar después.
4. Descarga el JSON del cliente como `backend/credentials.json`.
5. Autoriza y haz una primera lectura:

```powershell
cd backend
pip install -e ".[dev]"
python -m monee.autorizar credentials.json datos/token.json
$env:MONEE_DESDE = "2026-12-01"
python -m monee.worker --una-vez
```

Monee pide permiso de solo lectura y busca únicamente correos de BCP, iO y Yape. Sin
`--una-vez`, el worker revisa cada 5 minutos. Los movimientos anteriores a `MONEE_DESDE` no se
muestran, aunque vengan en un reporte de Yape. `credentials.json` y `datos/` no se suben al
repositorio.

## Instalar en el servidor

Necesitas Docker con Compose. En el servidor:

```bash
git clone https://github.com/RikrdoTejada/Monee.git monee && cd monee
cp .env.example .env    # ajusta MONEE_DESDE, MONEE_TITULAR y MONEE_CLAVE_IO
chmod 600 .env
mkdir -p datos copias
```

Copia desde tu PC el contenido de `backend/datos/` a `datos/`, con el worker de la PC detenido.
Como mínimo hace falta `token.json`; con `monee.db` conservas lo ya leído. Luego:

```bash
sudo chown -R 1000:1000 datos copias
sudo chmod 700 datos copias
docker compose up -d --build
docker compose logs -f
```

Para actualizar: `git pull && docker compose up -d --build`.

El worker lee los correos y `api` sirve la app en el puerto 8000, solo dentro del servidor.

### Abrir Monee en el iPhone

[Tailscale](https://tailscale.com) crea una red privada entre el servidor y el teléfono. Monee no
pide contraseña: puede entrar cualquier equipo que tenga acceso a este servidor en tu red de
Tailscale. No uses `tailscale funnel`, que lo publicaría en internet.

1. Si el servidor es un contenedor LXC de Proxmox, dale acceso a `/dev/net/tun`: en Proxmox 8 o
   posterior, **Resources > Add > Device Passthrough**, y reinícialo. Una máquina virtual no lo
   necesita. Más detalles en la
   [guía de Tailscale](https://tailscale.com/docs/features/containers/lxc/lxc-unprivileged).
2. [Instala Tailscale](https://tailscale.com/download) en el servidor y en el iPhone, con la misma
   cuenta. En el servidor, ejecuta `sudo tailscale up`.
3. En la [página DNS](https://login.tailscale.com/admin/dns) de Tailscale, activa MagicDNS y HTTPS.
   El nombre del servidor quedará en un registro público de certificados, así que usa uno que no
   diga nada de ti. Eso no da acceso a Monee.
4. En el servidor:

```bash
sudo tailscale serve --bg 8000
tailscale serve status    # muestra la dirección https://….ts.net
```

5. Con Tailscale activo en el iPhone, abre esa dirección en Safari y elige
   **Compartir > Agregar a pantalla de inicio**.

La dirección sigue activa después de reiniciar el servidor. Para quitarla:
`sudo tailscale serve reset`.

### Copias de seguridad

Cada día se guarda una copia de la base y se conservan las 14 últimas. Contienen tus correos,
así que cuida esa carpeta. Define `MONEE_CARPETA_COPIAS` en otro disco: si están en el mismo, no
te protegen si ese disco falla. `token.json` no se copia; si se pierde, autoriza de nuevo.

Para restaurar una copia:

```bash
docker compose down
sudo rm -f datos/monee.db-wal datos/monee.db-shm
sudo install -o 1000 -g 1000 copias/monee-AAAA-MM-DD.db datos/monee.db
docker compose up -d
```

## Clasificar gastos

Los comercios conocidos reciben su categoría solos. El resto queda por revisar, igual que los
pagos a personas. Se clasifican en la app o desde la terminal:

```powershell
$env:MONEE_TITULAR = "Tu Nombre Completo"
python -m monee.revisar
```

En el servidor: `docker compose exec worker python -m monee.revisar`. Monee recuerda cada
respuesta: en un comercio la aplica la próxima vez y en una persona la usa como sugerencia.

## API

La app usa esta API. Para probarla en tu PC:

```powershell
cd backend
pip install -e ".[dev]"
python -m monee.api
```

Abre <http://127.0.0.1:8000/docs> para ver y ejecutar cada operación. No pide contraseña, así que
solo escucha en el propio equipo. No abras el puerto 8000 a internet.

## Tarjetas de crédito

Para cada tarjeta indicas la línea, los días de cierre y pago, y la deuda que muestra hoy el
banco. Desde ahí Monee suma las compras y resta los pagos. Si se desvía, vuelve a guardar la
tarjeta con la deuda correcta.

- **iO:** los pagos y el estado de cuenta se leen del correo. Para leer también las compras del
  PDF, define `MONEE_CLAVE_IO` con tu DNI antes de iniciar el worker. Las que ya llegaron por
  correo no se repiten. El PDF solo da el día, así que esas compras no muestran la hora.
- **BCP:** lo que toca pagar es un estimado y el pago se registra a mano, hasta tener ejemplos
  de esos correos.
- Una compra en cuotas ocupa la línea completa y se cobra por partes desde el primer cierre.
  En el presupuesto, cada cuota cuenta en su mes, empezando por el de la compra.

## Presupuesto

Puedes poner un límite para todo el mes y otro por categoría. Se repiten cada mes; si los cambias,
rigen desde el mes en curso y los anteriores conservan los suyos. Lo que falta revisar ya cuenta en
el total, pero no en una categoría.

## Dólares

El monto original se conserva y el monto en soles se calcula con el tipo de cambio de venta
de la SBS que publica el [BCRP](https://estadisticas.bcrp.gob.pe/estadisticas/series/ayuda/api).
Los fines de semana y feriados se usa el último publicado. Tu banco aplica su propio tipo de
cambio, así que puede haber una pequeña diferencia con tu estado de cuenta.

## Estructura

| Archivo | Qué hace |
| --- | --- |
| `monee/correo.py` | Convierte el correo original en líneas de texto y adjuntos |
| `monee/modelos.py` | Define `Movimiento` y `Lectura` |
| `monee/lectores/` | Un lector por fuente: `bcp`, `tarjeta_io` y `yape` |
| `monee/duplicados.py` | Decide si dos avisos son el mismo movimiento |
| `monee/nombres.py` | Limpia nombres y distingue comercios de personas |
| `monee/clasificacion.py` | Asigna categorías y aprende de tus respuestas |
| `monee/revisar.py` | Clasifica desde la terminal lo que está por revisar |
| `monee/almacen.py` | Guarda correos y movimientos en SQLite |
| `monee/gmail.py` | Busca y descarga correos con permiso de solo lectura |
| `monee/sincronizar.py` | Procesa los correos nuevos desde la última revisión |
| `monee/cambio.py` | Consigue el tipo de cambio del dólar |
| `monee/copias.py` | Guarda la copia diaria de la base |
| `monee/tarjetas.py` | Calcula línea disponible, cierres y pagos |
| `monee/presupuesto.py` | Guarda los límites y suma el gasto por categoría |
| `monee/consultas.py` | Lista los movimientos de un mes y suma el total |
| `monee/api.py` | API para la app; en el servidor también entrega la app |
| `monee/worker.py` | Repite la revisión cada cierto tiempo |
| `monee/autorizar.py` | Obtiene el permiso de Gmail |
| `monee/probar.py` | Muestra el resultado de leer un `.eml` |

Un correo termina en uno de tres resultados: movimientos, ignorado o error. Los
errores irán a "Por revisar"; nunca se descartan en silencio y se vuelven a leer cada vez que
arranca el worker, por si una versión nueva ya los entiende.

Los correos, los Excel y las credenciales están excluidos en `.gitignore`.
