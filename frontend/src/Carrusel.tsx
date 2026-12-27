import { Children, type ReactNode, useState } from "react";

/** Láminas que se pasan deslizando. Los puntos indican cuál está a la vista. */
export function Carrusel({ nombre, children }: { nombre: string; children: ReactNode }) {
  const [actual, setActual] = useState(0);
  const cantidad = Children.count(children);
  return (
    <>
      <div
        className="carrusel" role="group" aria-label={`${nombre}, desliza para ver más`} tabIndex={0}
        onScroll={({ currentTarget: c }) => {
          const recorrido = c.scrollWidth - c.clientWidth;
          if (recorrido > 0) setActual(Math.round((c.scrollLeft / recorrido) * (cantidad - 1)));
        }}
      >
        {children}
      </div>
      <div className="puntos" aria-hidden="true">
        {Array.from({ length: cantidad }, (_, i) => (
          <span key={i} className={i === actual ? "actual" : undefined} />
        ))}
      </div>
    </>
  );
}
