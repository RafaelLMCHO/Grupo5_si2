// Modelos del CU-043: transferencia de propiedad

export type EstadoTransferencia = 'pendiente' | 'aceptada' | 'rechazada' | 'cancelada' | 'vencida';

export interface Transferencia {
  idtransferencia: number;
  idunidad: number;
  numeroserie?: string | null;
  modelo?: string | null;
  idcedente: number;
  cedentenombre?: string | null;
  idreceptor?: number | null;
  receptornombre?: string | null;
  codigo?: string | null;
  estado: EstadoTransferencia;
  fechasolicitud: string;
  fechavencimiento: string;
  fecharespuesta?: string | null;
  nota?: string | null;
  txhash?: string | null;
  payloadhash?: string | null;
}

export interface TransferenciaListResponse {
  total: number;
  items: Transferencia[];
}

export interface CreateTransferenciaRequest {
  idunidad: number;
  idcedente?: number;
  nota?: string;
}

export interface FiltrosTransferencia {
  estado?: string;
  q?: string;
  skip?: number;
  limit?: number;
}

export interface Propietario {
  idpropietario?: number | null;
  idcliente: number;
  clientenombre?: string | null;
  desde: string;
  hasta?: string | null;
  origen: 'venta' | 'transferencia';
  idventa?: number | null;
  idtransferencia?: number | null;
  txhash?: string | null;
  actual: boolean;
}

export interface PropietarioListResponse {
  idunidad: number;
  total: number;
  items: Propietario[];
}
