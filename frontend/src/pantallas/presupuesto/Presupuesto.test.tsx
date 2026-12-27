import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Presupuesto as Datos } from "@/api";
import { hoyEnLima } from "@/utiles/formato";
import { EditarPresupuesto, Presupuesto } from "./Presupuesto";

const mes = hoyEnLima().slice(0, 7);
const categorias = [
  { id: 1, nombre: "Compras" }, { id: 2, nombre: "Salud" }, { id: 3, nombre: "Otros" },
];
const datos: Datos = {
  mes, gastado_centimos: 60000, limite_centimos: 100000, por_revisar_centimos: 1000,
  categorias: [
    { categoria_id: 1, gastado_centimos: 45000, limite_centimos: 40000 },
    { categoria_id: 2, gastado_centimos: 2000, limite_centimos: 20000 },
    { categoria_id: 3, gastado_centimos: 12000, limite_centimos: null },
  ],
};
let guardados: unknown[];

beforeEach(() => {
  guardados = [];
  vi.stubGlobal("fetch", async (_: string, opciones?: RequestInit) => {
    if (!opciones?.method) return Response.json(datos);
    guardados.push(JSON.parse(opciones.body as string));
    return new Response(null, { status: 204 });
  });
});
afterEach(cleanup);

test("muestra lo que queda y dónde te pasaste", async () => {
  const { container } = render(<Presupuesto mes={mes} categorias={categorias} />);
  await screen.findByText("Te quedan este mes");
  expect(container.querySelector(".total")!.textContent).toBe("400.00");
  screen.getByText("te pasaste 50.00 de 400.00");
  screen.getByText("quedan 180.00 de 200.00");
  screen.getByText("120.00"); // sin límite propio
  screen.getByText("Editar");
});

test("los meses pasados no se editan", async () => {
  render(<Presupuesto mes="2020-01" categorias={categorias} />);
  await screen.findByText("Por categoría");
  expect(screen.queryByText("Editar")).toBeNull();
});

test("guarda los límites; un campo vacío quita el suyo", async () => {
  render(<EditarPresupuesto categorias={categorias} />);
  const general = await screen.findByLabelText<HTMLInputElement>("Todo el mes S/");
  expect(general.value).toBe("1000.00");
  const guardar = screen.getByRole("button", { name: "Guardar" });
  const escribir = (campo: string, value: string) =>
    fireEvent.change(screen.getByLabelText(campo), { target: { value } });
  escribir("Salud", "");
  escribir("Compras", "mil");
  expect(guardar).toHaveProperty("disabled", true);
  escribir("Compras", "1200,5");
  screen.getByText(/suman 1,200.50, más que el del mes/);
  fireEvent.click(guardar);
  await waitFor(() => expect(guardados).toEqual([
    { general_centimos: 100000, categorias: { 1: 120050 } },
  ]));
});
