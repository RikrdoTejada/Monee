import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "@/App";
import { servidor, simularServidor } from "@/pruebas/servidor";

simularServidor();

test("sin conexión se puede reintentar", async () => {
  servidor.falla = true;
  render(<App />);
  const reintentar = await screen.findByRole("button", { name: "Reintentar" });
  servidor.falla = false;
  fireEvent.click(reintentar);
  await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch(/^Buen.*, Ana$/));
});
