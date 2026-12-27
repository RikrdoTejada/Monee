import { Icono, type NombreIcono } from "./Icono";

type Pantalla = "inicio" | "revisar" | "tendencias" | "tarjetas";

const PANTALLAS: { id: Pantalla; nombre: string; icono: NombreIcono }[] = [
  { id: "inicio", nombre: "Inicio", icono: "inicio" },
  { id: "revisar", nombre: "Por revisar", icono: "bandeja" },
  { id: "tendencias", nombre: "Tendencias", icono: "tendencias" },
  { id: "tarjetas", nombre: "Tarjetas", icono: "tarjeta" },
];

interface Props {
  actual: Pantalla;
  pendientes: number;
}

export function Navegacion({ actual, pendientes }: Props) {
  // Al revisar, el botón flotante taparía los de la tarjeta.
  const revisando = actual === "revisar" && pendientes > 0;
  return (
    <nav className="navegacion" aria-label="Principal">
      {!revisando && (
        <a className="flotante" href="#agregar" aria-label="Agregar gasto">
          <Icono nombre="agregar" />
        </a>
      )}
      {PANTALLAS.map(({ id, nombre, icono }) => (
        <a key={id} href={`#${id}`} aria-current={id === actual ? "page" : undefined}>
          <span className="icono">
            <Icono nombre={icono} />
            {id === "revisar" && pendientes > 0 && <span className="globo">{pendientes}</span>}
          </span>
          {nombre}
        </a>
      ))}
    </nav>
  );
}
