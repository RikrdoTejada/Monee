import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "@/App";
import { delMes, servidor, simularServidor } from "@/pruebas/servidor";
import { otraFrase } from "./frases";

simularServidor();

test("Inicio dice cuánto queda del presupuesto", async () => {
  servidor.resumen.limite_centimos = 10000;
  render(<App />);
  await screen.findByText("61.50");
  screen.getByText(/^39% gastado/);
  expect(screen.getByText("Ajustar presupuesto").getAttribute("href")).toBe("#limites");
  cleanup();
  servidor.resumen.limite_centimos = 3000;
  render(<App />);
  await screen.findByText("Te pasaste");
  screen.getByText("8.50");
  cleanup();
  servidor.resumen.limite_centimos = null;
  render(<App />);
  await screen.findByText("Crear presupuesto");
});

test("Inicio muestra el mayor gasto de hoy, los medios y los comercios", async () => {
  servidor.resumen.mayor_hoy = delMes({ contraparte: "CAFE" });
  servidor.resumen.medios = [
    { fuente: "bcp", tarjeta: "1234", detalle: null, centimos: 2850 },
    { fuente: "manual", tarjeta: null, detalle: "Efectivo", centimos: 1000 },
  ];
  servidor.resumen.comercios = [{ nombre: "BODEGA", compras: 6, centimos: 2000 }];
  servidor.resumen.ultimos = [delMes({ contraparte: "TIENDA DOS" })];
  render(<App />);
  await screen.findByText("CAFE");
  screen.getByText("74% de todo lo del mes");
  screen.getByText("Efectivo");
  expect(screen.getByText("BODEGA").parentElement!.textContent).toBe("6BODEGA20.00");
  expect(screen.getByText("TIENDA DOS").closest("a")!.hash).toBe("#revisar/1");
  expect(screen.getByText("Ver historial completo").getAttribute("href")).toBe("#historial");
  expect(screen.getByRole("link", { name: "Agregar gasto" }).getAttribute("href")).toBe("#agregar");
});

test("la frase nueva nunca repite la anterior", () => {
  const primera = otraFrase(undefined, 0);
  expect(otraFrase(primera, 0)).not.toBe(primera);
  expect(otraFrase(primera, 0.999)).toBeTruthy();
});

test("el botón para agregar solo está en Inicio", async () => {
  const boton = () => screen.queryByRole("link", { name: "Agregar gasto" });
  servidor.pendientes = [];
  render(<App />);
  await screen.findByText("Últimos movimientos");
  expect(boton()).not.toBeNull();
  location.hash = "#revisar";
  fireEvent(window, new HashChangeEvent("hashchange"));
  await screen.findByRole("heading", { name: "Por revisar" });
  expect(boton()).toBeNull();
});
