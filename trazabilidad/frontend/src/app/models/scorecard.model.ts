// Modelos del CU-042: scorecard de proveedores y transportistas

export type TipoScorecard = 'providers' | 'carriers';
export type Semaforo = 'verde' | 'amarillo' | 'rojo' | 'sin_datos';

export interface MetricasProveedor {
  compras: number;
  recepciones: number;
  pct_recepciones_parciales: number | null;
  pct_compras_rechazadas: number | null;
  dias_promedio_recepcion: number | null;
}

export interface MetricasTransportista {
  envios: number;
  pct_entregas_a_tiempo: number | null;
  retraso_promedio_dias: number | null;
  incidentes: number;
  incidentes_por_envio: number | null;
}

export interface ScorecardActor {
  idactor: number;
  nombre: string;
  tipoactor: string;
  puntaje: number | null;
  semaforo: Semaforo;
  base_calculo: number;
  registros_excluidos: number;
  metricas: Partial<MetricasProveedor & MetricasTransportista>;
}

export interface ScorecardListResponse {
  tipo: TipoScorecard;
  desde: string;
  hasta: string;
  total: number;
  items: ScorecardActor[];
}

export interface ScorecardMes {
  mes: string; // AAAA-MM
  puntaje: number | null;
  semaforo: Semaforo;
  base_calculo: number;
}

export interface ScorecardDetalle extends ScorecardActor {
  desde: string;
  hasta: string;
  tendencia: ScorecardMes[];
}

export interface FiltrosScorecard {
  desde?: string;
  hasta?: string;
  q?: string;
}

/** Misma fórmula que `scorecard_service.py` (solo para desglosar el puntaje en pantalla). */
export const FORMULA = {
  PESO_PARCIALES: 40,
  PESO_RECHAZADAS: 30,
  DIAS_TOLERADOS: 7,
  PENAL_DIA_DEMORA: 3,
  TOPE_DEMORA: 30,
  PESO_NO_A_TIEMPO: 50,
  PENAL_DIA_RETRASO: 5,
  TOPE_RETRASO: 30,
  PENAL_INCIDENTES: 20,
  TOPE_INCIDENTES: 20
} as const;

export const SEMAFORO_TEXTO: Record<Semaforo, string> = {
  verde: 'Bueno',
  amarillo: 'Regular',
  rojo: 'Crítico',
  sin_datos: 'Sin datos'
};
