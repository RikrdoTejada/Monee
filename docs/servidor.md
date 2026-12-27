# Instalar en el servidor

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

## Abrir Monee en el iPhone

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

## Copias de seguridad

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
