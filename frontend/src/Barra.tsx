import type { ReactNode } from "react";

/** Va a la pantalla anterior, o al inicio si esta se abrió directamente. */
export function volver() {
  if (history.length > 1) history.back();
  else location.replace("#inicio");
}

interface Props {
  titulo: string;
  volver: string;
  children?: ReactNode; // una acción a la derecha
}

/** Cabecera de las pantallas a las que se entra desde otra. */
export function Barra({ titulo, volver: texto, children }: Props) {
  return (
    <header className="barra">
      <button type="button" onClick={volver}>{texto}</button>
      <h1>{titulo}</h1>
      {children}
    </header>
  );
}
