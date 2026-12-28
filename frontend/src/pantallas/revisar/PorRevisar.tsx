import { type ReactNode, useLayoutEffect, useRef, useState } from "react";
import { api, type Categoria, type Pendiente } from "@/api";
import { masCentrada } from "@/componentes/Carrusel";
import { admiteCuotas, Cuotas } from "@/componentes/Cuotas";
import { LARGO_DESCRIPCION } from "@/componentes/Descripcion";
import { Icono } from "@/componentes/Icono";
import { cuando, hoyEnLima, medio, monto, original } from "@/utiles/formato";
import { Categorias } from "./Categorias";

interface Props {
  categorias: Categoria[];
  pendientes: Pendiente[];
  abierto: number | null;
  alCambiar: () => Promise<void>;
  navegacion: ReactNode;
}

interface Respuesta {
  categoria: number | null;
  descripcion: string;
  cuotas: number;
}

const COLORES = ["amarilla", "azul", "coral", "verde"];

/** Un gasto a la vez. Los botones de abajo responden por la tarjeta que está al centro. */
export function PorRevisar({ categorias, pendientes, abierto, alCambiar, navegacion }: Props) {
  // Lo elegido se conserva al pasar a otra tarjeta sin guardar.
  const [respuestas, setRespuestas] = useState<Record<number, Respuesta>>({});
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(false);
  const [vista, setVista] = useState(abierto);
  // A qué gasto ir, por orden de preferencia: al guardar uno se pueden resolver otros.
  const [destino, setDestino] = useState<number[]>(abierto === null ? [] : [abierto]);
  // Cada gasto conserva su color aunque cambie de posición.
  const [colores] = useState(() => new Map<number, string>());
  const contenedor = useRef<HTMLUListElement>(null);

  const ids = pendientes.map((p) => p.movimiento.id);
  const posicion = Math.max(0, ids.indexOf(vista ?? -1));
  const actual = pendientes[posicion];

  useLayoutEffect(() => {
    const id = destino.find((d) => ids.includes(d));
    if (id === undefined) return;
    setVista(id);
    contenedor.current!.children[ids.indexOf(id)]!.scrollIntoView({
      block: "nearest", inline: "center", behavior: "instant",
    });
    // Solo al pedir un destino: una recarga de la lista no debe mover la tarjeta.
  }, [destino]);

  if (!actual) {
    return (
      <div className="pantalla">
        <header className="cabecera"><h1>Por revisar</h1></header>
        <main className="contenido"><p className="aviso">Todo está clasificado.</p></main>
        {navegacion}
      </div>
    );
  }

  const respuestaA = (p: Pendiente): Respuesta =>
    respuestas[p.movimiento.id] ??
    {
      categoria: p.sugerencia_id,
      descripcion: p.movimiento.descripcion ?? "",
      cuotas: p.movimiento.cuotas,
    };
  const respuesta = respuestaA(actual);

  function pasarA(i: number) {
    contenedor.current!.children[i]!.scrollIntoView({ block: "nearest", inline: "center" });
  }

  async function guardar(categoria: number | null) {
    const { id, descripcion: anterior, cuotas } = actual!.movimiento;
    const descripcion = respuesta.descripcion.trim();
    setGuardando(true);
    setError(false);
    try {
      // Van primero: al clasificarlo, el gasto sale de esta lista.
      if (descripcion !== (anterior ?? "")) await api.describir(id, descripcion);
      if (respuesta.cuotas !== cuotas) await api.fijarCuotas(id, respuesta.cuotas);
      await api.clasificar(id, categoria);
      // La respuesta puede resolver otros gastos del mismo comercio: se vuelve a pedir la lista.
      await alCambiar();
      setDestino([...ids.slice(posicion + 1), ...ids.slice(0, posicion).reverse()]);
    } catch {
      setError(true);
    }
    setGuardando(false);
  }

  return (
    <div className="pantalla">
      <header className="cabecera">
        <h1>Por revisar</h1>
        <div className="meses">
          <button
            aria-label="Gasto anterior" disabled={posicion === 0 || guardando}
            onClick={() => pasarA(posicion - 1)}
          >
            <Icono nombre="anterior" />
          </button>
          <span className="resumen">{posicion + 1} de {pendientes.length}</span>
          <button
            aria-label="Gasto siguiente" disabled={posicion === ids.length - 1 || guardando}
            onClick={() => pasarA(posicion + 1)}
          >
            <Icono nombre="siguiente" />
          </button>
        </div>
      </header>
      <ul
        ref={contenedor} className={guardando ? "carrusel mazo quieto" : "carrusel mazo"}
        onScroll={(e) => {
          if (!guardando) setVista(ids[masCentrada(e.currentTarget)]!);
        }}
      >
        {pendientes.map((p) => {
          const { id } = p.movimiento;
          if (!colores.has(id)) colores.set(id, COLORES[colores.size % COLORES.length]!);
          return (
            <li key={id} className={`ficha ${colores.get(id)}`} inert={p !== actual || guardando}>
              <Ficha
                pendiente={p}
                categorias={categorias}
                respuesta={respuestaA(p)}
                alResponder={(nueva) => setRespuestas((antes) => ({ ...antes, [id]: nueva }))}
              />
            </li>
          );
        })}
      </ul>
      {error && <p role="alert" className="error">No se pudo guardar. Inténtalo otra vez.</p>}
      <div className="acciones responder">
        <button className="secundario" disabled={guardando} onClick={() => void guardar(null)}>
          No cuenta
        </button>
        <button
          className="primario"
          disabled={guardando || respuesta.categoria === null}
          onClick={() => void guardar(respuesta.categoria)}
        >
          Guardar y seguir
        </button>
      </div>
      {navegacion}
    </div>
  );
}

interface PropsFicha {
  pendiente: Pendiente;
  categorias: Categoria[];
  respuesta: Respuesta;
  alResponder: (respuesta: Respuesta) => void;
}

function Ficha({ pendiente, categorias, respuesta, alResponder }: PropsFicha) {
  const m = pendiente.movimiento;
  const sugerida = categorias.find((c) => c.id === pendiente.sugerencia_id)?.nombre;
  return (
    <article aria-label={m.contraparte}>
      <h2>{m.contraparte}</h2>
      <div className="cifra">{montoDe(pendiente)}</div>
      <p>
        {m.tipo === "devolucion" && "Es una devolución: restará de la categoría. "}
        {explicacion(pendiente, sugerida)}
      </p>
      <dl className="detalle">
        <div><dt>Fecha</dt><dd>{cuando(m.fecha, hoyEnLima())}</dd></div>
        <div><dt>Medio de pago</dt><dd>{medio(m)}</dd></div>
        {m.moneda !== "PEN" && (
          <div>
            <dt>Monto original</dt>
            <dd>{original(m)}{m.centimos_pen === null && ", sin tipo de cambio"}</dd>
          </div>
        )}
        {m.operacion && <div><dt>Operación</dt><dd>{m.operacion}</dd></div>}
        {admiteCuotas(m) && (
          <div>
            <dt><label htmlFor={`cuotas-${m.id}`}>Cuotas</label></dt>
            <dd>
              <Cuotas
                id={`cuotas-${m.id}`} valor={respuesta.cuotas}
                alCambiar={(cuotas) => alResponder({ ...respuesta, cuotas })}
              />
            </dd>
          </div>
        )}
        <div>
          <dt><label htmlFor={`descripcion-${m.id}`}>Descripción</label></dt>
          <dd>
            <input
              id={`descripcion-${m.id}`} placeholder="Opcional"
              maxLength={LARGO_DESCRIPCION} autoComplete="off" value={respuesta.descripcion}
              onChange={(e) => alResponder({ ...respuesta, descripcion: e.target.value })}
            />
          </dd>
        </div>
      </dl>
      <h3>Categoría</h3>
      <Categorias
        categorias={categorias}
        elegida={respuesta.categoria}
        alElegir={(categoria) => alResponder({ ...respuesta, categoria })}
      />
    </article>
  );
}

function explicacion({ motivo }: Pendiente, sugerida: string | undefined): string {
  if (motivo === "duplicado") return "Puede ser un gasto repetido. Si lo es, elige No cuenta.";
  if (motivo === "comercio") return "Comercio nuevo. La próxima vez se clasificará solo.";
  return sugerida ? `La última vez elegiste ${sugerida}.` : "Los pagos a personas se preguntan siempre.";
}

function montoDe({ movimiento: m }: Pendiente): string {
  if (m.centimos_pen === null) return original(m) ?? monto(m.centimos);
  return monto(m.tipo === "devolucion" ? -m.centimos_pen : m.centimos_pen);
}
