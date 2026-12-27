import { Children, type ReactNode, useRef, useState } from "react";

/** La posición de la lámina más centrada. */
export function masCentrada(contenedor: HTMLElement): number {
  const centro = contenedor.scrollLeft + contenedor.clientWidth / 2;
  const distancias = Array.from(contenedor.children as HTMLCollectionOf<HTMLElement>, (l) =>
    Math.abs(l.offsetLeft + l.offsetWidth / 2 - centro),
  );
  return distancias.indexOf(Math.min(...distancias));
}

/** Láminas que se pasan deslizando o con los puntos, que indican cuál está a la vista. */
export function Carrusel({ nombre, children }: { nombre: string; children: ReactNode }) {
  const [actual, setActual] = useState(0);
  const contenedor = useRef<HTMLDivElement>(null);
  const cantidad = Children.count(children);
  return (
    <>
      <div
        ref={contenedor} className="carrusel" role="group" aria-label={nombre} tabIndex={0}
        onScroll={(e) => setActual(masCentrada(e.currentTarget))}
      >
        {children}
      </div>
      <div className="puntos">
        {Array.from({ length: cantidad }, (_, i) => (
          <button
            key={i} aria-label={`Lámina ${i + 1} de ${cantidad}`} aria-current={i === actual}
            onClick={() =>
              contenedor.current!.children[i]!.scrollIntoView({ block: "nearest", inline: "center" })
            }
          />
        ))}
      </div>
    </>
  );
}
