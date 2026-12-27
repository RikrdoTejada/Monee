import { type FormEvent, useState } from "react";
import { api, type Categoria, type GastoNuevo, type Movimiento } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Barra, volver } from "@/componentes/Barra";
import { LARGO_DESCRIPCION } from "@/componentes/Descripcion";
import { Opciones } from "@/componentes/Opciones";
import { horaEnLima, hoyEnLima, leerMonto } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";

const MEDIOS = ["BBVA", "Efectivo", "Otro"];

export function Agregar({ categorias }: { categorias: Categoria[] }) {
  return (
    <Formulario
      titulo="Agregar gasto"
      categorias={categorias}
      alGuardar={async (gasto) => {
        await api.agregar(gasto);
        location.replace(`#historial/${gasto.fecha.slice(0, 7)}`);
      }}
    />
  );
}

/** Corrige un gasto escrito a mano. */
export function Editar({ id, categorias }: { id: number; categorias: Categoria[] }) {
  const { valor, error, recargar } = usarDatos(`gasto ${id}`, () => api.movimiento(id));
  if (!valor) return <Aviso error={error} alReintentar={() => void recargar()} />;
  return (
    <Formulario
      titulo="Editar gasto"
      inicial={valor}
      categorias={categorias}
      alGuardar={async (gasto) => {
        await api.corregir(id, gasto);
        volver();
      }}
    />
  );
}

interface Props {
  titulo: string;
  inicial?: Movimiento;
  categorias: Categoria[];
  alGuardar: (gasto: GastoNuevo) => Promise<void>;
}

function Formulario({ titulo, inicial, categorias, alGuardar }: Props) {
  const [monto, setMonto] = useState(inicial ? (inicial.centimos / 100).toFixed(2) : "");
  const [moneda, setMoneda] = useState<"PEN" | "USD">(inicial?.moneda === "USD" ? "USD" : "PEN");
  const [donde, setDonde] = useState(inicial?.contraparte ?? "");
  const [descripcion, setDescripcion] = useState(inicial?.descripcion ?? "");
  const [fecha, setFecha] = useState(() => inicial?.fecha.slice(0, 10) ?? hoyEnLima());
  const [hora, setHora] = useState(() => inicial?.fecha.slice(11, 16) ?? horaEnLima());
  const [medio, setMedio] = useState(inicial?.detalle ?? MEDIOS[0]!);
  const [categoria, setCategoria] = useState(inicial?.categoria_id ?? null);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(false);

  const montoLeido = leerMonto(monto);
  const completo = montoLeido && donde.trim() && fecha && hora && categoria !== null;

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    if (!completo || guardando) return;
    setGuardando(true);
    setError(false);
    try {
      await alGuardar({
        monto: montoLeido, moneda, fecha: `${fecha}T${hora}`, contraparte: donde.trim(), medio,
        categoria_id: categoria, descripcion: descripcion.trim(),
      });
    } catch {
      setError(true);
      setGuardando(false);
    }
  }

  return (
    <form className="pantalla" onSubmit={(e) => void guardar(e)}>
      <Barra titulo={titulo} volver="Cancelar" />
      <main className="contenido margen">
        <div className="monto-nuevo">
          <label>
            <span>{moneda === "PEN" ? "S/" : "US$"}</span>
            <input
              aria-label="Monto" inputMode="decimal" autoComplete="off" placeholder="0.00"
              autoFocus={!inicial}
              value={monto} onChange={(e) => setMonto(e.target.value)}
            />
          </label>
          <button
            type="button" className="opcion"
            onClick={() => setMoneda(moneda === "PEN" ? "USD" : "PEN")}
          >
            Cambiar a {moneda === "PEN" ? "US$" : "S/"}
          </button>
        </div>
        {monto && !montoLeido && <p className="error">Escribe un monto como 42.50.</p>}
        <label className="campo">
          <span>Dónde</span>
          <input maxLength={100} value={donde} onChange={(e) => setDonde(e.target.value)} />
        </label>
        <label className="campo">
          <span>Descripción</span>
          <input
            maxLength={LARGO_DESCRIPCION} placeholder="Opcional"
            value={descripcion} onChange={(e) => setDescripcion(e.target.value)}
          />
        </label>
        <label className="campo">
          <span>Fecha</span>
          <input type="date" max={hoyEnLima()} value={fecha} onChange={(e) => setFecha(e.target.value)} />
        </label>
        <label className="campo">
          <span>Hora</span>
          <input type="time" value={hora} onChange={(e) => setHora(e.target.value)} />
        </label>
        <h2 className="rotulo">Medio de pago</h2>
        <Opciones
          nombre="Medio de pago" opciones={MEDIOS.map((m) => [m, m])}
          elegida={medio} alElegir={setMedio}
        />
        <h2 className="rotulo">Categoría</h2>
        <Opciones
          nombre="Categoría" opciones={categorias.map((c) => [c.id, c.nombre])}
          elegida={categoria} alElegir={setCategoria}
        />
      </main>
      <footer className="pie">
        {error && <p role="alert" className="error">No se pudo guardar. Inténtalo otra vez.</p>}
        <button className="primario" disabled={!completo || guardando}>{inicial ? "Guardar cambios" : "Guardar gasto"}</button>
      </footer>
    </form>
  );
}
