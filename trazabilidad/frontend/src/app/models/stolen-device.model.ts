// Modelos del CU-044: dispositivos robados o perdidos

export type TipoReporteRobo = 'robo' | 'perdida';
export type EstadoReporteRobo = 'activo' | 'recuperado' | 'descartado';

export interface ReporteRobo {
  idreporte: number;
  idtenant: number;
  idunidad?: number | null;
  numeroserie?: string | null;
  imei?: string | null;
  modelo?: string | null;
  tipo: TipoReporteRobo;
  estado: EstadoReporteRobo;
  fechahecho: string;
  lugar?: string | null;
  descripcion?: string | null;
  numerodenuncia?: string | null;
  idusuarioreporta: number;
  fechareporte: string;
  fecharesolucion?: string | null;
  observacionresolucion?: string | null;
  idusuarioresuelve?: number | null;
}

export interface ReporteRoboListResponse {
  total: number;
  items: ReporteRobo[];
}

export interface CreateReporteRoboRequest {
  tipo: TipoReporteRobo;
  idunidad?: number | null;
  imei?: string | null;
  numeroserie?: string | null;
  fechahecho: string;
  lugar?: string | null;
  descripcion?: string | null;
  numerodenuncia?: string | null;
}

export interface ResolverReporteRoboRequest {
  estado: 'recuperado' | 'descartado';
  observacion: string;
}

export interface FiltrosReporteRobo {
  estado?: string;
  tipo?: string;
  q?: string;
  skip?: number;
  limit?: number;
}
