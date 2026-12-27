import { type FormEvent, useId, useState } from "react";

interface Props {
  nombre: string;
  texto: string;
  largo: number;
  vacio: string; // lo que se lee cuando no hay nada escrito
  guardando: boolean;
  alGuardar: (texto: string) => void;
  obligatorio?: boolean;
  boton?: string;
}

/** Campo que se guarda por separado. El botón aparece cuando hay cambios. */
export function CampoGuardable({
  nombre, texto, largo, vacio, guardando, alGuardar, obligatorio = false, boton = "Guardar",
}: Props) {
  const id = useId();
  const [valor, setValor] = useState(texto);
  const escrito = valor.trim();
  const listo = escrito !== texto && (escrito !== "" || !obligatorio);

  function guardar(evento: FormEvent) {
    evento.preventDefault();
    if (listo && !guardando) alGuardar(escrito);
  }

  return (
    <form className="campo" onSubmit={guardar}>
      <label htmlFor={id}>{nombre}</label>
      <input
        id={id} maxLength={largo} placeholder={vacio} autoComplete="off"
        value={valor} onChange={(e) => setValor(e.target.value)}
      />
      {listo && <button className="enlace" disabled={guardando}>{boton}</button>}
    </form>
  );
}
