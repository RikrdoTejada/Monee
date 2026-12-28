import type { ReactNode } from "react";
import { api, type Categoria, type Resumen } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Carrusel } from "@/componentes/Carrusel";
import { Fila, montoDe } from "@/componentes/Fila";
import {
  diasDelMes, horaEnLima, hoyEnLima, inicialDia, medio, monto, nombreMes, saludo,
} from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";
import { Avisos } from "./Avisos";
import { usarFrase } from "./frases";

interface Props {
  categorias: Categoria[];
  navegacion: ReactNode;
}

export function Inicio({ categorias, navegacion }: Props) {
  const hoy = hoyEnLima();
  const frase = usarFrase();
  const { valor, error, recargar } = usarDatos("resumen", api.resumen);
  const mes = hoy.slice(0, 7);
  const presupuesto = usarDatos(mes, () => api.presupuesto(mes));
  // Se espera a los avisos para que no empujen lo que ya se ve.
  const listo = presupuesto.valor !== null || presupuesto.error;
  const nombres = new Map(categorias.map((c) => [c.id, c.nombre]));

  return (
    <div className="pantalla">
      <main className="contenido">
        <header className="saludo">
          <h1>{saludo(horaEnLima())}{valor?.nombre && `, ${valor.nombre}`}</h1>
          <p>{frase}</p>
        </header>
        {!(valor && listo) && <Aviso error={error} alReintentar={() => void recargar()} />}
        {valor && listo && (
          <>
            <Avisos
              presupuesto={presupuesto.valor} nombres={nombres}
              ultimoReporteYape={valor.ultimo_reporte_yape} hoy={hoy}
            />
            <Carrusel nombre="Resumen">
              <DelMes r={valor} hoy={hoy} />
              <DeHoy r={valor} />
              <Medios r={valor} />
              <Comercios r={valor} />
            </Carrusel>
            <section className="hoja">
              <h2>Últimos movimientos</h2>
              {valor.ultimos.length === 0 && <p className="nota">Aún no hay movimientos.</p>}
              <ul>
                {valor.ultimos.map((m) => (
                  <Fila key={m.id} m={m} categoria={nombres.get(m.categoria_id ?? -1)} hoy={hoy} />
                ))}
              </ul>
              <a className="pildora" href="#historial">Ver historial completo</a>
            </section>
          </>
        )}
      </main>
      {navegacion}
    </div>
  );
}

function DelMes({ r, hoy }: { r: Resumen; hoy: string }) {
  const { total_centimos: total, limite_centimos: limite } = r;
  const uso = limite === null ? 0 : Math.round((total / limite) * 100);
  const dias = diasDelMes(hoy.slice(0, 7)) - Number(hoy.slice(8));
  const faltan = dias === 0 ? "es el último día" : dias === 1 ? "queda 1 día" : `quedan ${dias} días`;
  return (
    <article className="lamina del-mes">
      <div className="titulo-lamina">
        <h2>{nombreMes(hoy.slice(0, 7), hoy)}</h2>
        <a href="#presupuesto">Por categoría</a>
      </div>
      <p className="suave">Gastaste</p>
      <div className="cifra">{monto(total)}</div>
      {limite === null ? (
        <p className="abajo suave">Aún no tienes un presupuesto para el mes.</p>
      ) : (
        <>
          <div className="abajo extremos">
            <span>
              <span className="suave">{total > limite ? "Te pasaste" : "Te quedan"}</span>
              <strong>{monto(Math.abs(limite - total))}</strong>
            </span>
            <span>
              <span className="suave">Presupuesto</span>
              <strong>{monto(limite)}</strong>
            </span>
          </div>
          <div className="avance" aria-hidden="true">
            <div style={{ width: `${Math.min(100, Math.max(0, uso))}%` }} />
          </div>
          <p className="suave">{uso}% gastado, {faltan}</p>
        </>
      )}
      <a className="pildora" href="#limites">
        {limite === null ? "Crear presupuesto" : "Ajustar presupuesto"}
      </a>
    </article>
  );
}

function DeHoy({ r }: { r: Resumen }) {
  const mayor = r.mayor_hoy;
  return (
    <article className="lamina de-hoy">
      <h2>Hoy</h2>
      <div className="cifra">{monto(r.dias.at(-1)!.centimos)}</div>
      <Semana dias={r.dias} />
      <dl>
        <div><dt>Promedio al día</dt><dd>{monto(r.promedio_dia_centimos)}</dd></div>
        <div>
          <dt>Mayor hoy</dt>
          <dd>{mayor ? <><span>{mayor.contraparte}</span> {montoDe(mayor)}</> : "Nada todavía"}</dd>
        </div>
      </dl>
    </article>
  );
}

const ANCHO = 270;
const BASE = 126;
const ALTO = 104;

/** Una barra por día, con su monto en soles enteros. */
function Semana({ dias }: { dias: Resumen["dias"] }) {
  const maximo = Math.max(...dias.map((d) => d.centimos), 1);
  const paso = ANCHO / dias.length;
  return (
    <svg
      className="abajo" role="img" viewBox={`0 0 ${ANCHO} 148`}
      aria-label={`Gasto de los últimos 7 días: ${dias.map((d) => monto(d.centimos)).join(", ")} soles`}
    >
      {dias.map(({ fecha, centimos }, i) => {
        const alto = Math.max(3, (centimos / maximo) * ALTO);
        const x = i * paso + paso / 2;
        return (
          <g key={fecha} className={i === dias.length - 1 ? "hoy" : undefined}>
            <rect x={x - 15} y={BASE - alto} width="30" height={alto} rx={Math.min(6, alto / 2)} />
            <text x={x} y={BASE - alto - 6}>{Math.round(centimos / 100)}</text>
            <text x={x} y={BASE + 18}>{inicialDia(fecha)}</text>
          </g>
        );
      })}
    </svg>
  );
}

function Medios({ r }: { r: Resumen }) {
  const [primero] = r.medios;
  const parte = (centimos: number) => Math.round((centimos / r.total_centimos) * 100);
  return (
    <article className="lamina medios">
      <h2>Con qué pagas más</h2>
      {!primero && <p>Aún no hay gastos este mes.</p>}
      {primero && (
        <>
          <div className="cifra">{medio(primero)}</div>
          <p>{parte(primero.centimos)}% de todo lo del mes</p>
          <ul className="abajo">
            {r.medios.map((m) => (
              <li key={medio(m)}>
                <div className="linea"><span>{medio(m)}</span><span>{monto(m.centimos)}</span></div>
                <div className="barra-medio">
                  <span aria-hidden="true"><i style={{ width: `${Math.min(100, parte(m.centimos))}%` }} /></span>
                  <strong>{parte(m.centimos)}%</strong>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </article>
  );
}

function Comercios({ r }: { r: Resumen }) {
  return (
    <article className="lamina comercios">
      <h2>Donde más compras</h2>
      <p>{r.comercios.length ? "Número de compras de este mes" : "Aún no hay compras este mes."}</p>
      <ol className="abajo">
        {r.comercios.map((c) => (
          <li key={c.nombre}>
            <strong>{c.compras}</strong>
            <span className="nombre">{c.nombre}</span>
            <span>{monto(c.centimos)}</span>
          </li>
        ))}
      </ol>
    </article>
  );
}
