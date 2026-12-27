import type { Movimiento } from "./api";

// Las fechas de la API ya vienen en hora de Lima. Se trabaja con su texto (AAAA-MM-DD) para que
// el día no cambie si el teléfono está en otra zona horaria.

const numero = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const fechaLima = new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima" });

export const monto = (centimos: number) => numero.format(centimos / 100).replace("-", "−");

export const hoyEnLima = (ahora = new Date()) => fechaLima.format(ahora);

/** "13:05" */
export const horaEnLima = (ahora = new Date()) =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Lima", timeStyle: "short" }).format(ahora);

/** Lo que escribió el usuario, con coma o punto, como "42.5". Null si no es un monto válido. */
export function leerMonto(escrito: string): string | null {
  const texto = escrito.trim().replace(",", ".");
  return /^\d{1,7}(\.\d{1,2})?$/.test(texto) && Number(texto) > 0 ? texto : null;
}

/** Para editar un monto: "38.50", sin separador de miles. */
export const enSoles = (centimos: number) => (centimos / 100).toFixed(2);
export const enCentimos = (soles: string) => Math.round(Number(soles) * 100);

export function sumarMeses(mes: string, cuantos: number): string {
  const [a, m] = mes.split("-").map(Number) as [number, number];
  return new Date(Date.UTC(a, m - 1 + cuantos, 1)).toISOString().slice(0, 7);
}

export function diasDelMes(mes: string): number {
  const [a, m] = mes.split("-").map(Number) as [number, number];
  return new Date(Date.UTC(a, m, 0)).getUTCDate();
}

const texto = (fecha: string, opciones: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("es", { ...opciones, timeZone: "UTC" }).format(
    new Date(`${fecha}T00:00:00Z`),
  );

/** "diciembre", o "diciembre de 2025" si no es el año en curso. */
export function nombreMes(mes: string, hoy: string): string {
  const mismoAnio = mes.slice(0, 4) === hoy.slice(0, 4);
  return texto(`${mes}-01`, { month: "long", year: mismoAnio ? undefined : "numeric" });
}

export const mesCorto = (mes: string) =>
  texto(`${mes}-01`, { month: "short" }).replace(".", "");

/** "L" para lunes. */
export const inicialDia = (fecha: string) => texto(fecha, { weekday: "narrow" });

/** "Hoy", "Ayer" o "Jueves 24". */
export function nombreDia(fecha: string, hoy: string): string {
  const dias = (Date.parse(hoy) - Date.parse(fecha)) / 86_400_000;
  if (dias === 0) return "Hoy";
  if (dias === 1) return "Ayer";
  const semana = texto(fecha, { weekday: "long" });
  return `${semana[0]!.toUpperCase()}${semana.slice(1)} ${Number(fecha.slice(8))}`;
}

/** "5 ene" */
export const diaCorto = (fecha: string) =>
  `${Number(fecha.slice(8, 10))} ${mesCorto(fecha.slice(0, 7))}`;

/** "ayer, 19:05" o "24 dic, 10:16". */
export function cuando(fecha: string, hoy: string): string {
  const dia = fecha.slice(0, 10);
  const relativo = nombreDia(dia, hoy);
  const nombre =
    relativo === "Hoy" || relativo === "Ayer"
      ? relativo.toLowerCase()
      : diaCorto(dia);
  const hora = fecha.slice(11, 16);
  return hora === "00:00" ? nombre : `${nombre}, ${hora}`; // iO no siempre da la hora
}

const FUENTES: Record<string, string> = { bcp: "BCP", io: "iO", yape: "Yape" };

export function medio(m: Pick<Movimiento, "fuente" | "tarjeta" | "detalle">): string {
  if (m.fuente === "manual") return m.detalle ?? "A mano";
  const nombre = FUENTES[m.fuente] ?? m.fuente;
  return m.tarjeta ? `${nombre} ····${m.tarjeta}` : nombre;
}

/** "Buenas tardes", según una hora como "13:05". */
export function saludo(hora: string): string {
  const h = Number(hora.slice(0, 2));
  if (h >= 5 && h < 12) return "Buenos días";
  return h >= 12 && h < 19 ? "Buenas tardes" : "Buenas noches";
}

/** El monto original si no es en soles: "US$ 3.95". */
export const original = (m: Movimiento) =>
  m.moneda === "PEN" ? null : `${m.moneda === "USD" ? "US$" : m.moneda} ${monto(m.centimos)}`;

/**
 * Clase CSS con el color del monto: verde si entra dinero, rojo si es un gasto (aunque falte
 * revisarlo) y gris si no cuenta.
 */
export function tono(m: Movimiento): "entra" | "sale" | "apagado" {
  // La API también marca los ingresos como "no_cuenta", así que van primero.
  if (m.tipo === "ingreso") return "entra";
  if (m.estado === "no_cuenta") return "apagado";
  return m.tipo === "devolucion" ? "entra" : "sale";
}
