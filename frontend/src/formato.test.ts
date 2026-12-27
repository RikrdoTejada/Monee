import { expect, test } from "vitest";
import {
  cuando, diasDelMes, horaEnLima, hoyEnLima, leerMonto, monto, nombreDia, nombreMes, sumarMeses,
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
