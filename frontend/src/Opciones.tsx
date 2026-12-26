interface Props<T> {
  nombre: string;
  opciones: [valor: T, texto: string][];
  elegida: T | null;
  alElegir: (valor: T) => void;
}

/** Botones de los que se elige uno. */
export function Opciones<T extends string | number>({ nombre, opciones, elegida, alElegir }: Props<T>) {
  return (
    <div className="opciones" role="group" aria-label={nombre}>
      {opciones.map(([valor, texto]) => (
        <button
          key={valor}
          type="button"
          className="opcion"
          aria-pressed={valor === elegida}
          onClick={() => alElegir(valor)}
        >
          {texto}
        </button>
      ))}
    </div>
  );
}
