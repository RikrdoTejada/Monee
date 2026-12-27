import { useState } from "react";
import { api, type Emisor, type Tarjeta } from "@/api";
import { Aviso } from "@/componentes/Aviso";
import { Campo, Formulario } from "@/componentes/Formulario";
import { enCentimos, enSoles, horaEnLima, hoyEnLima, leerMonto } from "@/utiles/formato";
import { usarDatos } from "@/utiles/usarDatos";

const NOMBRES = { bcp: "BCP Clásica", io: "iO" };

export function EditarTarjeta({ emisor }: { emisor: Emisor }) {
  const { valor, error, recargar } = usarDatos("tarjetas", api.tarjetas);
  if (!valor) return <Aviso error={error} alReintentar={() => void recargar()} />;
  return <Configuracion emisor={emisor} inicial={valor.find((t) => t.emisor === emisor)} />;
}

function Configuracion({ emisor, inicial }: { emisor: Emisor; inicial: Tarjeta | undefined }) {
  const [nombre, setNombre] = useState(inicial?.nombre ?? NOMBRES[emisor]);
  const [ultimos4, setUltimos4] = useState(inicial?.ultimos4 ?? "");
  const [linea, setLinea] = useState(inicial ? enSoles(inicial.linea_centimos) : "");
  const [cierre, setCierre] = useState(inicial ? String(inicial.dia_cierre) : "");
  const [pago, setPago] = useState(inicial ? String(inicial.dia_pago) : "");
  // Un saldo a favor se muestra como deuda cero.
  const [deuda, setDeuda] = useState(inicial ? enSoles(Math.max(0, inicial.deuda_centimos)) : "");

  const lineaLeida = leerMonto(linea);
  const deudaLeida = Number(deuda.replace(",", ".")) === 0 && deuda.trim() ? "0" : leerMonto(deuda);
  const completo =
    nombre.trim() !== "" && lineaLeida !== null && deudaLeida !== null &&
    esDia(cierre) && esDia(pago) && (emisor === "io" || /^\d{4}$/.test(ultimos4));

  return (
    <Formulario
      titulo={inicial ? "Editar tarjeta" : "Configurar tarjeta"}
      completo={completo}
      alGuardar={() =>
        api.configurarTarjeta(emisor, {
          nombre: nombre.trim(),
          ultimos4: emisor === "bcp" ? ultimos4 : null,
          linea_centimos: enCentimos(lineaLeida!),
          dia_cierre: Number(cierre),
          dia_pago: Number(pago),
          deuda_centimos: enCentimos(deudaLeida!),
        })
      }
    >
      <Campo nombre="Nombre" valor={nombre} alCambiar={setNombre} />
      {emisor === "bcp" && (
        <Campo nombre="Termina en" valor={ultimos4} alCambiar={setUltimos4} teclado="numeric" largo={4} />
      )}
      <Campo nombre="Línea S/" valor={linea} alCambiar={setLinea} teclado="decimal" />
      <h2 className="rotulo">Fechas de cada mes</h2>
      <Campo nombre="Cierra el día" valor={cierre} alCambiar={setCierre} teclado="numeric" largo={2} />
      <Campo nombre="Vence el día" valor={pago} alCambiar={setPago} teclado="numeric" largo={2} />
      <h2 className="rotulo">Deuda actual</h2>
      <Campo nombre="Hoy debes S/" valor={deuda} alCambiar={setDeuda} teclado="decimal" />
      <p className="nota ayuda">
        Copia la línea utilizada que muestra la app del banco, con las cuotas que faltan. Desde
        ahora, Monee suma tus compras y resta tus pagos.
      </p>
    </Formulario>
  );
}

export function PagarTarjeta({ emisor }: { emisor: Emisor }) {
  const [monto, setMonto] = useState("");
  const [fecha, setFecha] = useState(() => hoyEnLima());
  const [hora, setHora] = useState(() => horaEnLima());
  const leido = leerMonto(monto);
  return (
    <Formulario
      titulo="Registrar un pago"
      completo={leido !== null && fecha !== "" && hora !== ""}
      alGuardar={() =>
        api.pagarTarjeta(emisor, { monto: leido!, moneda: "PEN", fecha: `${fecha}T${hora}` })
      }
    >
      <Campo nombre="Monto S/" valor={monto} alCambiar={setMonto} teclado="decimal" />
      <label className="campo">
        <span>Fecha</span>
        <input type="date" max={hoyEnLima()} value={fecha} onChange={(e) => setFecha(e.target.value)} />
      </label>
      <label className="campo">
        <span>Hora</span>
        <input type="time" value={hora} onChange={(e) => setHora(e.target.value)} />
      </label>
      <p className="nota ayuda">
        El pago libera tu línea. No se suma como gasto, porque tus compras ya se contaron.
      </p>
    </Formulario>
  );
}

const esDia = (texto: string) => /^\d{1,2}$/.test(texto) && Number(texto) >= 1 && Number(texto) <= 31;
