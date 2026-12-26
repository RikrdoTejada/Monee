import { useCallback, useEffect, useRef, useState } from "react";

export interface Datos<T> {
  valor: T | null;
  error: boolean;
  recargar: () => Promise<void>;
}

/**
 * Pide datos al montar, cuando cambia `clave` y al volver a la app.
 * Si una recarga falla, conserva lo último que se vio.
 */
export function usarDatos<T>(clave: string, pedir: () => Promise<T>): Datos<T> {
  const [estado, setEstado] = useState<{ clave: string; valor: T } | null>(null);
  const [error, setError] = useState(false);
  const ultimoPedido = useRef(0);
  const funcion = useRef(pedir);
  useEffect(() => {
    funcion.current = pedir;
  });

  const recargar = useCallback(async () => {
    const pedido = ++ultimoPedido.current;
    try {
      const valor = await funcion.current();
      if (pedido !== ultimoPedido.current) return; // ya hay un pedido más nuevo
      setEstado({ clave, valor });
      setError(false);
    } catch {
      if (pedido === ultimoPedido.current) setError(true);
    }
  }, [clave]);

  useEffect(() => {
    void recargar();
    const alVolver = () => {
      if (document.visibilityState === "visible") void recargar();
    };
    document.addEventListener("visibilitychange", alVolver);
    return () => document.removeEventListener("visibilitychange", alVolver);
  }, [recargar]);

  // Si la clave cambió, el valor anterior es de otra consulta.
  return { valor: estado?.clave === clave ? estado.valor : null, error, recargar };
}
