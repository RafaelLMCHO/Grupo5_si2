import { describe, it, expect } from 'vitest';
import { conceptoConocido, formatConcepto, formatRegla } from './quota-labels';

describe('quota-labels', () => {
  it('usa los nombres legibles de Cuotas', () => {
    expect(formatConcepto('reportesgenerados')).toBe('Reportes generados (este mes)');
    expect(formatConcepto('unidadesregistradas')).toBe('Unidades registradas (total)');
    expect(formatConcepto('usuariosactivos')).toBe('Usuarios activos (total)');
    expect(formatRegla('usuariosactivos')).toBe('Total de usuarios con cuenta activa');
  });

  it('un concepto desconocido no se inventa', () => {
    expect(conceptoConocido('otro')).toBeNull();
    expect(formatConcepto('otro')).toBe('otro');
  });
});
