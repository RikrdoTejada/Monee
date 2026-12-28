import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "@/App";
import { servidor, simularServidor } from "@/pruebas/servidor";

simularServidor();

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
  expect(servidor.guardados).toEqual([["/api/movimientos/1/categoria", { categoria_id: 1 }]]);
  expect(segunda.getByRole("button", { name: "Restaurantes" }).ariaPressed).toBe("true");
  segunda.getByText("La última vez elegiste Restaurantes.");

  await waitFor(() => expect(guardar).toHaveProperty("disabled", false));
  fireEvent.click(screen.getByRole("button", { name: "No cuenta" }));
  await screen.findByText("Todo está clasificado.");
  expect(servidor.guardados[1]).toEqual(["/api/movimientos/2/categoria", { categoria_id: null }]);
});

test("al guardar la última tarjeta se vuelve a la anterior", async () => {
  location.hash = "#revisar/2";
  render(<App />);
  await tarjeta("Ana Eje*");
  screen.getByText("2 de 2");
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await tarjeta("TIENDA UNO");
  expect(servidor.guardados).toEqual([["/api/movimientos/2/categoria", { categoria_id: 2 }]]);
  screen.getByText("1 de 1");
});

test("si no se pudo guardar, avisa y conserva lo elegido", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  const ficha = await tarjeta("TIENDA UNO");
  fireEvent.click(ficha.getByRole("button", { name: "Compras" }));
  servidor.falla = true;
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await screen.findByText("No se pudo guardar. Inténtalo otra vez.");
  expect(ficha.getByRole("button", { name: "Compras" }).ariaPressed).toBe("true");
});

test("la descripción se guarda antes de clasificar", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  const ficha = await tarjeta("TIENDA UNO");
  fireEvent.click(ficha.getByRole("button", { name: "Compras" }));
  fireEvent.change(ficha.getByLabelText("Descripción"), { target: { value: "regalo " } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await tarjeta("Ana Eje*");
  expect(servidor.guardados).toEqual([
    ["/api/movimientos/1/descripcion", { texto: "regalo" }],
    ["/api/movimientos/1/categoria", { categoria_id: 1 }],
  ]);
});

test("muestra los datos del gasto y guarda las cuotas", async () => {
  location.hash = "#revisar/1";
  render(<App />);
  const ficha = await tarjeta("TIENDA UNO");
  ficha.getByText("25 dic, 19:05", { exact: false });
  ficha.getByText("BCP ····1234");
  ficha.getByText("555001");
  fireEvent.click(ficha.getByRole("button", { name: "Compras" }));
  fireEvent.change(ficha.getByLabelText("Cuotas"), { target: { value: "3" } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar y seguir" }));
  await tarjeta("Ana Eje*");
  expect(servidor.guardados).toEqual([
    ["/api/movimientos/1/cuotas", { numero: 3 }],
    ["/api/movimientos/1/categoria", { categoria_id: 1 }],
  ]);
});
