"""Los archivos de la app compilada."""

from fastapi.staticfiles import StaticFiles


class ArchivosApp(StaticFiles):
    """Hace que el teléfono pida la versión nueva después de actualizar el servidor."""

    async def get_response(self, path, scope):
        respuesta = await super().get_response(path, scope)
        # Vite cambia el nombre de cada archivo de assets/ cuando cambia su contenido.
        fijo = path.startswith("assets/") and respuesta.status_code == 200
        respuesta.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if fijo else "no-cache"
        )
        return respuesta
