import { type FormEvent, type ReactNode, useState } from "react";
import { Barra, volver } from "./Barra";

interface PropsFormulario {
  titulo: string;
  completo: boolean;
  alGuardar: () => Promise<void>;
  children: ReactNode;
}

export function Formulario({ titulo, completo, alGuardar, children }: PropsFormulario) {
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(false);

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    if (!completo || guardando) return;
    setGuardando(true);
    setError(false);
    try {
      await alGuardar();
      volver();
    } catch {
      setError(true);
      setGuardando(false);
    }
  }

  return (
    <form className="pantalla" onSubmit={(e) => void guardar(e)}>
      <Barra titulo={titulo} volver="Cancelar" />
      <main className="contenido margen">{children}</main>
      <footer className="pie">
        {error && <p role="alert" className="error">No se pudo guardar. Inténtalo otra vez.</p>}
        <button className="primario" disabled={!completo || guardando}>Guardar</button>
      </footer>
    </form>
  );
}

interface PropsCampo {
  nombre: string;
  valor: string;
  alCambiar: (valor: string) => void;
  teclado?: "numeric" | "decimal";
  largo?: number;
  vacio?: string; // qué significa dejarlo vacío
}

export function Campo({ nombre, valor, alCambiar, teclado, largo = 100, vacio }: PropsCampo) {
  return (
    <label className="campo">
      <span>{nombre}</span>
      <input
        inputMode={teclado} maxLength={largo} autoComplete="off" placeholder={vacio}
        value={valor} onChange={(e) => alCambiar(e.target.value)}
      />
    </label>
  );
}
