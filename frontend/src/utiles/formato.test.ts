import { expect, test } from "vitest";
import type { Movimiento } from "@/api";
import { base } from "@/pruebas/servidor";
import {
  cuando, diasDelMes, horaEnLima, hoyEnLima, leerMonto, monto, nombreDia, nombreMes, saludo, sumarMeses, tono,
} from "./formato";

const HOY = "2026-12-26";

test("montos en céntimos", () => {
  expect(monto(149800)).toBe("1,498.00");
  expect(monto(-5)).toBe("−0.05");
});

test("lee el monto escrito con punto o coma", () => {
  expect(["42", "42,5", " 1498.00 "].map(leerMonto)).toEqual(["42", "42.5", "1498.00"]);
  expect(["", "0", "-5", "1.234", "1,498.00", "abc"].map(leerMonto)).toEqual(Array(6).fill(null));
});

test("el día es el de Lima, no el del teléfono", () => {
  expect(hoyEnLima(new Date("2026-12-27T04:59:00Z"))).toBe("2026-12-26");
  expect(hoyEnLima(new Date("2026-12-27T05:00:00Z"))).toBe("2026-12-27");
  expect(horaEnLima(new Date("2026-12-27T18:05:00Z"))).toBe("13:05");
});

test("meses", () => {
  expect(sumarMeses("2026-12", 1)).toBe("2027-01");
  expect(sumarMeses("2027-01", -1)).toBe("2026-12");
  expect(diasDelMes("2028-02")).toBe(29);
  expect(nombreMes("2026-11", HOY)).toBe("noviembre");
  expect(nombreMes("2025-11", HOY)).toBe("noviembre de 2025");
});

test("días", () => {
  expect(nombreDia("2026-12-26", HOY)).toBe("Hoy");
  expect(nombreDia("2026-12-25", HOY)).toBe("Ayer");
  expect(nombreDia("2026-12-24", HOY)).toBe("Jueves 24");
  expect(cuando("2026-12-25T19:05:00-05:00", HOY)).toBe("ayer, 19:05");
  expect(cuando("2026-12-24T10:16:00-05:00", HOY)).toBe("24 dic, 10:16");
  expect(cuando("2026-12-24T00:00:00-05:00", HOY)).toBe("24 dic"); // sin hora conocida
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

test("el saludo depende de la hora", () => {
  expect(["04:59", "05:00", "11:59", "12:00", "18:59", "19:00"].map(saludo)).toEqual([
    "Buenas noches", "Buenos días", "Buenos días", "Buenas tardes", "Buenas tardes", "Buenas noches",
  ]);
});
