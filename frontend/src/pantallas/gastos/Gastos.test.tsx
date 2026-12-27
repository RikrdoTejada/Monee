import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "@/App";
import { base, servidor, simularServidor } from "@/pruebas/servidor";

simularServidor();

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
  expect(servidor.guardados).toEqual([["/api/movimientos", {
    monto: "42.5", moneda: "PEN", fecha: "2026-11-30T11:40", contraparte: "FARMACIA",
    medio: "BBVA", categoria_id: 1, descripcion: "",
  }]]);
});

test("en el servidor.detalle se cambian las cuotas y la categoría", async () => {
  location.hash = "#gasto/1";
  render(<App />);
  const cuotas = await screen.findByLabelText<HTMLSelectElement>("Cuotas");
  fireEvent.change(cuotas, { target: { value: "4" } });
  await waitFor(() => expect(cuotas.disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "Restaurantes" }));
  await waitFor(() => expect(servidor.guardados).toEqual([
    ["/api/movimientos/1/cuotas", { numero: 4 }],
    ["/api/movimientos/1/categoria", { categoria_id: 2 }],
  ]));
});

test("solo lo escrito a mano se puede editar", async () => {
  location.hash = "#gasto/1";
  render(<App />);
  await screen.findByLabelText("Descripción");
  expect(screen.queryByText("Editar datos")).toBeNull();
  cleanup();

  servidor.detalle = { ...base, fuente: "manual", detalle: "Efectivo", categoria_id: 2, editable: true };
  location.hash = "#editar/1";
  render(<App />);
  const monto = await screen.findByLabelText<HTMLInputElement>("Monto");
  expect(monto.value).toBe("38.50");
  fireEvent.change(monto, { target: { value: "35.80" } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar cambios" }));
  await waitFor(() => expect(servidor.guardados).toEqual([["/api/movimientos/1", {
    monto: "35.80", moneda: "PEN", fecha: "2026-12-25T19:05", contraparte: "TIENDA UNO",
    medio: "Efectivo", categoria_id: 2, descripcion: "",
  }]]));
});

test("borrar pide confirmación", async () => {
  servidor.detalle = { ...base, fuente: "manual", editable: true };
  location.hash = "#gasto/1";
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Borrar" }));
  expect(servidor.guardados).toEqual([]);
  fireEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));
  await waitFor(() => expect(servidor.guardados).toEqual([["/api/movimientos/1", null]]));
});
