import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { Subject, of, throwError } from 'rxjs';
import { AutoRefresh, AUTO_REFRESH_INTERVAL_MS } from './auto-refresh';

function setVisibility(estado: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => estado });
  document.dispatchEvent(new Event('visibilitychange'));
}

describe('AutoRefresh', () => {
  let llamadas: number;
  let ar: AutoRefresh;

  beforeEach(() => {
    vi.useFakeTimers();
    setVisibility('visible');
    llamadas = 0;
  });

  afterEach(() => {
    ar?.destroy();
    vi.useRealTimers();
  });

  it('el intervalo configurable es de 30 s', () => {
    expect(AUTO_REFRESH_INTERVAL_MS).toBe(30000);
  });

  it('consulta la API cada 30 s y registra la hora de actualización', () => {
    ar = new AutoRefresh({ load: () => { llamadas++; return of(1); } });
    ar.start();
    expect(llamadas).toBe(0);
    vi.advanceTimersByTime(30000);
    expect(llamadas).toBe(1);
    vi.advanceTimersByTime(60000);
    expect(llamadas).toBe(3);
    expect(ar.lastUpdated()).not.toBeNull();
    expect(ar.label()).toMatch(/^Actualizado automáticamente hace \d+s · \d{2}:\d{2}:\d{2}$/);
  });

  it('no solapa consultas: omite el ciclo si la anterior sigue en curso', () => {
    const pendiente = new Subject<number>();
    ar = new AutoRefresh({ load: () => { llamadas++; return pendiente; } });
    ar.start();
    vi.advanceTimersByTime(30000);
    vi.advanceTimersByTime(30000);
    vi.advanceTimersByTime(30000);
    expect(llamadas).toBe(1);
    pendiente.next(1);
    pendiente.complete();
    vi.advanceTimersByTime(30000);
    expect(llamadas).toBe(2);
  });

  it('al destruir limpia los temporizadores y no vuelve a consultar', () => {
    ar = new AutoRefresh({ load: () => { llamadas++; return of(1); } });
    ar.start();
    vi.advanceTimersByTime(30000);
    ar.destroy();
    vi.advanceTimersByTime(120000);
    expect(llamadas).toBe(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('se pausa con la pestaña oculta y refresca de inmediato al volver', () => {
    ar = new AutoRefresh({ load: () => { llamadas++; return of(1); } });
    ar.start();
    setVisibility('hidden');
    vi.advanceTimersByTime(120000);
    expect(llamadas).toBe(0);
    setVisibility('visible');
    expect(llamadas).toBe(1);
  });

  it('ante un error conserva el estado, marca failed y se recupera en el siguiente ciclo', () => {
    let falla = true;
    const errores: boolean[] = [];
    ar = new AutoRefresh({
      load: () => (falla ? throwError(() => ({ status: 500 })) : of(1)),
      onError: (_e, silent) => errores.push(silent)
    });
    ar.start();
    vi.advanceTimersByTime(30000);
    expect(ar.failed()).toBe(true);
    expect(errores).toEqual([true]);
    falla = false;
    vi.advanceTimersByTime(30000);
    expect(ar.failed()).toBe(false);
  });

  it('ante un 401 deja de consultar hasta restart()', () => {
    ar = new AutoRefresh({ load: () => { llamadas++; return throwError(() => ({ status: 401 })); } });
    ar.start();
    vi.advanceTimersByTime(30000);
    expect(ar.stopped()).toBe(true);
    vi.advanceTimersByTime(120000);
    expect(llamadas).toBe(1);
    ar.restart();
    expect(llamadas).toBe(2);
  });

  it('restart() cancela una consulta en curso y usa la nueva (cambio de empresa)', () => {
    const viejo = new Subject<string>();
    const nuevo = new Subject<string>();
    const usados = [viejo, nuevo];
    ar = new AutoRefresh({ load: () => { llamadas++; return usados.shift()!; } });
    ar.refreshNow({ manual: true });
    ar.restart();
    expect(llamadas).toBe(2);
    viejo.next('tenant-viejo');
    expect(ar.lastUpdated()).toBeNull();
    nuevo.next('tenant-nuevo');
    nuevo.complete();
    expect(ar.lastUpdated()).not.toBeNull();
  });
});
