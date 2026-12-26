"""Convierte un correo original (.eml o `format=raw` de Gmail) en texto simple."""

import re
from dataclasses import dataclass, field
from email import message_from_bytes, policy
from email.utils import parseaddr
from html.parser import HTMLParser

_BLOQUES = {
    "address", "br", "div", "h1", "h2", "h3", "h4", "h5", "h6",
    "li", "p", "table", "td", "th", "tr",
}
_OCULTOS = {"head", "script", "style", "title"}
_INVISIBLES = re.compile("[\u00ad\u200b-\u200f\u2060\ufeff]")


@dataclass(frozen=True)
class Correo:
    remitente: str
    asunto: str
    lineas: list[str]
    adjuntos: dict[str, bytes] = field(default_factory=dict)

    @classmethod
    def desde_bytes(cls, contenido: bytes) -> "Correo":
        mensaje = message_from_bytes(contenido, policy=policy.default)
        cuerpo = mensaje.get_body(preferencelist=("html", "plain"))
        texto = cuerpo.get_content() if cuerpo else ""
        if cuerpo and cuerpo.get_content_type() == "text/html":
            texto = html_a_texto(texto)
        return cls(
            remitente=parseaddr(str(mensaje["From"] or ""))[1].lower(),
            asunto=limpiar(str(mensaje["Subject"] or "")),
            lineas=a_lineas(texto),
            adjuntos={
                parte.get_filename(): parte.get_payload(decode=True) or b""
                for parte in mensaje.iter_attachments()
                if parte.get_filename()
            },
        )

    def campo(self, *etiquetas: str, lineas: int = 1) -> str | None:
        #Devuelve el valor de una etiqueta, en la misma línea o en la siguiente.
        # `lineas=2` sirve para montos en los que "S/" y la cifra van en celdas distintas.
        return next(iter(self.campos(*etiquetas, lineas=lineas)), None)

    def campos(self, *etiquetas: str, lineas: int = 1) -> list[str]:
        """Como `campo`, pero con todas las veces que aparece la etiqueta."""
        valores = []
        for etiqueta in etiquetas:
            patron = re.compile(rf"{re.escape(etiqueta)}\s*:?(?:\s+(.*))?$", re.IGNORECASE)
            for i, linea in enumerate(self.lineas):
                if coincide := patron.match(linea):
                    valor = [coincide[1]] if coincide[1] else []
                    valor += self.lineas[i + 1 : i + 1 + lineas - len(valor)]
                    if limpio := " ".join(valor).lstrip(": "):
                        valores.append(limpio)
        return valores


def limpiar(texto: str) -> str:
    return re.sub(r"\s+", " ", _INVISIBLES.sub("", texto)).strip()


def a_lineas(texto: str) -> list[str]:
    return [limpia for linea in texto.splitlines() if (limpia := limpiar(linea))]


def html_a_texto(html: str) -> str:
    extractor = _Extractor()
    # Los saltos de línea del código HTML no separan contenido; las etiquetas sí.
    extractor.feed(html.replace("\r", " ").replace("\n", " "))
    extractor.close()
    return "".join(extractor.partes)


class _Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self._ocultos = 0

    def handle_starttag(self, tag, attrs):
        if tag in _OCULTOS:
            self._ocultos += 1
        elif tag in _BLOQUES:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in _OCULTOS:
            self._ocultos = max(0, self._ocultos - 1)
        elif tag in _BLOQUES:
            self.partes.append("\n")

    def handle_data(self, data):
        if not self._ocultos:
            self.partes.append(data)
