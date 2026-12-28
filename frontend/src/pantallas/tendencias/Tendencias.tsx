import { type ReactNode, useState } from "react";
import { api, type Categoria, type Gasto, type Serie, type Tendencias as Datos } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { diaCorto, hoyEnLima, monto, nombreMes } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";
import { Barras } from "./Barras";
import { comparar, type Vista } from "./comparar";

interface Props {
  categorias: Categoria[];
  navegacion: ReactNode;
}

export function Tendencias({ categorias, navegacion }: Props) {
  const { valor, error, recargar } = usarDatos("tendencias", api.tendencias);
  return (
    <div className="pantalla">
      {valor ? (
        <Contenido datos={valor} categorias={categorias} />
      ) : (
        <main className="contenido">
          <Aviso error={error} alReintentar={() => void recargar()} />
        </main>
      )}
      {navegacion}
    </div>
  );
}

function Contenido({ datos, categorias }: { datos: Datos; categorias: Categoria[] }) {
  // Con un solo mes no hay nada que comparar; las semanas ya dicen algo.
  const [vista, setVista] = useState<Vista>(datos.meses.periodos.length > 1 ? "meses" : "semanas");
  const [categoria, setCategoria] = useState<number | null>(null); // null: todo
  const [desde, setDesde] = useState<string | null>(null); // null: el periodo en curso
  const hoy = hoyEnLima();
  const serie = datos[vista];
  const buscado = serie.periodos.findIndex((p) => p.desde === desde);
  const elegido = buscado < 0 ? serie.periodos.length - 1 : buscado;
  const periodo = serie.periodos[elegido]!;
  const nombre = categorias.find((c) => c.id === categoria)?.nombre ?? "Todo";

  const verVista = (nueva: Vista) => {
    setVista(nueva);
    setDesde(null);
  };

  return (
    <>
      <header className="cabecera">
        <h1>Tendencias</h1>
        <div className="selector" role="group" aria-label="Agrupar por">
          {(["semanas", "meses"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={v === vista} onClick={() => verVista(v)}>
              {v === "semanas" ? "Semanas" : "Meses"}
            </button>
          ))}
        </div>
      </header>
      <main className="contenido">
        <section className="evolucion" aria-label={`Evolución: ${nombre}`}>
          <h2>{nombre}</h2>
          <p>{vista === "meses" ? nombreMes(periodo.desde.slice(0, 7), hoy) : semana(periodo.desde, periodo.hasta)}</p>
          <div className="cifra">{monto(de(periodo.gasto, categoria))}</div>
          <p aria-live="polite">{comparar(serie, elegido, vista, (g) => de(g, categoria))}</p>
          <Barras
            periodos={serie.periodos} elegido={elegido} categoria={categoria} vista={vista}
            alElegir={setDesde}
          />
        </section>
        <PorCategoria
          serie={serie} elegido={elegido} categorias={categorias} categoria={categoria}
          alElegir={setCategoria}
        />
      </main>
    </>
  );
}

const de = (gasto: Gasto, categoria: number | null) =>
  categoria === null ? gasto.total_centimos : (gasto.categorias[categoria] ?? 0);

const semana = (desde: string, hasta: string) => `Del ${diaCorto(desde)} al ${diaCorto(hasta)}`;

interface PropsLista {
  serie: Serie;
  elegido: number;
  categorias: Categoria[];
  categoria: number | null;
  alElegir: (categoria: number | null) => void;
}

/** Lo del periodo elegido, de mayor a menor. Al tocar una fila, las barras muestran solo eso. */
function PorCategoria({ serie, elegido, categorias, categoria, alElegir }: PropsLista) {
  const { gasto } = serie.periodos[elegido]!;
  const conGasto = categorias
    .filter((c) => serie.periodos.some((p) => p.gasto.categorias[c.id]))
    .sort((a, b) => de(gasto, b.id) - de(gasto, a.id));
  const porRevisar = conGasto.reduce((resto, c) => resto - de(gasto, c.id), gasto.total_centimos);
  const filas = [{ id: null, nombre: "Todo" }, ...conGasto];
  return (
    <section className="hoja por-categoria">
      <div className="linea">
        <h2>Por categoría</h2>
        <a className="accion" href="#categorias">Editar</a>
      </div>
      <ul>
        {filas.map(({ id, nombre }) => (
          <li key={id ?? "todo"}>
            <button type="button" aria-pressed={id === categoria} onClick={() => alElegir(id)}>
              <span className="nombre">{nombre}</span>
              <span className="monto">{monto(de(gasto, id))}</span>
            </button>
          </li>
        ))}
      </ul>
      {porRevisar > 0 && (
        <p className="nota ayuda">
          En Todo hay {monto(porRevisar)} <a href="#revisar">por revisar</a>, que aún no tienen categoría.
        </p>
      )}
    </section>
  );
}
