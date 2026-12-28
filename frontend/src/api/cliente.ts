import type {
  Categoria, Emisor, GastoNuevo, Mes, Movimiento, PagoNuevo, Pendiente, Presupuesto, PresupuestoNuevo,
  Regla, Resumen, Tarjeta, TarjetaNueva, Tendencias,
} from "./tipos";

const enviar = (method: "POST" | "PUT", cuerpo: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
});

export class ErrorApi extends Error {
  constructor(readonly estado: number) {
    super(`La API respondió ${estado}`);
  }
}

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  const respuesta = await fetch(`/api${ruta}`, opciones);
  if (!respuesta.ok) throw new ErrorApi(respuesta.status);
  return respuesta.status === 204 ? (undefined as T) : respuesta.json();
}

export const api = {
  categorias: () => pedir<Categoria[]>("/categorias"),
  crearCategoria: (nombre: string) =>
    pedir<Categoria>("/categorias", enviar("POST", { nombre })),
  renombrarCategoria: (id: number, nombre: string) =>
    pedir<void>(`/categorias/${id}`, enviar("PUT", { nombre })),
  /** Sus gastos y reglas pasan a `destino`. */
  borrarCategoria: (id: number, destino: number) =>
    pedir<void>(`/categorias/${id}?destino=${destino}`, { method: "DELETE" }),
  reglas: () => pedir<Regla[]>("/reglas"),
  agregarRegla: (texto: string, categoria: number) =>
    pedir<void>("/reglas", enviar("POST", { texto, categoria_id: categoria })),
  moverRegla: (regla: Regla) => pedir<void>("/reglas", enviar("PUT", regla)),
  quitarRegla: ({ texto, exacta }: Regla) =>
    pedir<void>(`/reglas?${new URLSearchParams({ texto, exacta: String(exacta) })}`, { method: "DELETE" }),
  resumen: () => pedir<Resumen>("/resumen"),
  tendencias: () => pedir<Tendencias>("/tendencias"),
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
