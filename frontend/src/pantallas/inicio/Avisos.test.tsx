import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import type { Presupuesto } from "@/api";
import { Avisos } from "./Avisos";

afterEach(cleanup);

const HOY = "2026-12-28";
const categorias = (...usos: [gastado: number, limite: number | null][]): Presupuesto => ({
  mes: "2026-12", gastado_centimos: 79900, limite_centimos: 100000, por_revisar_centimos: 0,
  categorias: usos.map(([gastado_centimos, limite_centimos], i) => ({
    categoria_id: i + 1, gastado_centimos, limite_centimos,
  })),
});
const NOMBRES = new Map([[1, "Compras"], [2, "Salud"], [3, "IA"], [4, "Delivery"], [5, "Otros"]]);

function textos(presupuesto: Presupuesto | null, reporte: string | null = null): (string | null)[] {
  render(<Avisos presupuesto={presupuesto} nombres={NOMBRES} ultimoReporteYape={reporte} hoy={HOY} />);
  return screen.queryAllByRole("listitem").map((li) => li.textContent);
}

test("avisa desde el 80%, primero lo más usado", () => {
  expect(textos(categorias([8000, 10000], [12000, 10000], [7999, 10000], [50000, null]))).toEqual([
    "Te pasaste 20.00 en Salud", "Te quedan 20.00 en Compras",
  ]);
});

test("incluye el límite general y resume si hay muchos", () => {
  const p = categorias([90, 100], [91, 100], [92, 100], [93, 100]);
  expect(textos({ ...p, gastado_centimos: 99000 })).toEqual([
    "Te quedan 10.00 en todo el mes", "Te quedan 0.07 en Delivery",
    "Te quedan 0.08 en IA", "Y 2 límites más",
  ]);
});

test("recuerda el reporte de Yape a los 7 días", () => {
  expect(textos(null, "2026-12-22")).toEqual([]);
  cleanup();
  expect(textos(null, "2026-12-21")[0]).toMatch(/^Tu último reporte de Yape llegó hace 7 días/);
  cleanup();
  expect(textos(null)).toEqual([]);
});
