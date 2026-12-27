import { useEffect, useState } from "react";
import { api, type Emisor } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Navegacion } from "@/componentes/Navegacion";
import { EditarCategoria, ListaCategorias } from "@/pantallas/categorias/Categorias";
import { Agregar, Editar } from "@/pantallas/gastos/Agregar";
import { Gasto } from "@/pantallas/gastos/Gasto";
import { Historial } from "@/pantallas/historial/Historial";
import { Inicio } from "@/pantallas/inicio/Inicio";
import { EditarPresupuesto, Presupuesto } from "@/pantallas/presupuesto/Presupuesto";
import { PorRevisar } from "@/pantallas/revisar/PorRevisar";
import { EditarTarjeta, PagarTarjeta } from "@/pantallas/tarjetas/EditarTarjeta";
import { Tarjetas } from "@/pantallas/tarjetas/Tarjetas";
import { Tendencias } from "@/pantallas/tendencias/Tendencias";
import { hoyEnLima } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";

/** La pantalla vive en la dirección (#historial/2026-12, #revisar/12) para que "atrás" funcione. */
function usarRuta(): string[] {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const alCambiar = () => setHash(location.hash);
    addEventListener("hashchange", alCambiar);
    return () => removeEventListener("hashchange", alCambiar);
  }, []);
  return hash.slice(1).split("/");
}

const esEmisor = (texto?: string): texto is Emisor => texto === "bcp" || texto === "io";

export function App() {
  const [pantalla, parte] = usarRuta();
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
        abierto={parte ? Number(parte) : null}
        alCambiar={pendientes.recargar}
        navegacion={<Navegacion actual="revisar" pendientes={cantidad} />}
      />
    );
  }
  if (pantalla === "historial") {
    return <Historial mes={parte || hoyEnLima().slice(0, 7)} categorias={categorias.valor} />;
  }
  if (pantalla === "presupuesto") {
    return (
      <Presupuesto mes={parte || hoyEnLima().slice(0, 7)} categorias={categorias.valor} />
    );
  }
  if (pantalla === "categorias") {
    return <ListaCategorias categorias={categorias.valor} alCambiar={categorias.recargar} />;
  }
  if (pantalla === "categoria" && parte) {
    return (
      <EditarCategoria
        key={parte}
        id={Number(parte)}
        categorias={categorias.valor}
        alCambiar={() => Promise.all([categorias.recargar(), pendientes.recargar()])}
      />
    );
  }
  if (pantalla === "limites") return <EditarPresupuesto categorias={categorias.valor} />;
  if (pantalla === "agregar") return <Agregar categorias={categorias.valor} />;
  if (pantalla === "tarjetas") {
    return <Tarjetas navegacion={<Navegacion actual="tarjetas" pendientes={cantidad} />} />;
  }
  if (pantalla === "tendencias") {
    return (
      <Tendencias
        categorias={categorias.valor}
        navegacion={<Navegacion actual="tendencias" pendientes={cantidad} />}
      />
    );
  }
  if (pantalla === "tarjeta" && esEmisor(parte)) return <EditarTarjeta emisor={parte} />;
  if (pantalla === "pagar" && esEmisor(parte)) return <PagarTarjeta emisor={parte} />;
  if (pantalla === "editar" && parte) {
    return <Editar key={parte} id={Number(parte)} categorias={categorias.valor} />;
  }
  if (pantalla === "gasto" && parte) {
    return (
      <Gasto
        key={parte}
        id={Number(parte)}
        categorias={categorias.valor}
        alCambiar={pendientes.recargar}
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
