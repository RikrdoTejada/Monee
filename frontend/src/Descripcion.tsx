import { type FormEvent, useState } from "react";

export const LARGO_DESCRIPCION = 200;

interface Props {
  texto: string;
  guardando: boolean;
  alGuardar: (texto: string) => void;
}

/** Campo que se guarda por separado. El botón aparece cuando hay cambios. */
export function Descripcion({ texto, guardando, alGuardar }: Props) {
  const [valor, setValor] = useState(texto);
  const cambio = valor.trim() !== texto;

  function guardar(evento: FormEvent) {
    evento.preventDefault();
    if (cambio && !guardando) alGuardar(valor.trim());
  }

  return (
    <form className="campo" onSubmit={guardar}>
      <label htmlFor="descripcion">Descripción</label>
      <input
        id="descripcion" maxLength={LARGO_DESCRIPCION} placeholder="Agregar" autoComplete="off"
        value={valor} onChange={(e) => setValor(e.target.value)}
      />
      {cambio && <button className="enlace" disabled={guardando}>Guardar</button>}
    </form>
  );
}
