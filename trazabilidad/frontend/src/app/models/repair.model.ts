// Modelos del CU-041: servicio técnico y reparaciones

export type EstadoOrdenServicio = 'recibido' | 'en_diagnostico' | 'en_reparacion' | 'listo' | 'entregado' | 'rechazado';

export interface RepuestoOrden {
  idrepuesto: number;
  descripcion: string;
  numeroserierepuesto?: string | null;
  cantidad: number;
  costounitariousd: string | number;
  subtotalusd: string | number;
}

export interface GarantiaOrden {
  idgarantia: number;
  fechainicio: string;
  fechafin: string;
  proveedor?: string | null;
}

export interface OrdenServicio {
  idorden: number;
  codigoorden: string;
  idunidad: number;
  numeroserie?: string | null;
  modelo?: string | null;
  idcliente?: number | null;
  clientenombre?: string | null;
  fechaingreso: string;
  fechaestimada?: string | null;
  fechaentrega?: string | null;
  estado: EstadoOrdenServicio;
  descripcionfalla: string;
  diagnostico?: string | null;
  costousd: string | number;
  cubiertagarantia: boolean;
  idgarantia?: number | null;
  garantia?: GarantiaOrden | null;
  totalrepuestosusd: string | number;
  txhash?: string | null;
  payloadhash?: string | null;
  repuestos: RepuestoOrden[];
}

export interface OrdenServicioListResponse {
  total: number;
  items: OrdenServicio[];
}

export interface CreateOrdenServicioRequest {
  idunidad: number;
  descripcionfalla: string;
  fechaestimada?: string | null;
}

export interface CambiarEstadoOrdenRequest {
  estado: Exclude<EstadoOrdenServicio, 'recibido'>;
  diagnostico?: string | null;
  costousd?: number | null;
  fechaentrega?: string | null;
}

export interface CreateRepuestoRequest {
  descripcion: string;
  numeroserierepuesto?: string | null;
  cantidad: number;
  costounitariousd: number;
}

export interface FiltrosOrdenServicio {
  estado?: string;
  cubiertagarantia?: string;
  q?: string;
  desde?: string;
  hasta?: string;
  skip?: number;
  limit?: number;
}

/** Pasos del flujo, en orden (el indicador de la pantalla los recorre). */
export const PASOS_ORDEN: { estado: EstadoOrdenServicio; etiqueta: string }[] = [
  { estado: 'recibido', etiqueta: 'Recibido' },
  { estado: 'en_diagnostico', etiqueta: 'En diagnóstico' },
  { estado: 'en_reparacion', etiqueta: 'En reparación' },
  { estado: 'listo', etiqueta: 'Listo' },
  { estado: 'entregado', etiqueta: 'Entregado' }
];
