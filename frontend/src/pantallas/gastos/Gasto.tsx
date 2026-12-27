import { useState } from "react";
import { api, type Categoria, type Movimiento } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Barra, volver } from "@/componentes/Barra";
import { Descripcion } from "@/componentes/Descripcion";
import { Opciones } from "@/componentes/Opciones";
import { cuando, hoyEnLima, medio, monto, original, tono } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";

interface Props {
  id: number;
  categorias: Categoria[];
  alCambiar: () => Promise<void>;
}

const TITULOS = { gasto: "Gasto", ingreso: "Ingreso", devolucion: "Devolución" };
const CUOTAS = Array.from({ length: 36 }, (_, i) => i + 1);

export function Gasto({ id, categorias, alCambiar }: Props) {
  const { valor: m, error: sinDatos, recargar } = usarDatos(`gasto ${id}`, () => api.movimiento(id));
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(false);
  const [confirmando, setConfirmando] = useState(false);

  async function guardar(cambio: () => Promise<unknown>) {
    setGuardando(true);
    setError(false);
    try {
      await cambio();
      // Una categoría nueva puede resolver otros gastos pendientes del mismo comercio.
      await Promise.all([recargar(), alCambiar()]);
    } catch {
      setError(true);
    }
    setGuardando(false);
  }

  async function borrar() {
    setGuardando(true);
    setError(false);
    try {
      await api.borrar(id);
      await alCambiar();
      volver();
    } catch {
      setError(true);
      setGuardando(false);
    }
  }

  if (!m) {
    return (
      <div className="pantalla">
        <Barra titulo="Gasto" volver="Volver" />
        <Aviso error={sinDatos} alReintentar={() => void recargar()} />
      </div>
    );
  }
  const conTarjeta = m.tipo === "gasto" && (m.fuente === "bcp" || m.fuente === "io");
  return (
    <div className="pantalla">
      <Barra titulo={TITULOS[m.tipo]} volver="Volver" />
      <main className="contenido margen">
        <h2 className="comercio">{m.contraparte}</h2>
        <div className={`total ${tono(m)}`}>
          {m.centimos_pen === null ? original(m) : monto(m.centimos_pen)}
        </div>
        <p className="nota">{equivalencia(m)}</p>
        <dl className="detalle">
          <div><dt>Fecha</dt><dd>{cuando(m.fecha, hoyEnLima())}</dd></div>
          <div><dt>Medio de pago</dt><dd>{medio(m)}</dd></div>
          {m.operacion && <div><dt>Operación</dt><dd>{m.operacion}</dd></div>}
          {conTarjeta && (
            <div>
              <dt><label htmlFor="cuotas">Cuotas</label></dt>
              <dd>
                <select
                  id="cuotas" value={m.cuotas} disabled={guardando}
                  onChange={(e) => {
                    const numero = Number(e.target.value);
                    void guardar(() => api.fijarCuotas(id, numero));
                  }}
                >
                  {CUOTAS.map((n) => <option key={n} value={n}>{n === 1 ? "Sin cuotas" : n}</option>)}
                </select>
              </dd>
            </div>
          )}
        </dl>
        <Descripcion
          texto={m.descripcion ?? ""}
          guardando={guardando}
          alGuardar={(texto) => void guardar(() => api.describir(id, texto))}
        />
        {m.editable && (
          <div className="acciones correcciones">
            <a className="secundario" href={`#editar/${id}`}>Editar datos</a>
            {confirmando ? (
              <button className="secundario peligro" disabled={guardando} onClick={() => void borrar()}>
                Sí, borrar
              </button>
            ) : (
              <button className="secundario" onClick={() => setConfirmando(true)}>Borrar</button>
            )}
          </div>
        )}
        {m.tipo !== "ingreso" && (
          <>
            <h2 className="rotulo">Categoría</h2>
            <Opciones
              nombre="Categoría"
              opciones={categorias.map((c) => [c.id, c.nombre])}
              elegida={m.categoria_id}
              alElegir={(categoria) => {
                if (!guardando) void guardar(() => api.clasificar(id, categoria));
              }}
            />
            <p className="nota ayuda">
              Monee recordará tu elección para {m.contraparte}. Lo ya clasificado no cambia.
            </p>
          </>
        )}
      </main>
      {error && <p role="alert" className="error margen">No se pudo guardar. Inténtalo otra vez.</p>}
      {m.tipo !== "ingreso" && (
        <footer className="pie">
          {m.estado === "no_cuenta" ? (
            <p className="nota">No cuenta como gasto. Elige una categoría para que vuelva a sumar.</p>
          ) : (
            <button
              className="secundario" disabled={guardando}
              onClick={() => void guardar(() => api.clasificar(id, null))}
            >
              No cuenta como gasto
            </button>
          )}
        </footer>
      )}
    </div>
  );
}

function equivalencia(m: Movimiento): string | null {
  if (m.moneda === "PEN") return null;
  return m.centimos_pen === null ? "Aún sin tipo de cambio" : `${original(m)} convertidos a soles`;
}
