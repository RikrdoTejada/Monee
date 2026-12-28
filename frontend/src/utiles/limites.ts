const CERCA = 0.8;

/** Si ya se usó el 80% de un límite, o más. */
export const estaCerca = (gastado: number, limite: number) => gastado >= limite * CERCA;
