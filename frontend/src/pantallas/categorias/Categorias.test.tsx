import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { EditarCategoria, ListaCategorias } from "./Categorias";

const categorias = [{ id: 1, nombre: "Compras" }, { id: 2, nombre: "Salud" }];
const alCambiar = vi.fn(async () => {});
let pedidos: [metodo: string, ruta: string, cuerpo: unknown][];
let estado: number;

beforeEach(() => {
  pedidos = [];
  estado = 204;
  alCambiar.mockClear();
  vi.stubGlobal("fetch", async (ruta: string, opciones?: RequestInit) => {
    if (!opciones) {
      return Response.json([
        { texto: "TIENDA UNO", exacta: true, categoria_id: 1 },
        { texto: "BOTICA & CO", exacta: false, categoria_id: 2 },
      ]);
    }
    pedidos.push([opciones.method!, ruta, opciones.body ? JSON.parse(opciones.body as string) : null]);
    return estado === 204 ? new Response(null, { status: 204 }) : Response.json({}, { status: estado });
  });
});
afterEach(cleanup);

const escribir = (campo: string, value: string) =>
  fireEvent.change(screen.getByLabelText(campo), { target: { value } });

test("avisa si la categoría nueva ya existe y conserva lo escrito", async () => {
  estado = 409;
  render(<ListaCategorias categorias={categorias} alCambiar={alCambiar} />);
  expect(screen.queryByText("Agregar")).toBeNull();
  escribir("Nueva", " salud ");
  fireEvent.click(screen.getByText("Agregar"));
  await screen.findByText("Ya existe una categoría con ese nombre.");
  expect(pedidos).toEqual([["POST", "/api/categorias", { nombre: "salud" }]]);
  expect(screen.getByLabelText<HTMLInputElement>("Nueva").value).toBe(" salud ");
  expect(alCambiar).not.toHaveBeenCalled();
});

test("mueve y olvida los comercios de la categoría", async () => {
  render(<EditarCategoria id={2} categorias={categorias} alCambiar={alCambiar} />);
  const comercio = await screen.findByLabelText("Categoría de BOTICA & CO");
  expect(screen.queryByText("TIENDA UNO")).toBeNull();
  fireEvent.change(comercio, { target: { value: "1" } });
  await waitFor(() => expect(alCambiar).toHaveBeenCalledTimes(1));
  fireEvent.change(comercio, { target: { value: "quitar" } });
  await waitFor(() => expect(alCambiar).toHaveBeenCalledTimes(2));
  expect(pedidos).toEqual([
    ["PUT", "/api/reglas", { texto: "BOTICA & CO", exacta: false, categoria_id: 1 }],
    ["DELETE", "/api/reglas?texto=BOTICA+%26+CO&exacta=false", null],
  ]);
});

test("para borrar hay que elegir a dónde pasan los gastos", async () => {
  render(<EditarCategoria id={2} categorias={categorias} alCambiar={alCambiar} />);
  fireEvent.click(await screen.findByText("Borrar categoría"));
  const confirmar = screen.getByText<HTMLButtonElement>("Sí, borrar");
  expect(confirmar.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText(/A dónde pasan/), { target: { value: "1" } });
  fireEvent.click(confirmar);
  await waitFor(() => expect(alCambiar).toHaveBeenCalled());
  expect(pedidos).toEqual([["DELETE", "/api/categorias/2?destino=1", null]]);
});
