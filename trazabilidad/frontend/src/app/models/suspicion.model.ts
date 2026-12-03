export interface ReportarSospechaRequest {
  uuidpublico?: string;
  numeroserie?: string;
  motivo: string;
  descripcion?: string;
  evidencia?: string;
  nombrereportante?: string;
  contactoreportante?: string;
}

export interface ReporteSospechaResponse {
  idalerta: number;
  referencia: string;
  tipoalerta: string;
  estado: string;
  mensaje: string;
}

export interface ReporteSospechaAdmin {
  idreporte: number;
  codigoticket: string;
  numeroserie?: string;
  tipoanomalia: string;
  descripcion: string;
  estado: 'pendiente' | 'en_revision' | 'resuelta' | 'rechazada';
  gravedad: string;
  observacionresolucion?: string;
  creadoen: string;
}

export interface ReporteSospechaListResponse {
  total: number;
  skip: number;
  limit: number;
  items: ReporteSospechaAdmin[];
}

