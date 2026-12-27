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
  operacion: string | null;
  tarjeta: string | null;
  detalle: string | null;
  estado: "por_revisar" | "clasificado" | "no_cuenta";
  categoria_id: number | null;
  posible_duplicado_de: number | null;
  cuotas: number;
  descripcion: string | null; // la del usuario o, si no hay, el mensaje de Yape
  editable: boolean; // solo lo escrito a mano y sin aviso del banco
}

export interface MovimientoDelMes extends Movimiento {
  cuota: number;
  centimos_mes: number | null;
  suma_centimos: number; // lo que aporta al total: 0 si no cuenta, negativo si es devolución
}

export interface Mes {
  mes: string;
  total_centimos: number;
  limite_centimos: number | null; // null si no hay presupuesto general
  movimientos: MovimientoDelMes[];
}

export interface Resumen {
  nombre: string; // vacío si no se configuró el titular
  total_centimos: number;
  limite_centimos: number | null;
  promedio_dia_centimos: number;
  dias: { fecha: string; centimos: number }[]; // los últimos 7; el último es hoy
  mayor_hoy: MovimientoDelMes | null;
  medios: (Pick<Movimiento, "fuente" | "tarjeta" | "detalle"> & { centimos: number })[];
  comercios: { nombre: string; compras: number; centimos: number }[];
  ultimos: MovimientoDelMes[];
}

export interface Presupuesto {
  mes: string;
  gastado_centimos: number;
  limite_centimos: number | null;
  por_revisar_centimos: number; // está en el total, pero en ninguna categoría
  categorias: { categoria_id: number; gastado_centimos: number; limite_centimos: number | null }[];
}

export interface PresupuestoNuevo {
  general_centimos: number | null;
  categorias: Record<number, number>; // céntimos por id; las que faltan quedan sin límite
}

export interface Pendiente {
  movimiento: Movimiento;
  sugerencia_id: number | null;
  motivo: "comercio" | "persona" | "duplicado";
}

export type Emisor = "bcp" | "io";

export interface Cobro {
  cierre: string;
  vence: string;
  centimos_pen: number;
  centimos_usd: number;
  estimado: boolean; // false si viene del estado de cuenta
  pagado: boolean;
}

export interface Tarjeta {
  emisor: Emisor;
  nombre: string;
  ultimos4: string | null;
  linea_centimos: number;
  dia_cierre: number;
  dia_pago: number;
  deuda_centimos: number;
  disponible_centimos: number;
  ultimo: Cobro;
  en_curso: Cobro;
  compras_sin_convertir: number;
}

export type TarjetaNueva = Pick<
  Tarjeta, "nombre" | "ultimos4" | "linea_centimos" | "dia_cierre" | "dia_pago" | "deuda_centimos"
>;

export interface PagoNuevo {
  monto: string;
  moneda: "PEN" | "USD";
  fecha: string; // hora de Lima, sin zona
}

export interface GastoNuevo {
  monto: string; // decimal con punto, para no perder precisión
  moneda: "PEN" | "USD";
  fecha: string; // hora de Lima, sin zona
  contraparte: string;
  medio: string;
  categoria_id: number;
  descripcion: string;
}

const enviar = (method: "POST" | "PUT", cuerpo: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
});

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  const respuesta = await fetch(`/api${ruta}`, opciones);
  if (!respuesta.ok) throw new Error(`La API respondió ${respuesta.status}`);
  return respuesta.status === 204 ? (undefined as T) : respuesta.json();
}

export const api = {
  categorias: () => pedir<Categoria[]>("/categorias"),
  resumen: () => pedir<Resumen>("/resumen"),
  mes: (mes: string) => pedir<Mes>(`/movimientos?mes=${mes}`),
  presupuesto: (mes: string) => pedir<Presupuesto>(`/presupuesto?mes=${mes}`),
  guardarPresupuesto: (presupuesto: PresupuestoNuevo) =>
    pedir<void>("/presupuesto", enviar("PUT", presupuesto)),
  porRevisar: () => pedir<Pendiente[]>("/por-revisar"),
  /** `categoria` es null cuando el movimiento no cuenta como gasto. */
  clasificar: (id: number, categoria: number | null) =>
    pedir<Movimiento>(`/movimientos/${id}/categoria`, enviar("PUT", { categoria_id: categoria })),
  movimiento: (id: number) => pedir<Movimiento>(`/movimientos/${id}`),
  agregar: (gasto: GastoNuevo) => pedir<Movimiento>("/movimientos", enviar("POST", gasto)),
  corregir: (id: number, gasto: GastoNuevo) =>
    pedir<Movimiento>(`/movimientos/${id}`, enviar("PUT", gasto)),
  tarjetas: () => pedir<Tarjeta[]>("/tarjetas"),
  configurarTarjeta: (emisor: Emisor, tarjeta: TarjetaNueva) =>
    pedir<void>(`/tarjetas/${emisor}`, enviar("PUT", tarjeta)),
  pagarTarjeta: (emisor: Emisor, pago: PagoNuevo) =>
    pedir<void>(`/tarjetas/${emisor}/pagos`, enviar("POST", pago)),
  borrar: (id: number) => pedir<void>(`/movimientos/${id}`, { method: "DELETE" }),
  describir: (id: number, texto: string) =>
    pedir<Movimiento>(`/movimientos/${id}/descripcion`, enviar("PUT", { texto })),
  fijarCuotas: (id: number, numero: number) =>
    pedir<void>(`/movimientos/${id}/cuotas`, enviar("PUT", { numero })),
};
