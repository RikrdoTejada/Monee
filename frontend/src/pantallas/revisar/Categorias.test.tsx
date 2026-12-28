import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Categorias } from "./Categorias";

const categorias = Array.from({ length: 8 }, (_, i) => ({ id: i + 1, nombre: `Categoría ${i + 1}` }));

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
  // Dos botones por fila.
  vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockImplementation(function (this: HTMLElement) {
    return Math.floor([...this.parentElement!.children].indexOf(this) / 2) * 52;
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

test("lo que no cabe en tres filas va al menú", () => {
  const alElegir = vi.fn();
  render(<Categorias categorias={categorias} elegida={null} alElegir={alElegir} />);
  const menu = screen.getByLabelText<HTMLSelectElement>("Otras categorías");
  expect([...menu.options].map((o) => o.text)).toEqual(["Otras categorías", "Categoría 7", "Categoría 8"]);
  fireEvent.change(menu, { target: { value: "8" } });
  expect(alElegir).toHaveBeenCalledWith(8);
});

test("el menú muestra la elegida si es una de las suyas", () => {
  render(<Categorias categorias={categorias} elegida={7} alElegir={() => {}} />);
  expect(screen.getByLabelText<HTMLSelectElement>("Otras categorías").value).toBe("7");
});

test("sin categorías de más no hay menú", () => {
  render(<Categorias categorias={categorias.slice(0, 6)} elegida={null} alElegir={() => {}} />);
  expect(screen.queryByLabelText("Otras categorías")).toBeNull();
});
