import type { ReactNode } from "react";
import { api, type Categoria, type Mes, type MovimientoDelMes } from "./api";
import { Aviso } from "./Aviso";
import { hoyEnLima, monto, nombreDia, nombreMes, original, sumarMeses, tono } from "./formato";
import { GraficoDelMes } from "./GraficoDelMes";
import { Icono } from "./Icono";
import { usarDatos } from "./usarDatos";

interface Props {
  mes: string;
  categorias: Categoria[];
  navegacion: ReactNode;
}

export function Inicio({ mes, categorias, navegacion }: Props) {
  const hoy = hoyEnLima();
  const { valor, error, recargar } = usarDatos(mes, () => api.mes(mes));
  const nombres = new Map(categorias.map((c) => [c.id, c.nombre]));

  // El mes va en la dirección para volver al mismo al salir del detalle de un gasto.
  const irA = (otro: string) => location.replace(`#inicio/${otro}`);

  return (
    <div className="pantalla">
      <header className="cabecera">
        <div>
          <h1 className="rotulo">Gastado en {nombreMes(mes, hoy)}</h1>
          <div className="total">{valor ? monto(valor.total_centimos) : "–"}</div>
          <a className="queda" href={`#presupuesto/${mes}`}>{valor ? restante(valor) : "Presupuesto"}</a>
        </div>
        <div className="meses">
          <button aria-label="Mes anterior" onClick={() => irA(sumarMeses(mes, -1))}>
            <Icono nombre="anterior" />
          </button>
          <button
            aria-label="Mes siguiente"
            disabled={mes >= hoy.slice(0, 7)}
            onClick={() => irA(sumarMeses(mes, 1))}
          >
            <Icono nombre="siguiente" />
          </button>
        </div>
      </header>
      <main className="contenido">
        {!valor && <Aviso error={error} alReintentar={() => void recargar()} />}
        {valor && valor.movimientos.length === 0 && (
          <p className="aviso">No hay movimientos este mes.</p>
        )}
        {valor && valor.movimientos.length > 0 && (
          <>
            <GraficoDelMes mes={valor} hoy={hoy} />
            {agrupar(valor.movimientos, mes, hoy).map(([titulo, grupo]) => (
              <section key={titulo} className="grupo">
                <div className="titulo-grupo">
                  <h2>{titulo}</h2>
                  <span>{monto(grupo.reduce((suma, m) => suma + m.suma_centimos, 0))}</span>
                </div>
                <ul>
                  {grupo.map((m) => (
                    <Fila key={m.id} m={m} categoria={nombres.get(m.categoria_id ?? -1)} />
                  ))}
                </ul>
              </section>
            ))}
          </>
        )}
      </main>
      {navegacion}
    </div>
  );
}

function restante({ limite_centimos: limite, total_centimos: total }: Mes): string {
  if (limite === null) return "Ver presupuesto";
  return total > limite
    ? `Te pasaste ${monto(total - limite)} de ${monto(limite)}`
    : `Quedan ${monto(limite - total)} de ${monto(limite)}`;
}

/** Por día, del más reciente al más antiguo. Las cuotas de meses anteriores van al final. */
export function agrupar(
  movimientos: MovimientoDelMes[], mes: string, hoy: string,
): [string, MovimientoDelMes[]][] {
  const grupos = Map.groupBy(movimientos, (m) =>
    m.fecha.startsWith(mes) ? nombreDia(m.fecha.slice(0, 10), hoy) : "Cuotas de meses anteriores",
  );
  return [...grupos];
}

function Fila({ m, categoria }: { m: MovimientoDelMes; categoria: string | undefined }) {
  const contenido = (
    <>
      <span className="datos">
        <span className="nombre">{m.contraparte}</span>
        <span className={m.estado === "por_revisar" ? "nota pendiente" : "nota"}>
          {notas(m, categoria).join(" · ")}
        </span>
        {m.descripcion && <span className="nota descripcion">{m.descripcion}</span>}
      </span>
      <span className={`monto ${tono(m)}`}>{montoDe(m)}</span>
    </>
  );
  return (
    <li>
      <a className="fila" href={m.estado === "por_revisar" ? `#revisar/${m.id}` : `#gasto/${m.id}`}>
        {contenido}
      </a>
    </li>
  );
}

function notas(m: MovimientoDelMes, categoria: string | undefined): string[] {
  const estado = {
    por_revisar: "Por revisar",
    clasificado: categoria ?? "Sin categoría",
    no_cuenta: m.tipo === "ingreso" ? "Ingreso" : "No cuenta",
  }[m.estado];
  const notas = [estado];
  if (m.estado === "por_revisar" && m.posible_duplicado_de) notas.push("posible duplicado, no suma");
  if (m.tipo === "devolucion") notas.push("Devolución");
  if (m.cuotas > 1) notas.push(`Cuota ${m.cuota} de ${m.cuotas}`);
  const enOtraMoneda = original(m);
  if (enOtraMoneda && m.centimos_mes !== null) notas.push(enOtraMoneda);
  if (m.centimos_mes === null) notas.push("sin tipo de cambio");
  return notas;
}

function montoDe(m: MovimientoDelMes): string {
  if (m.centimos_mes === null) return original(m) ?? monto(m.centimos);
  return monto(m.tipo === "devolucion" ? -m.centimos_mes : m.centimos_mes);
}
