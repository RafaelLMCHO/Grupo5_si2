/** Nombres legibles de los conceptos de cuota; compartidos por Cuotas y el panel analítico. */
const CONCEPTOS: Record<string, string> = {
  reportesgenerados: 'Reportes generados (este mes)',
  unidadesregistradas: 'Unidades registradas (total)',
  usuariosactivos: 'Usuarios activos (total)'
};

const REGLAS: Record<string, string> = {
  reportesgenerados: 'Conteo mensual del periodo en curso',
  unidadesregistradas: 'Total acumulado de dispositivos del tenant',
  usuariosactivos: 'Total de usuarios con cuenta activa'
};

export function formatConcepto(key: string): string {
  return CONCEPTOS[key] || key;
}

export function formatRegla(key: string): string {
  return REGLAS[key] || '';
}

/** Nombre legible si el concepto es una cuota conocida; si no, null (el llamador aplica su formato). */
export function conceptoConocido(key: string): string | null {
  return CONCEPTOS[key] ?? null;
}
