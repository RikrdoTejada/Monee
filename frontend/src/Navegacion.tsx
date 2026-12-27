import { Icono, type NombreIcono } from "./Icono";

type Pantalla = "inicio" | "revisar" | "tarjetas";

const PANTALLAS: { id: Pantalla; nombre: string; icono: NombreIcono }[] = [
  { id: "inicio", nombre: "Inicio", icono: "inicio" },
  { id: "revisar", nombre: "Por revisar", icono: "bandeja" },
  { id: "tarjetas", nombre: "Tarjetas", icono: "tarjeta" },
];

export function Navegacion({ actual, pendientes }: { actual: Pantalla; pendientes: number }) {
  return (
    <nav className="navegacion" aria-label="Principal">
      <a className="flotante" href="#agregar" aria-label="Agregar gasto"><Icono nombre="agregar" /></a>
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
