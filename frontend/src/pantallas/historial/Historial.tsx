import { api, type Categoria, type Mes, type MovimientoDelMes } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Barra } from "@/componentes/Barra";
import { Fila } from "@/componentes/Fila";
import { Icono } from "@/componentes/Icono";
import { hoyEnLima, monto, nombreDia, nombreMes, sumarMeses } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";
import { GraficoDelMes } from "./GraficoDelMes";

interface Props {
  mes: string;
  categorias: Categoria[];
}

export function Historial({ mes, categorias }: Props) {
  const hoy = hoyEnLima();
  const { valor, error, recargar } = usarDatos(mes, () => api.mes(mes));
  const nombres = new Map(categorias.map((c) => [c.id, c.nombre]));

  // El mes va en la dirección para volver al mismo al salir del detalle de un gasto.
  const irA = (otro: string) => location.replace(`#historial/${otro}`);

  return (
    <div className="pantalla">
      <Barra titulo="Historial" volver="Volver" />
      <div className="cabecera">
        <div>
          <h2 className="rotulo">Gastado en {nombreMes(mes, hoy)}</h2>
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
      </div>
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
                  <h3>{titulo}</h3>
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
