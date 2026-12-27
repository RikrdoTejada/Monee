import type { Gasto, Serie } from "@/api";
import { monto } from "@/utiles/formato";

export type Vista = "semanas" | "meses";

/**
 * Compara un periodo con el anterior. El que está en curso se compara con lo que se llevaba a
 * esta misma altura: contra el periodo completo casi siempre parecería que se gastó menos.
 */
export function comparar(
  serie: Serie, elegido: number, vista: Vista, valor: (gasto: Gasto) => number,
): string {
  const enCurso = elegido === serie.periodos.length - 1;
  const anterior = enCurso ? serie.antes : serie.periodos[elegido - 1]?.gasto;
  if (!anterior) {
    return vista === "meses" ? "Es el primer mes con gastos" : "Es la primera semana con gastos";
  }
  const cual = vista === "meses" ? "el mes anterior" : "la semana anterior";
  const contra = enCurso ? `${cual} a esta altura` : cual;
  const diferencia = valor(serie.periodos[elegido]!.gasto) - valor(anterior);
  if (diferencia === 0) return `Igual que ${contra}`;
  return `${monto(Math.abs(diferencia))} ${diferencia > 0 ? "más" : "menos"} que ${contra}`;
}
