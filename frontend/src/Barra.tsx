/** Cabecera de las pantallas a las que se entra desde otra. */
export function Barra({ titulo, volver }: { titulo: string; volver: string }) {
  // Si se abrió directamente no hay a dónde volver, así que va al inicio.
  const alVolver = () => (history.length > 1 ? history.back() : location.replace("#inicio"));
  return (
    <header className="barra">
      <button type="button" onClick={alVolver}>{volver}</button>
      <h1>{titulo}</h1>
    </header>
  );
}
