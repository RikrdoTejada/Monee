import { expect, test } from "vitest";
import { delMes } from "@/pruebas/servidor";
import { acumulado } from "./GraficoDelMes";
import { agrupar } from "./Historial";

test("agrupa por día y suma las cuotas anteriores desde el día 1", () => {
  const movimientos = [
    delMes({ id: 3, fecha: "2026-12-03T10:00:00-05:00", suma_centimos: 100 }),
    delMes({ id: 2, fecha: "2026-12-03T09:00:00-05:00", suma_centimos: -30 }),
    delMes({ id: 1, fecha: "2026-11-20T09:00:00-05:00", suma_centimos: 500 }),
  ];
  const grupos = agrupar(movimientos, "2026-12", "2026-12-04");
  expect(grupos.map(([titulo, g]) => [titulo, g.length])).toEqual([
    ["Ayer", 2], ["Cuotas de meses anteriores", 1],
  ]);
  const mes = { mes: "2026-12", total_centimos: 570, limite_centimos: null, movimientos };
  expect(acumulado(mes, "2026-12-04")).toEqual([500, 500, 570, 570]);
  expect(acumulado(mes, "2027-01-02")).toHaveLength(31);
});
