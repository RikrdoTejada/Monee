import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Movimiento, MovimientoDelMes, Pendiente } from "./api";
import { App } from "./App";
import { acumulado } from "./GraficoDelMes";
import { tono } from "./formato";
import { agrupar } from "./Inicio";

const base: Movimiento = {
  id: 1, tipo: "gasto", centimos: 3850, moneda: "PEN", centimos_pen: 3850,
  fecha: "2026-12-25T19:05:00-05:00", contraparte: "TIENDA UNO", fuente: "bcp", operacion: "555001", tarjeta: "1234",
  detalle: null, estado: "por_revisar", categoria_id: null, posible_duplicado_de: null, cuotas: 1,
  descripcion: null, editable: false,
};
const delMes = (cambios: Partial<MovimientoDelMes>): MovimientoDelMes => ({
  ...base, cuota: 1, centimos_mes: 3850, suma_centimos: 3850, ...cambios,
});

let pendientes: Pendiente[];
let falla: boolean;
let detalle: Movimiento;
let limite: number | null;
let guardados: [string, unknown][];

beforeEach(() => {
  falla = false;
  detalle = base;
  limite = null;
  guardados = [];
  pendientes = [
    { movimiento: base, sugerencia_id: null, motivo: "comercio" },
    {
      movimiento: { ...base, id: 2, contraparte: "Ana Eje*" }, sugerencia_id: 2, motivo: "persona",
    },
  ];
  vi.stubGlobal("fetch", async (ruta: string, opciones?: RequestInit) => {
    if (falla) return new Response("", { status: 500 });
    if (opciones?.method === "POST") {
      guardados.push([ruta, JSON.parse(opciones.body as string)]);
      return Response.json(base, { status: 201 });
    }
    if (ruta.endsWith("/cuotas") || opciones?.method === "DELETE") {
      guardados.push([ruta, JSON.parse((opciones!.body as string) ?? null)]);
      return new Response(null, { status: 204 });
    }
    if (ruta.endsWith("/descripcion")) {
      guardados.push([ruta, JSON.parse(opciones!.body as string)]);
      return Response.json(base);
    }
    if (opciones?.method === "PUT") {
      guardados.push([ruta, JSON.parse(opciones.body as string)]);
      pendientes = pendientes.filter((p) => !ruta.includes(`/${p.movimiento.id}/`));
      return Response.json(base);
    }
    if (ruta.endsWith("/categorias")) {
      return Response.json([{ id: 1, nombre: "Compras" }, { id: 2, nombre: "Restaurantes" }]);
    }
    if (ruta.endsWith("/por-revisar")) return Response.json(pendientes);
    if (ruta.endsWith("/movimientos/1")) return Response.json(detalle);
    const mes = ruta.slice(-7);
    return Response.json({ mes, total_centimos: 3850, limite_centimos: limite, movimientos: [delMes({})] });
  });
  location.hash = "";
  // jsdom no lo incluye. En los navegadores nuevos devuelve una promesa.
  Element.prototype.scrollIntoView = (async () => {}) as () => void;
});
afterEach(cleanup);

test("clasificar un gasto pasa al siguiente, con su sugerencia", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  const guardar = await screen.findByRole("button", { name: "Guardar y seguir" });
  expect(guardar).toHaveProperty("disabled", true); // falta elegir
  fireEvent.click(screen.getByRole("button", { name: "Compras" }));
  fireEvent.click(guardar);

  await screen.findByRole("heading", { name: "Ana Eje*" });
  expect(guardados).toEqual([["/api/movimientos/1/categoria", { categoria_id: 1 }]]);
  expect(screen.getByRole("button", { name: "Restaurantes" }).ariaPressed).toBe("true");

  fireEvent.click(screen.getByRole("button", { name: "No cuenta" }));
  await screen.findByText("Todo está clasificado.");
  expect(guardados[1]).toEqual(["/api/movimientos/2/categoria", { categoria_id: null }]);
});

test("si no se pudo guardar, avisa y conserva lo elegido", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Compras" }));
  falla = true;
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await screen.findByText("No se pudo guardar. Inténtalo otra vez.");
  expect(screen.getByRole("button", { name: "Compras" }).ariaPressed).toBe("true");
});

test("sin conexión se puede reintentar", async () => {
  falla = true;
  render(<App />);
  const reintentar = await screen.findByRole("button", { name: "Reintentar" });
  falla = false;
  fireEvent.click(reintentar);
  await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch("Gastado"));
});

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

test("agrega un gasto a mano y vuelve a su mes", async () => {
  location.hash = "#agregar";
  render(<App />);
  const guardar = await screen.findByRole("button", { name: "Guardar gasto" });
  const escribir = (campo: string, value: string) =>
    fireEvent.change(screen.getByLabelText(campo), { target: { value } });
  escribir("Monto", "42,5");
  escribir("Dónde", " FARMACIA ");
  escribir("Fecha", "2026-11-30");
  escribir("Hora", "11:40");
  expect(guardar).toHaveProperty("disabled", true); // falta la categoría
  fireEvent.click(screen.getByRole("button", { name: "Compras" }));
  fireEvent.click(guardar);
  await waitFor(() => expect(location.hash).toBe("#inicio/2026-11"));
  expect(guardados).toEqual([["/api/movimientos", {
    monto: "42.5", moneda: "PEN", fecha: "2026-11-30T11:40", contraparte: "FARMACIA",
    medio: "BBVA", categoria_id: 1, descripcion: "",
  }]]);
});

test("en el detalle se cambian las cuotas y la categoría", async () => {
  location.hash = "#gasto/1";
  render(<App />);
  const cuotas = await screen.findByLabelText<HTMLSelectElement>("Cuotas");
  fireEvent.change(cuotas, { target: { value: "4" } });
  await waitFor(() => expect(cuotas.disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "Restaurantes" }));
  await waitFor(() => expect(guardados).toEqual([
    ["/api/movimientos/1/cuotas", { numero: 4 }],
    ["/api/movimientos/1/categoria", { categoria_id: 2 }],
  ]));
});

test("la descripción se guarda antes de clasificar", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Compras" }));
  fireEvent.change(screen.getByLabelText("Descripción"), { target: { value: "regalo " } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await screen.findByRole("heading", { name: "Ana Eje*" });
  expect(guardados).toEqual([
    ["/api/movimientos/1/descripcion", { texto: "regalo" }],
    ["/api/movimientos/1/categoria", { categoria_id: 1 }],
  ]);
});

test("solo lo escrito a mano se puede editar", async () => {
  location.hash = "#gasto/1";
  render(<App />);
  await screen.findByLabelText("Descripción");
  expect(screen.queryByText("Editar datos")).toBeNull();
  cleanup();

  detalle = { ...base, fuente: "manual", detalle: "Efectivo", categoria_id: 2, editable: true };
  location.hash = "#editar/1";
  render(<App />);
  const monto = await screen.findByLabelText<HTMLInputElement>("Monto");
  expect(monto.value).toBe("38.50");
  fireEvent.change(monto, { target: { value: "35.80" } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar cambios" }));
  await waitFor(() => expect(guardados).toEqual([["/api/movimientos/1", {
    monto: "35.80", moneda: "PEN", fecha: "2026-12-25T19:05", contraparte: "TIENDA UNO",
    medio: "Efectivo", categoria_id: 2, descripcion: "",
  }]]));
});

test("borrar pide confirmación", async () => {
  detalle = { ...base, fuente: "manual", editable: true };
  location.hash = "#gasto/1";
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Borrar" }));
  expect(guardados).toEqual([]);
  fireEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));
  await waitFor(() => expect(guardados).toEqual([["/api/movimientos/1", null]]));
});

test("el color del monto depende de si entra, sale o no cuenta", () => {
  const colores = ([
    { tipo: "ingreso", estado: "no_cuenta" },
    { estado: "por_revisar" },
    { estado: "clasificado" },
    { estado: "no_cuenta" },
    { tipo: "devolucion", estado: "clasificado" },
  ] as Partial<Movimiento>[]).map((cambios) => tono({ ...base, ...cambios }));
  expect(colores).toEqual(["entra", "sale", "sale", "apagado", "entra"]);
});

test("Inicio dice cuánto queda del presupuesto", async () => {
  limite = 10000;
  render(<App />);
  await screen.findByText("Quedan 61.50 de 100.00");
  cleanup();
  limite = 3000;
  render(<App />);
  await screen.findByText("Te pasaste 8.50 de 30.00");
});
