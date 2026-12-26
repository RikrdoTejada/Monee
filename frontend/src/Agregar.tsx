import { type FormEvent, useState } from "react";
import { api, type Categoria } from "./api";
import { Barra } from "./Barra";
import { horaEnLima, hoyEnLima, leerMonto } from "./formato";
import { Opciones } from "./Opciones";

const MEDIOS = ["BBVA", "Efectivo", "Otro"];

export function Agregar({ categorias }: { categorias: Categoria[] }) {
  const [monto, setMonto] = useState("");
  const [moneda, setMoneda] = useState<"PEN" | "USD">("PEN");
  const [donde, setDonde] = useState("");
  const [fecha, setFecha] = useState(() => hoyEnLima());
  const [hora, setHora] = useState(() => horaEnLima());
  const [medio, setMedio] = useState(MEDIOS[0]!);
  const [categoria, setCategoria] = useState<number | null>(null);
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
      await api.agregar({
        monto: montoLeido, moneda, fecha: `${fecha}T${hora}`, contraparte: donde.trim(), medio,
        categoria_id: categoria,
      });
      location.replace(`#inicio/${fecha.slice(0, 7)}`);
    } catch {
      setError(true);
      setGuardando(false);
    }
  }

  return (
    <form className="pantalla" onSubmit={(e) => void guardar(e)}>
      <Barra titulo="Agregar gasto" volver="Cancelar" />
      <main className="contenido margen">
        <div className="monto-nuevo">
          <label>
            <span>{moneda === "PEN" ? "S/" : "US$"}</span>
            <input
              aria-label="Monto" inputMode="decimal" autoComplete="off" placeholder="0.00" autoFocus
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
        <button className="primario" disabled={!completo || guardando}>Guardar gasto</button>
      </footer>
    </form>
  );
}
