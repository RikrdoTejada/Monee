import type { Presupuesto } from "@/api";
import { monto } from "@/utiles/formato";
import { estaCerca } from "@/utiles/limites";

const DIAS_ENTRE_REPORTES = 7;
const MAXIMO_LIMITES = 3;

interface Aviso {
  id: string;
  texto: string;
  enlace?: string;
}

/** Los límites cercanos o superados, del más usado al menos usado. */
function deLimites(p: Presupuesto, nombres: Map<number, string>): Aviso[] {
  const limites = [
    { id: "general", nombre: "todo el mes", gastado: p.gastado_centimos, limite: p.limite_centimos },
    ...p.categorias.map((c) => ({
      id: String(c.categoria_id), nombre: nombres.get(c.categoria_id) ?? "una categoría",
      gastado: c.gastado_centimos, limite: c.limite_centimos,
    })),
  ];
  return limites
    .filter((l): l is typeof l & { limite: number } => l.limite !== null && estaCerca(l.gastado, l.limite))
    .sort((a, b) => b.gastado / b.limite - a.gastado / a.limite)
    .map(({ id, nombre, gastado, limite }) => ({
      id, enlace: "#presupuesto",
      texto: gastado > limite
        ? `Te pasaste ${monto(gastado - limite)} en ${nombre}`
        : `Te quedan ${monto(limite - gastado)} en ${nombre}`,
    }));
}

/** Si nunca llegó un reporte no se insiste: quizá no usa Yape. */
function deYape(ultimo: string | null, hoy: string): Aviso[] {
  if (!ultimo) return [];
  const dias = Math.round((Date.parse(hoy) - Date.parse(ultimo)) / 86_400_000);
  if (dias < DIAS_ENTRE_REPORTES) return [];
  return [{
    id: "yape",
    texto: `Tu último reporte de Yape llegó hace ${dias} días. Envía otro a tu correo desde Yape.`,
  }];
}

interface Props {
  presupuesto: Presupuesto | null;
  nombres: Map<number, string>;
  ultimoReporteYape: string | null;
  hoy: string;
}

export function Avisos({ presupuesto, nombres, ultimoReporteYape, hoy }: Props) {
  const limites = presupuesto ? deLimites(presupuesto, nombres) : [];
  const ocultos = limites.length - MAXIMO_LIMITES;
  const avisos = limites.slice(0, MAXIMO_LIMITES);
  if (ocultos > 0) {
    avisos.push({
      id: "ocultos", enlace: "#presupuesto",
      texto: ocultos === 1 ? "Y 1 límite más" : `Y ${ocultos} límites más`,
    });
  }
  avisos.push(...deYape(ultimoReporteYape, hoy));
  if (avisos.length === 0) return null;
  return (
    <ul className="avisos" aria-label="Avisos">
      {avisos.map(({ id, texto, enlace }) => (
        <li key={id}>{enlace ? <a href={enlace}>{texto}</a> : texto}</li>
      ))}
    </ul>
  );
}
