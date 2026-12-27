import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Movimiento, MovimientoDelMes, Pendiente, Resumen } from "./api";
import { App } from "./App";
import { acumulado } from "./GraficoDelMes";
import { saludo, tono } from "./formato";
import { otraFrase } from "./frases";
import { agrupar } from "./Historial";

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
let resumen: Resumen;
let guardados: [string, unknown][];

beforeEach(() => {
  falla = false;
  detalle = base;
  resumen = {
    nombre: "Ana", total_centimos: 3850, limite_centimos: null, promedio_dia_centimos: 154,
    dias: Array.from({ length: 7 }, (_, i) => ({ fecha: `2026-12-${19 + i}`, centimos: i * 100 })),
    mayor_hoy: null, medios: [], comercios: [], ultimos: [],
  };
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
    if (ruta.endsWith("/resumen")) return Response.json(resumen);
    if (ruta.endsWith("/movimientos/1")) return Response.json(detalle);
    const mes = ruta.slice(-7);
    return Response.json({ mes, total_centimos: 3850, limite_centimos: null, movimientos: [delMes({})] });
  });
  location.hash = "";
  // jsdom no lo incluye. En los navegadores nuevos devuelve una promesa.
  Element.prototype.scrollIntoView = (async () => {}) as () => void;
});
afterEach(cleanup);

/** Los controles de una tarjeta de Por revisar. Espera a que sea la que está a la vista. */
async function tarjeta(nombre: string) {
  const ficha = await screen.findByRole("article", { name: nombre });
  await waitFor(() => expect(ficha.closest("li")!.hasAttribute("inert")).toBe(false));
  return within(ficha);
}

test("clasificar un gasto pasa al siguiente, con su sugerencia", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  const primera = await tarjeta("TIENDA UNO");
  const guardar = screen.getByRole("button", { name: "Guardar y seguir" });
  expect(guardar).toHaveProperty("disabled", true); // falta elegir
  fireEvent.click(primera.getByRole("button", { name: "Compras" }));
  fireEvent.click(guardar);

  const segunda = await tarjeta("Ana Eje*");
  expect(guardados).toEqual([["/api/movimientos/1/categoria", { categoria_id: 1 }]]);
  expect(segunda.getByRole("button", { name: "Restaurantes" }).ariaPressed).toBe("true");
  segunda.getByText("La última vez elegiste Restaurantes.");

  await waitFor(() => expect(guardar).toHaveProperty("disabled", false));
  fireEvent.click(screen.getByRole("button", { name: "No cuenta" }));
  await screen.findByText("Todo está clasificado.");
  expect(guardados[1]).toEqual(["/api/movimientos/2/categoria", { categoria_id: null }]);
});

test("al guardar la última tarjeta se vuelve a la anterior", async () => {
  location.hash = "#revisar/2";
  render(<App />);
  await tarjeta("Ana Eje*");
  screen.getByText("2 de 2");
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await tarjeta("TIENDA UNO");
  expect(guardados).toEqual([["/api/movimientos/2/categoria", { categoria_id: 2 }]]);
  screen.getByText("1 de 1");
});

test("si no se pudo guardar, avisa y conserva lo elegido", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  const ficha = await tarjeta("TIENDA UNO");
  fireEvent.click(ficha.getByRole("button", { name: "Compras" }));
  falla = true;
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await screen.findByText("No se pudo guardar. Inténtalo otra vez.");
  expect(ficha.getByRole("button", { name: "Compras" }).ariaPressed).toBe("true");
});

test("sin conexión se puede reintentar", async () => {
  falla = true;
  render(<App />);
  const reintentar = await screen.findByRole("button", { name: "Reintentar" });
  falla = false;
  fireEvent.click(reintentar);
  await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch(/^Buen.*, Ana$/));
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
  await waitFor(() => expect(location.hash).toBe("#historial/2026-11"));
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
  const ficha = await tarjeta("TIENDA UNO");
  fireEvent.click(ficha.getByRole("button", { name: "Compras" }));
  fireEvent.change(ficha.getByLabelText("Descripción"), { target: { value: "regalo " } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await tarjeta("Ana Eje*");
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
  resumen.limite_centimos = 10000;
  render(<App />);
  await screen.findByText("61.50");
  screen.getByText(/^39% gastado/);
  expect(screen.getByText("Ajustar presupuesto").getAttribute("href")).toBe("#limites");
  cleanup();
  resumen.limite_centimos = 3000;
  render(<App />);
  await screen.findByText("Te pasaste");
  screen.getByText("8.50");
  cleanup();
  resumen.limite_centimos = null;
  render(<App />);
  await screen.findByText("Crear presupuesto");
});

test("Inicio muestra el mayor gasto de hoy, los medios y los comercios", async () => {
  resumen.mayor_hoy = delMes({ contraparte: "CAFE" });
  resumen.medios = [
    { fuente: "bcp", tarjeta: "1234", detalle: null, centimos: 2850 },
    { fuente: "manual", tarjeta: null, detalle: "Efectivo", centimos: 1000 },
  ];
  resumen.comercios = [{ nombre: "BODEGA", compras: 6, centimos: 2000 }];
  resumen.ultimos = [delMes({ contraparte: "TIENDA DOS" })];
  render(<App />);
  await screen.findByText("CAFE");
  screen.getByText("74% de todo lo del mes");
  screen.getByText("Efectivo");
  expect(screen.getByText("BODEGA").parentElement!.textContent).toBe("6BODEGA20.00");
  expect(screen.getByText("TIENDA DOS").closest("a")!.hash).toBe("#revisar/1");
  expect(screen.getByText("Ver historial completo").getAttribute("href")).toBe("#historial");
  expect(screen.getByRole("link", { name: "Agregar gasto" }).getAttribute("href")).toBe("#agregar");
});

test("el saludo depende de la hora", () => {
  expect(["04:59", "05:00", "11:59", "12:00", "18:59", "19:00"].map(saludo)).toEqual([
    "Buenas noches", "Buenos días", "Buenos días", "Buenas tardes", "Buenas tardes", "Buenas noches",
  ]);
});

test("la frase nueva nunca repite la anterior", () => {
  const primera = otraFrase(undefined, 0);
  expect(otraFrase(primera, 0)).not.toBe(primera);
  expect(otraFrase(primera, 0.999)).toBeTruthy();
});
