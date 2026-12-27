# Conectar Gmail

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
