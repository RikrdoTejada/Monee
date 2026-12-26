// Los tipos copian las respuestas de backend/monee/api.py. Los montos van en céntimos.

export interface Categoria {
  id: number;
  nombre: string;
}

export interface Movimiento {
  id: number;
  tipo: "gasto" | "ingreso" | "devolucion";
  centimos: number;
  moneda: string;
  centimos_pen: number | null; // null si aún no hay tipo de cambio
  fecha: string; // siempre en hora de Lima
  contraparte: string;
  fuente: string;
  tarjeta: string | null;
  detalle: string | null;
  estado: "por_revisar" | "clasificado" | "no_cuenta";
  categoria_id: number | null;
  posible_duplicado_de: number | null;
  cuotas: number;
}

export interface MovimientoDelMes extends Movimiento {
  cuota: number;
  centimos_mes: number | null;
  suma_centimos: number; // lo que aporta al total: 0 si no cuenta, negativo si es devolución
}

export interface Mes {
  mes: string;
  total_centimos: number;
  movimientos: MovimientoDelMes[];
}

export interface Pendiente {
  movimiento: Movimiento;
  sugerencia_id: number | null;
  motivo: "comercio" | "persona" | "duplicado";
}

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  const respuesta = await fetch(`/api${ruta}`, opciones);
  if (!respuesta.ok) throw new Error(`La API respondió ${respuesta.status}`);
  return respuesta.json();
}

export const api = {
  categorias: () => pedir<Categoria[]>("/categorias"),
  mes: (mes: string) => pedir<Mes>(`/movimientos?mes=${mes}`),
  porRevisar: () => pedir<Pendiente[]>("/por-revisar"),
  /** `categoria` es null cuando el movimiento no cuenta como gasto. */
  clasificar: (id: number, categoria: number | null) =>
    pedir<Movimiento>(`/movimientos/${id}/categoria`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ categoria_id: categoria }),
    }),
};
