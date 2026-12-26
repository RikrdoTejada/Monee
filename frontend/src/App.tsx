import { useEffect, useState } from "react";
import { api } from "./api";
import { Aviso } from "./Aviso";
import { Inicio } from "./Inicio";
import { Navegacion } from "./Navegacion";
import { PorRevisar } from "./PorRevisar";
import { usarDatos } from "./usarDatos";

/** La pantalla vive en la dirección (#inicio, #revisar, #revisar/12) para que "atrás" funcione. */
function usarRuta(): string[] {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const alCambiar = () => setHash(location.hash);
    addEventListener("hashchange", alCambiar);
    return () => removeEventListener("hashchange", alCambiar);
  }, []);
  return hash.slice(1).split("/");
}

export function App() {
  const [pantalla, id] = usarRuta();
  const categorias = usarDatos("categorias", api.categorias);
  const pendientes = usarDatos("pendientes", api.porRevisar);
  const cantidad = pendientes.valor?.length ?? 0;

  if (!categorias.valor || !pendientes.valor) {
    const error = categorias.error || pendientes.error;
    const reintentar = () => void Promise.all([categorias.recargar(), pendientes.recargar()]);
    return <Aviso error={error} alReintentar={reintentar} />;
  }
  if (pantalla === "revisar") {
    return (
      <PorRevisar
        categorias={categorias.valor}
        pendientes={pendientes.valor}
        abierto={id ? Number(id) : null}
        alCambiar={pendientes.recargar}
        navegacion={<Navegacion actual="revisar" pendientes={cantidad} />}
      />
    );
  }
  return (
    <Inicio
      categorias={categorias.valor}
      navegacion={<Navegacion actual="inicio" pendientes={cantidad} />}
    />
  );
}
