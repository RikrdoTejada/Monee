import { useState } from "react";
import { api, type Categoria, ErrorApi, type Regla } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Barra, volver } from "@/componentes/Barra";
import { CampoGuardable } from "@/componentes/CampoGuardable";
import { Icono } from "@/componentes/Icono";
import { usarDatos } from "@/utiles/usarDatos";

const LARGO_NOMBRE = 40;
const REPETIDA = "Ya existe una categoría con ese nombre.";

/** Hace un cambio y muestra el error. `repetido` es el mensaje si ya existe lo que se guarda. */
function usarCambio() {
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function cambiar(accion: () => Promise<unknown>, repetido?: string) {
    setGuardando(true);
    setError(null);
    try {
      await accion();
    } catch (e) {
      const esRepetido = repetido && e instanceof ErrorApi && e.estado === 409;
      setError(esRepetido ? repetido : "No se pudo guardar. Inténtalo otra vez.");
    }
    setGuardando(false);
  }
  return { guardando, error, cambiar };
}

interface PropsLista {
  categorias: Categoria[];
  alCambiar: () => Promise<unknown>;
}

export function ListaCategorias({ categorias, alCambiar }: PropsLista) {
  const { guardando, error, cambiar } = usarCambio();
  return (
    <div className="pantalla">
      <Barra titulo="Categorías" volver="Volver" />
      <main className="contenido margen">
        <CampoGuardable
          key={categorias.length} nombre="Nueva" texto="" vacio="Nombre" boton="Agregar"
          largo={LARGO_NOMBRE} obligatorio guardando={guardando}
          alGuardar={(nombre) =>
            void cambiar(async () => {
              await api.crearCategoria(nombre);
              await alCambiar();
            }, REPETIDA)
          }
        />
        {error && <p role="alert" className="error ayuda">{error}</p>}
        <ul className="grupo">
          {categorias.map((c) => (
            <li key={c.id}>
              <a className="fila" href={`#categoria/${c.id}`}>
                <span className="datos nombre">{c.nombre}</span>
                <Icono nombre="siguiente" />
              </a>
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}

interface PropsEditar extends PropsLista {
  id: number;
}

export function EditarCategoria({ id, categorias, alCambiar }: PropsEditar) {
  const { valor: reglas, error: sinDatos, recargar } = usarDatos("reglas", api.reglas);
  const { guardando, error, cambiar } = usarCambio();
  const categoria = categorias.find((c) => c.id === id);

  if (!categoria || !reglas) {
    return (
      <div className="pantalla">
        <Barra titulo="Categoría" volver="Volver" />
        {categoria ? (
          <Aviso error={sinDatos} alReintentar={() => void recargar()} />
        ) : (
          <p className="aviso">Esta categoría ya no existe.</p>
        )}
      </div>
    );
  }
  const suyas = reglas.filter((r) => r.categoria_id === id);
  const guardar = (accion: () => Promise<unknown>, repetido?: string) =>
    void cambiar(async () => {
      await accion();
      await Promise.all([recargar(), alCambiar()]);
    }, repetido);

  return (
    <div className="pantalla">
      <Barra titulo="Categoría" volver="Volver" />
      <main className="contenido margen">
        <CampoGuardable
          key={categoria.nombre} nombre="Nombre" texto={categoria.nombre} vacio="Nombre"
          largo={LARGO_NOMBRE} obligatorio guardando={guardando}
          alGuardar={(nombre) => guardar(() => api.renombrarCategoria(id, nombre), REPETIDA)}
        />
        <h2 className="rotulo">Comercios de esta categoría</h2>
        <CampoGuardable
          key={suyas.length} nombre="Agregar" texto="" vacio="Nombre o parte de él" boton="Agregar"
          largo={100} obligatorio guardando={guardando}
          alGuardar={(texto) =>
            guardar(() => api.agregarRegla(texto, id), "Ese comercio ya está en una categoría.")
          }
        />
        <dl className="detalle grupo reglas">
          {suyas.map((regla) => (
            <FilaRegla
              key={`${regla.texto} ${regla.exacta}`} regla={regla} categorias={categorias}
              guardando={guardando}
              alMover={(destino) => guardar(() => api.moverRegla({ ...regla, categoria_id: destino }))}
              alQuitar={() => guardar(() => api.quitarRegla(regla))}
            />
          ))}
        </dl>
        <p className="nota ayuda">
          Sus próximos gastos tendrán esta categoría. Lo ya clasificado no cambia. En pagos a
          personas solo es una sugerencia.
        </p>
        {categorias.length > 1 && (
          <Borrar
            otras={categorias.filter((c) => c.id !== id)} guardando={guardando}
            alBorrar={(destino) =>
              void cambiar(async () => {
                await api.borrarCategoria(id, destino);
                await alCambiar();
                volver();
              })
            }
          />
        )}
      </main>
      {error && <p role="alert" className="error margen">{error}</p>}
    </div>
  );
}

interface PropsRegla {
  regla: Regla;
  categorias: Categoria[];
  guardando: boolean;
  alMover: (destino: number) => void;
  alQuitar: () => void;
}

const QUITAR = "quitar";

function FilaRegla({ regla, categorias, guardando, alMover, alQuitar }: PropsRegla) {
  return (
    <div>
      <dt>
        <span className="nombre">{regla.texto}</span>
        <span className="nota">{regla.exacta ? "Nombre completo" : "Contiene este texto"}</span>
      </dt>
      <dd>
        <select
          aria-label={`Categoría de ${regla.texto}`} value={regla.categoria_id} disabled={guardando}
          onChange={(e) => (e.target.value === QUITAR ? alQuitar() : alMover(Number(e.target.value)))}
        >
          {categorias.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          <option value={QUITAR}>Olvidar comercio</option>
        </select>
      </dd>
    </div>
  );
}

interface PropsBorrar {
  otras: Categoria[];
  guardando: boolean;
  alBorrar: (destino: number) => void;
}

/** Pide a dónde van sus gastos: sin categoría volverían todos a Por revisar. */
function Borrar({ otras, guardando, alBorrar }: PropsBorrar) {
  const [abierto, setAbierto] = useState(false);
  const [destino, setDestino] = useState<number | null>(null);
  if (!abierto) {
    return (
      <div className="acciones correcciones">
        <button className="secundario" onClick={() => setAbierto(true)}>Borrar categoría</button>
      </div>
    );
  }
  return (
    <>
      <h2 className="rotulo"><label htmlFor="destino">¿A dónde pasan sus gastos y comercios?</label></h2>
      <select
        id="destino" className="selector-destino" value={destino ?? ""}
        onChange={(e) => setDestino(Number(e.target.value))}
      >
        <option value="" disabled>Elige una categoría</option>
        {otras.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
      </select>
      <p className="nota ayuda">No se puede deshacer. Su límite también se borra.</p>
      <div className="acciones correcciones">
        <button className="secundario" onClick={() => setAbierto(false)}>Cancelar</button>
        <button
          className="secundario peligro" disabled={guardando || destino === null}
          onClick={() => alBorrar(destino!)}
        >
          Sí, borrar
        </button>
      </div>
    </>
  );
}
