import type { Periodo } from "@/api";
import { diaCorto, mesCorto, monto } from "@/utiles/formato";
import type { Vista } from "./comparar";

interface Props {
  periodos: Periodo[];
  elegido: number;
  categoria: number | null;
  vista: Vista;
  alElegir: (desde: string) => void;
}

/** Una barra por periodo, con su monto en soles enteros y, si había, el límite de ese mes. */
export function Barras({ periodos, elegido, categoria, vista, alElegir }: Props) {
  const datos = periodos.map((p) => ({
    desde: p.desde,
    gastado: categoria === null ? p.gasto.total_centimos : (p.gasto.categorias[categoria] ?? 0),
    limite: categoria === null ? p.limite_centimos : (p.limites[categoria] ?? null),
  }));
  const maximo = Math.max(...datos.flatMap((d) => [d.gastado, d.limite ?? 0]), 1);
  const alto = (centimos: number) => `${(Math.max(centimos, 0) / maximo) * 100}%`;
  return (
    <>
      <div className={vista === "semanas" ? "barras semana" : "barras"} role="group" aria-label="Elegir periodo">
        {datos.map(({ desde, gastado, limite }, i) => {
          const nombre = vista === "meses" ? mesCorto(desde.slice(0, 7)) : diaCorto(desde);
          const detalle = limite === null ? "" : `, límite ${monto(limite)}`;
          return (
            <button
              key={desde} type="button" aria-pressed={i === elegido}
              aria-label={`${nombre}: ${monto(gastado)}${detalle}`}
              onClick={() => alElegir(desde)}
            >
              <span className="columna">
                <span className="relleno" style={{ height: alto(gastado) }}>
                  <span>{Math.round(gastado / 100)}</span>
                </span>
                {limite !== null && <span className="tope" style={{ bottom: alto(limite) }} />}
              </span>
              <span className="periodo">{nombre}</span>
            </button>
          );
        })}
      </div>
      {datos.some((d) => d.limite !== null) && <p className="leyenda">- - límite del mes</p>}
    </>
  );
}
