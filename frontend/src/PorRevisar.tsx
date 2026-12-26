import { type ReactNode, useEffect, useRef, useState } from "react";
import { api, type Categoria, type Pendiente } from "./api";
import { LARGO_DESCRIPCION } from "./Descripcion";
import { cuando, hoyEnLima, medio, monto, original, tono } from "./formato";
import { Icono } from "./Icono";
import { Opciones } from "./Opciones";

interface Props {
  categorias: Categoria[];
  pendientes: Pendiente[];
  abierto: number | null;
  alCambiar: () => Promise<void>;
  navegacion: ReactNode;
}

export function PorRevisar({ categorias, pendientes, abierto, alCambiar, navegacion }: Props) {
  const hoy = hoyEnLima();
  const actual = pendientes.find((p) => p.movimiento.id === abierto);
  const total = pendientes.reduce((suma, p) => suma + (p.motivo === "duplicado" ? 0 : conSigno(p)), 0);

  // El panel tapa parte de la lista: se desplaza para que el gasto elegido quede a la vista.
  const fila = useRef<HTMLAnchorElement>(null);
  useEffect(() => {
    fila.current?.scrollIntoView({ block: "nearest" });
  }, [abierto]);

  async function responder(categoria: number | null, descripcion: string) {
    const i = pendientes.indexOf(actual!);
    const siguiente = pendientes[i + 1] ?? pendientes[i - 1];
    // Va primero: al clasificarlo, el gasto sale de esta lista.
    if (descripcion !== (actual!.movimiento.descripcion ?? "")) {
      await api.describir(actual!.movimiento.id, descripcion);
    }
    await api.clasificar(actual!.movimiento.id, categoria);
    // La respuesta puede resolver otros gastos del mismo comercio: se vuelve a pedir la lista.
    await alCambiar();
    location.replace(siguiente ? `#revisar/${siguiente.movimiento.id}` : "#revisar");
  }

  return (
    <div className="pantalla">
      <header className="cabecera">
        <h1>Por revisar</h1>
        {pendientes.length > 0 && (
          <span className="resumen">{pendientes.length} · {monto(total)}</span>
        )}
      </header>
      <main className="contenido">
        {pendientes.length === 0 && <p className="aviso">Todo está clasificado.</p>}
        <ul>
          {pendientes.map((p) => (
            <li key={p.movimiento.id}>
              <a
                ref={p === actual ? fila : undefined}
                className="fila con-icono"
                href={`#revisar/${p.movimiento.id}`}
                aria-current={p === actual ? "true" : undefined}
              >
                <Icono nombre={p.motivo} />
                <span className="datos">
                  <span className="nombre">{p.movimiento.contraparte}</span>
                  <span className="nota">
                    {medio(p.movimiento)} · {cuando(p.movimiento.fecha, hoy)}
                  </span>
                  {p.movimiento.descripcion && (
                    <span className="nota descripcion">{p.movimiento.descripcion}</span>
                  )}
                </span>
                <span className={`monto ${tono(p.movimiento)}`}>{montoDe(p)}</span>
              </a>
            </li>
          ))}
        </ul>
      </main>
      {actual ? (
        <Panel
          key={actual.movimiento.id}
          pendiente={actual}
          categorias={categorias}
          alResponder={responder}
        />
      ) : (
        navegacion
      )}
    </div>
  );
}

const EXPLICACION = {
  comercio: "Comercio nuevo. Se usará la misma categoría la próxima vez.",
  persona: "Pago a una persona. Se preguntará cada vez, con tu última respuesta como sugerencia.",
  duplicado: "Puede ser un gasto que ya está en la lista. Si es el mismo, elige No cuenta.",
};

interface PropsPanel {
  pendiente: Pendiente;
  categorias: Categoria[];
  alResponder: (categoria: number | null, descripcion: string) => Promise<void>;
}

function Panel({ pendiente, categorias, alResponder }: PropsPanel) {
  const { movimiento, motivo, sugerencia_id } = pendiente;
  const [elegida, setElegida] = useState(sugerencia_id);
  const [descripcion, setDescripcion] = useState(movimiento.descripcion ?? "");
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(false);

  async function guardar(categoria: number | null) {
    setGuardando(true);
    setError(false);
    try {
      await alResponder(categoria, descripcion.trim());
    } catch {
      setError(true);
    }
    setGuardando(false);
  }

  return (
    <section className="panel" aria-labelledby="titulo-panel">
      <div className="titulo-panel">
        <h2 id="titulo-panel">{movimiento.contraparte}</h2>
        <span className={`monto ${tono(movimiento)}`}>{montoDe(pendiente)}</span>
        <a href="#revisar" aria-label="Cerrar"><Icono nombre="cerrar" /></a>
      </div>
      <p className="nota">
        {movimiento.tipo === "devolucion" && "Es una devolución: restará de la categoría. "}
        {EXPLICACION[motivo]}
      </p>
      <Opciones
        nombre="Categoría"
        opciones={categorias.map((c) => [c.id, c.nombre])}
        elegida={elegida}
        alElegir={setElegida}
      />
      <input
        className="descripcion-nueva" aria-label="Descripción" placeholder="Descripción (opcional)"
        maxLength={LARGO_DESCRIPCION} autoComplete="off"
        value={descripcion} onChange={(e) => setDescripcion(e.target.value)}
      />
      {error && <p role="alert" className="error">No se pudo guardar. Inténtalo otra vez.</p>}
      <div className="acciones">
        <button className="secundario" disabled={guardando} onClick={() => void guardar(null)}>
          No cuenta
        </button>
        <button
          className="primario"
          disabled={guardando || elegida === null}
          onClick={() => void guardar(elegida)}
        >
          Guardar y seguir
        </button>
      </div>
    </section>
  );
}

function conSigno({ movimiento: m }: Pendiente): number {
  return (m.centimos_pen ?? 0) * (m.tipo === "devolucion" ? -1 : 1);
}

const montoDe = (p: Pendiente) =>
  p.movimiento.centimos_pen === null
    ? (original(p.movimiento) ?? monto(p.movimiento.centimos))
    : monto(conSigno(p));
