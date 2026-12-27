import type { Mes } from "@/api";
import { diasDelMes, mesCorto, monto } from "@/utiles/formato";

const ANCHO = 350;
const BASE = 98;
const TECHO = 10;

/** Gasto acumulado al final de cada día. Las cuotas de meses anteriores cuentan desde el día 1. */
export function acumulado(mes: Mes, hoy: string): number[] {
  const enCurso = hoy.startsWith(mes.mes);
  const porDia = Array<number>(enCurso ? Number(hoy.slice(8)) : diasDelMes(mes.mes)).fill(0);
  for (const m of mes.movimientos) {
    const dia = m.fecha.startsWith(mes.mes) ? Number(m.fecha.slice(8, 10)) : 1;
    const i = Math.min(dia, porDia.length) - 1;
    porDia[i] = porDia[i]! + m.suma_centimos;
  }
  let suma = 0;
  return porDia.map((centimos) => (suma += centimos));
}

export function GraficoDelMes({ mes, hoy }: { mes: Mes; hoy: string }) {
  const dias = diasDelMes(mes.mes);
  const valores = acumulado(mes, hoy);
  const maximo = Math.max(...valores, mes.limite_centimos ?? 0, 1);
  const x = (dia: number) => 6 + ((dia - 1) / (dias - 1)) * (ANCHO - 12);
  const y = (centimos: number) => BASE - (Math.max(centimos, 0) / maximo) * (BASE - TECHO);
  const ultimo = valores.length;

  return (
    <figure className="grafico">
      <svg
        role="img"
        aria-label={`Gasto acumulado del mes: ${monto(mes.total_centimos)} soles`}
        viewBox={`0 0 ${ANCHO} 104`}
      >
        <path className="eje" d={`M0 ${BASE}H${ANCHO}`} />
        {mes.limite_centimos !== null && (
          <path className="ritmo" d={`M${x(1)} ${y(mes.limite_centimos / dias)}L${x(dias)} ${y(mes.limite_centimos)}`} />
        )}
        <polyline points={valores.map((v, i) => `${x(i + 1)},${y(v)}`).join(" ")} />
        <circle cx={x(ultimo)} cy={y(valores[ultimo - 1]!)} r="5" />
      </svg>
      <figcaption>
        <span>1 {mesCorto(mes.mes)}</span>
        {mes.limite_centimos !== null && <span>- - ritmo del presupuesto</span>}
        <span>{dias} {mesCorto(mes.mes)}</span>
      </figcaption>
    </figure>
  );
}
