import { useEffect, useState } from "react";

const FRASES = [
  "¡El café también cuenta!",
  "¡100% libre de Excel!",
  "¡Ahora con más céntimos!",
  "¡Hecho en Lima!",
  "¡Cada sol suma!",
  "¡No acepta diamantes!",
  "¡También funciona los lunes!",
  "¡Tu yo de fin de mes te saluda!",
  "¡Sin letra pequeña!",
  "¡Hoy es un buen día para ahorrar!",
  "¡Poco a poco se llena la alcancía!",
  "¡Cuidado con los creepers y las ofertas!",
  "¡El delivery te extraña!",
  "¡Vas mejor de lo que crees!",
  "¡Compila a la primera!",
  "¡Un gasto a la vez!",
  "¡Lo barato sale caro!",
  "¡Con yapa incluida!",
  "¡Guarda pan para mayo!",
  "¡Más vale sol en mano!",
  "¡Ese antojo puede esperar!",
  "¡Lee los correos por ti!",
  "¡Aprobado por tu alcancía!",
  "¡Hoy cocinas tú!",
  "¡No cava hacia abajo!",
  "¡Ideal para fines de quincena!",
  "¡Las metas también se pagan en cuotas!",
  "¡Sin anuncios, sin dramas!",
  "¡Recuerda tomar agua, es gratis!",
  "¡Caminar no cobra tarifa dinámica!",
  "¡Funciona en mi máquina!",
  "¡Presupuesto en modo supervivencia!",
  "¡Orgullosamente en modo oferta!",
  "¡Hoy ganas tú, no el carrito!",
  "¡Ya diste el primer paso: mirar!",
  "¡Ahorrar también es un superpoder!",
  "¡Contiene trazas de chifa!",
  "¡Hasta el vuelto importa!",
  "¡Respira, es solo un número!",
  "¡Tú puedes con este mes!",
];

/** Otra frase al azar, distinta de la anterior. */
export function otraFrase(anterior?: string, azar = Math.random()): string {
  const demas = FRASES.filter((f) => f !== anterior);
  return demas[Math.floor(azar * demas.length)]!;
}

let actual = otraFrase();

/** Cambia cada vez que se abre la app o se vuelve a ella, no al pasar de una pantalla a otra. */
export function usarFrase(): string {
  const [frase, setFrase] = useState(actual);
  useEffect(() => {
    const alVolver = () => {
      if (document.visibilityState === "visible") setFrase((actual = otraFrase(actual)));
    };
    document.addEventListener("visibilitychange", alVolver);
    return () => document.removeEventListener("visibilitychange", alVolver);
  }, []);
  return frase;
}
