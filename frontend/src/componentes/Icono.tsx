const TRAZOS = {
  inicio: "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
  bandeja: "M4 13l3-8h10l3 8v6H4zM4 13h5l1 3h4l1-3h5",
  agregar: "M12 5v14M5 12h14",
  tarjeta: "M5.5 5h13A2.5 2.5 0 0 1 21 7.5v9a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 16.5v-9A2.5 2.5 0 0 1 5.5 5zM3 10h18M7 15h4",
  tendencias: "M4 20h16M7 16v-3M12 16V9M17 16V5",
  comercio: "M5 9v11h14V9M3 9l2-5h14l2 5z",
  persona: "M8 8a4 4 0 1 0 8 0a4 4 0 1 0-8 0M4 20c1-4 4-6 8-6s7 2 8 6",
  duplicado: "M8 10a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2zM4 16V4h12",
  anterior: "M15 5l-7 7 7 7",
  siguiente: "M9 5l7 7-7 7",
  cerrar: "M6 6l12 12M18 6L6 18",
};

export type NombreIcono = keyof typeof TRAZOS;

export function Icono({ nombre }: { nombre: NombreIcono }) {
  return (
    <svg
      aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
    >
      <path d={TRAZOS[nombre]} />
    </svg>
  );
}
