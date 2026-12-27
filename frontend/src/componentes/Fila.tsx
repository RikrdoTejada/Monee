import type { MovimientoDelMes } from "@/api";
import { cuando, monto, original, tono } from "@/utiles/formato";

interface Props {
  m: MovimientoDelMes;
  categoria: string | undefined;
  hoy?: string; // para decir también cuándo fue
}

export function Fila({ m, categoria, hoy }: Props) {
  const contenido = (
    <>
      <span className="datos">
        <span className="nombre">{m.contraparte}</span>
        <span className={m.estado === "por_revisar" ? "nota pendiente" : "nota"}>
          {[...notas(m, categoria), ...(hoy ? [cuando(m.fecha, hoy)] : [])].join(" · ")}
        </span>
        {m.descripcion && <span className="nota descripcion">{m.descripcion}</span>}
      </span>
      <span className={`monto ${tono(m)}`}>{montoDe(m)}</span>
    </>
  );
  return (
    <li>
      <a className="fila" href={m.estado === "por_revisar" ? `#revisar/${m.id}` : `#gasto/${m.id}`}>
        {contenido}
      </a>
    </li>
  );
}

function notas(m: MovimientoDelMes, categoria: string | undefined): string[] {
  const estado = {
    por_revisar: "Por revisar",
    clasificado: categoria ?? "Sin categoría",
    no_cuenta: m.tipo === "ingreso" ? "Ingreso" : "No cuenta",
  }[m.estado];
  const notas = [estado];
  if (m.estado === "por_revisar" && m.posible_duplicado_de) notas.push("posible duplicado, no suma");
  if (m.tipo === "devolucion") notas.push("Devolución");
  if (m.cuotas > 1) notas.push(`Cuota ${m.cuota} de ${m.cuotas}`);
  const enOtraMoneda = original(m);
  if (enOtraMoneda && m.centimos_mes !== null) notas.push(enOtraMoneda);
  if (m.centimos_mes === null) notas.push("sin tipo de cambio");
  return notas;
}

export function montoDe(m: MovimientoDelMes): string {
  if (m.centimos_mes === null) return original(m) ?? monto(m.centimos);
  return monto(m.tipo === "devolucion" ? -m.centimos_mes : m.centimos_mes);
}
