import { useLayoutEffect, useRef, useState } from "react";
import type { Categoria } from "@/api";

const FILAS = 3;

interface Props {
  categorias: Categoria[];
  elegida: number | null;
  alElegir: (id: number) => void;
}

/** Las categorías que caben en tres filas como botones; las demás, en un menú. */
export function Categorias({ categorias, elegida, alElegir }: Props) {
  const grupo = useRef<HTMLDivElement>(null);
  const [caben, setCaben] = useState(categorias.length);

  useLayoutEffect(() => {
    const botones = Array.from(grupo.current!.children as HTMLCollectionOf<HTMLElement>);
    function medir() {
      const filas = [...new Set(botones.map((b) => b.offsetTop))];
      const siguiente = filas[FILAS];
      setCaben(
        siguiente === undefined
          ? botones.length
          : botones.findIndex((b) => b.offsetTop === siguiente),
      );
    }
    medir();
    // El ancho de los botones cambia al cargar la fuente; el del grupo, al girar el teléfono.
    const observador = new ResizeObserver(medir);
    for (const elemento of [grupo.current!, ...botones]) observador.observe(elemento);
    return () => observador.disconnect();
  }, [categorias]);

  const otras = categorias.slice(caben);
  const enMenu = otras.some((c) => c.id === elegida);
  return (
    <>
      <div ref={grupo} className="opciones tres-filas" role="group" aria-label="Categoría">
        {categorias.map((c, i) => (
          // Las que no caben siguen ocupando su lugar para poder medirlas.
          <button
            key={c.id} type="button" className={i < caben ? "opcion" : "opcion oculta"}
            aria-pressed={c.id === elegida} onClick={() => alElegir(c.id)}
          >
            {c.nombre}
          </button>
        ))}
      </div>
      {otras.length > 0 && (
        <select
          className={enMenu ? "otras elegida" : "otras"} aria-label="Otras categorías"
          value={enMenu ? elegida! : ""} onChange={(e) => alElegir(Number(e.target.value))}
        >
          <option value="" disabled>Otras categorías</option>
          {otras.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
        </select>
      )}
    </>
  );
}
