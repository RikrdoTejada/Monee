import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Cobro, Tarjeta } from "./api";
import { EditarTarjeta, PagarTarjeta } from "./EditarTarjeta";
import { Tarjetas } from "./Tarjetas";

const cobro = (cambios: Partial<Cobro>): Cobro => ({
  cierre: "2026-12-20", vence: "2099-01-05", centimos_pen: 21400, centimos_usd: 0,
  estimado: true, pagado: false, ...cambios,
});
const bcp: Tarjeta = {
  emisor: "bcp", nombre: "Clásica", ultimos4: "1234", linea_centimos: 300000, dia_cierre: 20,
  dia_pago: 5, deuda_centimos: 64000, disponible_centimos: 236000, ultimo: cobro({}),
  en_curso: cobro({ cierre: "2099-01-20", centimos_pen: 18600 }), compras_sin_convertir: 0,
};

let tarjetas: Tarjeta[];
let guardados: [string, unknown][];

beforeEach(() => {
  tarjetas = [bcp];
  guardados = [];
  vi.stubGlobal("fetch", async (ruta: string, opciones?: RequestInit) => {
    if (opciones?.method) {
      guardados.push([`${opciones.method} ${ruta}`, JSON.parse(opciones.body as string)]);
      return new Response(null, { status: 204 });
    }
    if (ruta === "/api/tarjetas") return Response.json(tarjetas);
    return Response.json({ mes: ruta.slice(-7), total_centimos: 0, movimientos: [] });
  });
});
afterEach(cleanup);

test("suma lo que falta pagar, con los dólares aparte", async () => {
  tarjetas = [bcp, {
    ...bcp, emisor: "io", nombre: "iO", ultimos4: null,
    ultimo: cobro({ centimos_pen: 38120, centimos_usd: 200, estimado: false }),
  }];
  const { container } = render(<Tarjetas navegacion={null} />);
  const io = within(await screen.findByRole("region", { name: "iO" }));
  expect(container.querySelector(".total")!.textContent).toBe("595.20 + US$ 2.00");
  io.getByText("Según tu estado de cuenta");
  expect(io.queryByText("Registrar un pago")).toBeNull(); // sus pagos llegan por correo
  cleanup();

  tarjetas = [{ ...bcp, ultimo: cobro({ pagado: true }) }];
  const pagada = render(<Tarjetas navegacion={null} />);
  await screen.findByText("Pagado");
  expect(pagada.container.querySelector(".total")!.textContent).toBe("0.00");
  screen.getByText("Configurar tarjeta iO");
});

test("avisa si la fecha de pago ya pasó", async () => {
  tarjetas = [{ ...bcp, ultimo: cobro({ vence: "2020-01-05" }) }];
  render(<Tarjetas navegacion={null} />);
  await screen.findByText("Venció el 5 ene");
});

test("configura una tarjeta nueva", async () => {
  tarjetas = [];
  render(<EditarTarjeta emisor="bcp" />);
  const guardar = await screen.findByRole("button", { name: "Guardar" });
  const escribir = (campo: string, value: string) =>
    fireEvent.change(screen.getByLabelText(campo), { target: { value } });
  escribir("Línea S/", "3000");
  escribir("Cierra el día", "20");
  escribir("Vence el día", "32");
  escribir("Hoy debes S/", "0");
  escribir("Termina en", "1234");
  expect(guardar).toHaveProperty("disabled", true); // no hay día 32
  escribir("Vence el día", "5");
  fireEvent.click(guardar);
  await waitFor(() => expect(guardados).toEqual([["PUT /api/tarjetas/bcp", {
    nombre: "BCP Clásica", ultimos4: "1234", linea_centimos: 300000, dia_cierre: 20, dia_pago: 5,
    deuda_centimos: 0,
  }]]));
});

test("registra un pago", async () => {
  render(<PagarTarjeta emisor="bcp" />);
  fireEvent.change(screen.getByLabelText("Monto S/"), { target: { value: "214,5" } });
  fireEvent.change(screen.getByLabelText("Fecha"), { target: { value: "2026-12-26" } });
  fireEvent.change(screen.getByLabelText("Hora"), { target: { value: "10:00" } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
  await waitFor(() => expect(guardados).toEqual([
    ["POST /api/tarjetas/bcp/pagos", { monto: "214.5", moneda: "PEN", fecha: "2026-12-26T10:00" }],
  ]));
});
