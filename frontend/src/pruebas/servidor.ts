import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";
import type { Movimiento, MovimientoDelMes, Pendiente, Presupuesto, Resumen } from "@/api";

export const base: Movimiento = {
  id: 1, tipo: "gasto", centimos: 3850, moneda: "PEN", centimos_pen: 3850,
  fecha: "2026-12-25T19:05:00-05:00", contraparte: "TIENDA UNO", fuente: "bcp", operacion: "555001", tarjeta: "1234",
  detalle: null, estado: "por_revisar", categoria_id: null, posible_duplicado_de: null, cuotas: 1,
  descripcion: null, editable: false,
};
export const delMes = (cambios: Partial<MovimientoDelMes>): MovimientoDelMes => ({
  ...base, cuota: 1, centimos_mes: 3850, suma_centimos: 3850, ...cambios,
});

interface Servidor {
  pendientes: Pendiente[];
  falla: boolean;
  detalle: Movimiento;
  resumen: Resumen;
  presupuesto: Presupuesto;
  guardados: [ruta: string, cuerpo: unknown][];
}

/** Lo que responde la API en cada prueba, y lo que recibió. */
export const servidor = {} as Servidor;

/** Llamar una vez por archivo de pruebas que muestre la app completa. */
export function simularServidor() {
  beforeEach(() => {
    servidor.falla = false;
    servidor.detalle = base;
    servidor.resumen = {
      nombre: "Ana", total_centimos: 3850, limite_centimos: null, promedio_dia_centimos: 154,
      dias: Array.from({ length: 7 }, (_, i) => ({ fecha: `2026-12-${19 + i}`, centimos: i * 100 })),
      mayor_hoy: null, medios: [], comercios: [], ultimos: [],
      ultimo_reporte_yape: null,
    };
    servidor.presupuesto = {
      mes: "2026-12", gastado_centimos: 3850, limite_centimos: null, por_revisar_centimos: 0,
      categorias: [],
    };
    servidor.guardados = [];
    servidor.pendientes = [
      { movimiento: base, sugerencia_id: null, motivo: "comercio" },
      {
        movimiento: { ...base, id: 2, contraparte: "Ana Eje*" }, sugerencia_id: 2, motivo: "persona",
      },
    ];
    vi.stubGlobal("fetch", async (ruta: string, opciones?: RequestInit) => {
      if (servidor.falla) return new Response("", { status: 500 });
      if (opciones?.method === "POST") {
        servidor.guardados.push([ruta, JSON.parse(opciones.body as string)]);
        return Response.json(base, { status: 201 });
      }
      if (ruta.endsWith("/cuotas") || opciones?.method === "DELETE") {
        servidor.guardados.push([ruta, JSON.parse((opciones!.body as string) ?? null)]);
        return new Response(null, { status: 204 });
      }
      if (ruta.endsWith("/descripcion")) {
        servidor.guardados.push([ruta, JSON.parse(opciones!.body as string)]);
        return Response.json(base);
      }
      if (opciones?.method === "PUT") {
        servidor.guardados.push([ruta, JSON.parse(opciones.body as string)]);
        servidor.pendientes = servidor.pendientes.filter((p) => !ruta.includes(`/${p.movimiento.id}/`));
        return Response.json(base);
      }
      if (ruta.endsWith("/categorias")) {
        return Response.json([{ id: 1, nombre: "Compras" }, { id: 2, nombre: "Restaurantes" }]);
      }
      if (ruta.endsWith("/por-revisar")) return Response.json(servidor.pendientes);
      if (ruta.endsWith("/resumen")) return Response.json(servidor.resumen);
      if (ruta.includes("/presupuesto")) return Response.json(servidor.presupuesto);
      if (ruta.endsWith("/movimientos/1")) return Response.json(servidor.detalle);
      const mes = ruta.slice(-7);
      return Response.json({ mes, total_centimos: 3850, limite_centimos: null, movimientos: [delMes({})] });
    });
    location.hash = "";
    // jsdom no mide elementos ni incluye estos dos.
    vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
    // En los navegadores nuevos devuelve una promesa.
    Element.prototype.scrollIntoView = (async () => {}) as () => void;
  });
  afterEach(cleanup);
}
