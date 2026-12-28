import { useState } from "react";
import { api, type Categoria, type Presupuesto as Datos } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Barra } from "@/componentes/Barra";
import { Campo, Formulario } from "@/componentes/Formulario";
import { diasDelMes, enCentimos, enSoles, hoyEnLima, leerMonto, monto, nombreMes } from "@/utiles/formato";
import { estaCerca } from "@/utiles/limites";
import { usarDatos } from "@/utiles/usarDatos";

interface Props {
  mes: string;
  categorias: Categoria[];
}

export function Presupuesto({ mes, categorias }: Props) {
  const hoy = hoyEnLima();
  const enCurso = hoy.startsWith(mes);
  const { valor, error, recargar } = usarDatos(mes, () => api.presupuesto(mes));
  const nombres = new Map(categorias.map((c) => [c.id, c.nombre]));
  const conLimite = valor?.categorias.filter((c) => c.limite_centimos !== null) ?? [];
  const sinLimite = valor?.categorias.filter((c) => c.limite_centimos === null) ?? [];

  return (
    <div className="pantalla">
      <Barra titulo="Presupuesto" volver="Volver">
        {enCurso && <a className="accion" href="#limites">Editar</a>}
      </Barra>
      <main className="contenido margen">
        {!valor && <Aviso error={error} alReintentar={() => void recargar()} />}
        {valor && (
          <>
            <General p={valor} hoy={hoy} />
            {valor.por_revisar_centimos > 0 && (
              <p className="nota ayuda">
                Tienes {monto(valor.por_revisar_centimos)} <a href="#revisar">por revisar</a>. Ya
                están en el total, pero aún no en su categoría.
              </p>
            )}
            {conLimite.length > 0 && (
              <section className="limites">
                <div className="titulo-grupo"><h2>Por categoría</h2></div>
                <ul>
                  {conLimite.map((c) => (
                    <Limite
                      key={c.categoria_id}
                      nombre={nombres.get(c.categoria_id) ?? "Sin nombre"}
                      gastado={c.gastado_centimos}
                      limite={c.limite_centimos!}
                    />
                  ))}
                </ul>
              </section>
            )}
            {sinLimite.length > 0 && (
              <section className="limites">
                <div className="titulo-grupo"><h2>Sin límite propio</h2></div>
                <ul>
                  {sinLimite.map((c) => (
                    <li key={c.categoria_id} className="limite linea">
                      <span className="nombre">{nombres.get(c.categoria_id)}</span>
                      <span className="monto apagado">{monto(c.gastado_centimos)}</span>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  );
}

function General({ p, hoy }: { p: Datos; hoy: string }) {
  if (p.limite_centimos === null) {
    return (
      <>
        <p className="rotulo">Gastado en {nombreMes(p.mes, hoy)}</p>
        <div className="total">{monto(p.gastado_centimos)}</div>
        <p className="nota">Sin límite general</p>
      </>
    );
  }
  const queda = p.limite_centimos - p.gastado_centimos;
  const dias = diasDelMes(p.mes) - Number(hoy.slice(8));
  const enCurso = hoy.startsWith(p.mes);
  const faltan = dias === 0 ? "último día" : dias === 1 ? "falta 1 día" : `faltan ${dias} días`;
  return (
    <>
      <p className="rotulo">
        {queda < 0 ? "Te pasaste por" : enCurso ? "Te quedan este mes" : "Te sobraron"}
      </p>
      <div className={queda < 0 ? "total pasado" : "total"}>{monto(Math.abs(queda))}</div>
      <p className="nota">
        de S/ {monto(p.limite_centimos)}{enCurso && ` · ${faltan}`}
      </p>
    </>
  );
}

function Limite({ nombre, gastado, limite }: { nombre: string; gastado: number; limite: number }) {
  const uso = (gastado / limite) * 100;
  const cerca = estaCerca(gastado, limite);
  const queda = limite - gastado;
  return (
    <li className="limite">
      <div className="linea">
        <span className="nombre">{nombre}</span>
        <span className={cerca ? "nota pendiente" : "nota"}>
          {queda < 0 ? `te pasaste ${monto(-queda)}` : `quedan ${monto(queda)}`} de {monto(limite)}
        </span>
      </div>
      <div className={cerca ? "uso cerca" : "uso"} aria-hidden="true">
        <div style={{ width: `${Math.min(100, Math.max(0, uso))}%` }} />
      </div>
    </li>
  );
}

export function EditarPresupuesto({ categorias }: { categorias: Categoria[] }) {
  const mes = hoyEnLima().slice(0, 7);
  const { valor, error, recargar } = usarDatos(mes, () => api.presupuesto(mes));
  if (!valor) return <Aviso error={error} alReintentar={() => void recargar()} />;
  return <Limites categorias={categorias} inicial={valor} />;
}

function Limites({ categorias, inicial }: { categorias: Categoria[]; inicial: Datos }) {
  const [general, setGeneral] = useState(escrito(inicial.limite_centimos));
  const [porCategoria, setPorCategoria] = useState<Record<number, string>>(() =>
    Object.fromEntries(inicial.categorias.map((c) => [c.categoria_id, escrito(c.limite_centimos)])),
  );
  // Vacío significa sin límite.
  const valido = (texto: string) => texto.trim() === "" || leerMonto(texto) !== null;
  const leidos = Object.entries(porCategoria)
    .map(([id, texto]) => [Number(id), leerMonto(texto)] as const)
    .filter((par): par is readonly [number, string] => par[1] !== null)
    .map(([id, soles]) => [id, enCentimos(soles)] as const);
  const suma = leidos.reduce((total, [, centimos]) => total + centimos, 0);
  const limite = leerMonto(general);
  const excede = limite !== null && suma > enCentimos(limite);

  return (
    <Formulario
      titulo="Límites"
      completo={[general, ...Object.values(porCategoria)].every(valido)}
      alGuardar={() =>
        api.guardarPresupuesto({
          general_centimos: limite === null ? null : enCentimos(limite),
          categorias: Object.fromEntries(leidos),
        })
      }
    >
      <div className="campos-limite">
        <Campo nombre="Todo el mes S/" valor={general} alCambiar={setGeneral} teclado="decimal" vacio="sin límite" />
        <h2 className="rotulo">Por categoría, en soles</h2>
        {categorias.map((c) => (
          <Campo
            key={c.id}
            nombre={c.nombre}
            valor={porCategoria[c.id] ?? ""}
            alCambiar={(texto) => setPorCategoria((antes) => ({ ...antes, [c.id]: texto }))}
            teclado="decimal"
            vacio="sin límite"
          />
        ))}
      </div>
      <p className={excede ? "nota pendiente ayuda" : "nota ayuda"}>
        Los límites por categoría suman {monto(suma)}{excede && ", más que el del mes"}.
      </p>
      <p className="nota ayuda">
        Deja vacío lo que no quieras limitar. Los límites se repiten cada mes y los meses anteriores
        no cambian. También puedes <a href="#categorias">editar las categorías</a>.
      </p>
    </Formulario>
  );
}

const escrito = (centimos: number | null) => (centimos === null ? "" : enSoles(centimos));
