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
  ultimo_reporte_yape: string | null; // AAAA-MM-DD
}

export interface Regla {
  texto: string;
  exacta: boolean; // la aprendió de una respuesta y compara el nombre completo
  categoria_id: number;
}

export interface Gasto {
  total_centimos: number;
  categorias: Record<number, number>; // céntimos por id, sin lo que está por revisar
}

export interface Periodo {
  desde: string;
  hasta: string;
  gasto: Gasto;
  limite_centimos: number | null;
  limites: Record<number, number>;
}

export interface Serie {
  periodos: Periodo[]; // el último está en curso
  antes: Gasto | null; // el periodo anterior, a esta misma altura
}

export interface Tendencias {
  meses: Serie;
  semanas: Serie;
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
