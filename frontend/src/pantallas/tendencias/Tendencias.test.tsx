import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Gasto, Periodo, Tendencias as Datos } from "@/api";
import { Tendencias } from "./Tendencias";

const gasto = (total: number, categorias: Gasto["categorias"] = {}): Gasto => ({
  total_centimos: total, categorias,
});
const periodo = (desde: string, hasta: string, g: Gasto, cambios: Partial<Periodo> = {}): Periodo => ({
  desde, hasta, gasto: g, limite_centimos: null, limites: {}, ...cambios,
});
const noviembre = periodo("2026-11-01", "2026-11-30", gasto(50000, { 1: 50000 }));
const diciembre = periodo(
  "2026-12-01", "2026-12-31", gasto(30000, { 1: 8000, 2: 20000 }), { limite_centimos: 90000 },
);
const semana = periodo("2026-12-21", "2026-12-27", gasto(1500));

let datos: Datos;

beforeEach(() => {
  datos = {
    meses: { periodos: [noviembre, diciembre], antes: gasto(25000, { 1: 25000 }) },
    semanas: { periodos: [semana], antes: null },
  };
  vi.stubGlobal("fetch", async () => Response.json(datos));
});
afterEach(cleanup);

const mostrar = () =>
  render(
    <Tendencias
      categorias={[{ id: 1, nombre: "Compras" }, { id: 2, nombre: "Salud" }, { id: 3, nombre: "Otros" }]}
      navegacion={null}
    />,
  );

test("compara el mes en curso a la misma altura y los anteriores completos", async () => {
  mostrar();
  await screen.findByText("50.00 más que el mes anterior a esta altura");
  screen.getByRole("button", { name: "dic: 300.00, límite 900.00" });
  fireEvent.click(screen.getByRole("button", { name: "nov: 500.00" }));
  screen.getByText("Es el primer mes con gastos");
});

test("al elegir una categoría, las barras muestran solo esa", async () => {
  mostrar();
  await screen.findByText(/20\.00/);
  expect(screen.queryByText("Otros")).toBeNull(); // nunca tuvo gastos
  fireEvent.click(screen.getByRole("button", { name: /^Compras/ }));
  screen.getByText("170.00 menos que el mes anterior a esta altura");
  screen.getByRole("button", { name: "dic: 80.00" }); // sin el límite general
});

test("con un solo mes empieza por semanas", async () => {
  datos.meses = { periodos: [diciembre], antes: null };
  mostrar();
  await screen.findByText("Del 21 dic al 27 dic");
  screen.getByText("Es la primera semana con gastos");
  fireEvent.click(screen.getByRole("button", { name: "Meses" }));
  screen.getByText("Es el primer mes con gastos");
});
