import type { Movimiento } from "@/api";

const NUMEROS = Array.from({ length: 36 }, (_, i) => i + 1);

/** Solo las compras avisadas por una tarjeta pueden ir en cuotas. */
export const admiteCuotas = (m: Movimiento) =>
  m.tipo === "gasto" && (m.fuente === "bcp" || m.fuente === "io");

interface Props {
  id: string; // para enlazarlo con su etiqueta
  valor: number;
  desactivado?: boolean;
  alCambiar: (numero: number) => void;
}

export function Cuotas({ id, valor, desactivado, alCambiar }: Props) {
  return (
    <select
      id={id} value={valor} disabled={desactivado}
      onChange={(e) => alCambiar(Number(e.target.value))}
    >
      {NUMEROS.map((n) => <option key={n} value={n}>{n === 1 ? "Sin cuotas" : n}</option>)}
    </select>
  );
}
