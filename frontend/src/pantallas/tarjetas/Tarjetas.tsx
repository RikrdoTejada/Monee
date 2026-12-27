import type { ReactNode } from "react";
import { api, type Cobro, type Emisor, type Tarjeta } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { diaCorto, hoyEnLima, monto, tono } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";

const EMISORES: [Emisor, string][] = [["bcp", "BCP"], ["io", "iO"]];

export function Tarjetas({ navegacion }: { navegacion: ReactNode }) {
  const hoy = hoyEnLima();
  const { valor, error, recargar } = usarDatos("tarjetas", async () => {
    const [tarjetas, mes] = await Promise.all([api.tarjetas(), api.mes(hoy.slice(0, 7))]);
    return { tarjetas, enCuotas: mes.movimientos.filter((m) => m.cuotas > 1) };
  });
  const porPagar = (valor?.tarjetas ?? []).map((t) => t.ultimo).filter((c) => !c.pagado);
  const sinConfigurar = EMISORES.filter(([e]) => !valor?.tarjetas.some((t) => t.emisor === e));

  return (
    <div className="pantalla">
      <header className="cabecera">
        <div>
          <h1 className="rotulo">Por pagar</h1>
          <div className="total">{valor ? montos(sumar(porPagar)) : "–"}</div>
        </div>
      </header>
      <main className="contenido margen">
        {!valor && <Aviso error={error} alReintentar={() => void recargar()} />}
        {valor?.tarjetas.map((t) => <Resumen key={t.emisor} t={t} hoy={hoy} />)}
        {valor && sinConfigurar.map(([emisor, nombre]) => (
          <a key={emisor} className="secundario configurar" href={`#tarjeta/${emisor}`}>
            Configurar tarjeta {nombre}
          </a>
        ))}
        {valor && valor.enCuotas.length > 0 && (
          <section className="en-cuotas">
            <div className="titulo-grupo"><h2>Cuotas de este mes</h2></div>
            <ul>
              {valor.enCuotas.map((m) => (
                <li key={m.id}>
                  <a className="fila" href={`#gasto/${m.id}`}>
                    <span className="datos">
                      <span className="nombre">{m.contraparte}</span>
                      <span className="nota">Cuota {m.cuota} de {m.cuotas}</span>
                    </span>
                    <span className={`monto ${tono(m)}`}>
                      {m.centimos_mes === null ? "sin cambio" : monto(m.centimos_mes)}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </section>
        )}
      </main>
      {navegacion}
    </div>
  );
}

function Resumen({ t, hoy }: { t: Tarjeta; hoy: string }) {
  const usado = Math.min(100, Math.max(0, (t.deuda_centimos / t.linea_centimos) * 100));
  const vencido = !t.ultimo.pagado && debe(t.ultimo) && t.ultimo.vence < hoy;
  return (
    <section className="tarjeta" aria-label={t.nombre}>
      <div className="titulo-tarjeta">
        <h2>{t.nombre} {t.ultimos4 && <small>····{t.ultimos4}</small>}</h2>
        <a href={`#tarjeta/${t.emisor}`}>Editar</a>
      </div>
      <div className="disponible">
        <span>{monto(t.disponible_centimos)}</span>
        <span className="nota">libres de {monto(t.linea_centimos)}</span>
      </div>
      <div className="uso" aria-hidden="true"><div style={{ width: `${usado}%` }} /></div>
      <div className="cobro">
        <span>
          <span className={vencido ? "nombre pendiente" : "nombre"}>
            {t.ultimo.pagado
              ? "Pagado"
              : !debe(t.ultimo)
                ? "Nada por pagar"
                : `${vencido ? "Venció" : "Vence"} el ${diaCorto(t.ultimo.vence)}`}
          </span>
          <span className="nota">
            {t.ultimo.estimado ? "Estimado con tus compras" : "Según tu estado de cuenta"}
          </span>
        </span>
        <span className="monto">{montos(t.ultimo)}</span>
      </div>
      <div className="cobro">
        <span>
          <span className="nombre">En curso</span>
          <span className="nota">Cierra el {diaCorto(t.en_curso.cierre)}</span>
        </span>
        <span className="monto">{montos(t.en_curso)}</span>
      </div>
      {t.compras_sin_convertir > 0 && (
        <p className="nota pendiente">
          Faltan {t.compras_sin_convertir} compras en dólares sin tipo de cambio.
        </p>
      )}
      {/* Los pagos de iO llegan por correo: escribirlos a mano los contaría dos veces. */}
      {t.emisor === "bcp" && (
        <a className="secundario pagar" href="#pagar/bcp">Registrar un pago</a>
      )}
    </section>
  );
}

type Montos = Pick<Cobro, "centimos_pen" | "centimos_usd">;

const debe = (c: Montos) => c.centimos_pen + c.centimos_usd > 0;

const sumar = (cobros: Montos[]): Montos => ({
  centimos_pen: cobros.reduce((suma, c) => suma + c.centimos_pen, 0),
  centimos_usd: cobros.reduce((suma, c) => suma + c.centimos_usd, 0),
});

/** iO cobra los dólares aparte: "381.20 + US$ 2.00". */
const montos = (c: Montos) =>
  c.centimos_usd ? `${monto(c.centimos_pen)} + US$ ${monto(c.centimos_usd)}` : monto(c.centimos_pen);
