import { CampoGuardable } from "./CampoGuardable";

export const LARGO_DESCRIPCION = 200;

interface Props {
  texto: string;
  guardando: boolean;
  alGuardar: (texto: string) => void;
}

export function Descripcion(props: Props) {
  return (
    <CampoGuardable nombre="Descripción" largo={LARGO_DESCRIPCION} vacio="Agregar" {...props} />
  );
}
