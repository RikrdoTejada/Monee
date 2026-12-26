/** Lo que se ve mientras cargan los datos, o si no se pudo conectar. */
export function Aviso({ error, alReintentar }: { error: boolean; alReintentar: () => void }) {
  if (!error) return <p className="aviso" role="status">Cargando…</p>;
  return (
    <div className="aviso" role="alert">
      <p>No se pudo conectar con Monee.</p>
      <button className="secundario" onClick={alReintentar}>Reintentar</button>
    </div>
  );
}
