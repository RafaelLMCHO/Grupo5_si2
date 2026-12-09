import { TestBed } from '@angular/core/testing';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { of, throwError } from 'rxjs';
import { provideRouter } from '@angular/router';
import { signal } from '@angular/core';
import { ReportingController } from './reporting.controller';
import { ReportingService } from '../services/reporting.service';
import { AuthService } from '../services/auth.service';

describe('ReportingController · auto-actualización', () => {
  const token = signal<string | null>('t1');
  let getSummary: ReturnType<typeof vi.fn>;
  let falla = false;

  beforeEach(async () => {
    vi.useFakeTimers();
    falla = false;
    getSummary = vi.fn(() => (falla ? throwError(() => ({ status: 500 })) : of({ idtenant: 1, totalunidades: 5 })));
    await TestBed.configureTestingModule({
      imports: [ReportingController],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { token } },
        {
          provide: ReportingService,
          useValue: {
            getSummary,
            getTraceability: () => of({}),
            getDashboard: () => of({})
          }
        }
      ]
    }).compileComponents();
  });

  afterEach(() => vi.useRealTimers());

  it('carga al iniciar, refresca cada 30 s sin vaciar datos y se detiene al destruir', () => {
    const fixture = TestBed.createComponent(ReportingController);
    fixture.detectChanges();
    expect(getSummary).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(30000);
    expect(getSummary).toHaveBeenCalledTimes(2);

    falla = true;
    vi.advanceTimersByTime(30000);
    expect(getSummary).toHaveBeenCalledTimes(3);
    expect(fixture.componentInstance.resumen()).not.toBeNull(); // conserva últimos datos
    expect(fixture.componentInstance.refresh.failed()).toBe(true);
    expect(fixture.componentInstance.isLoading()).toBe(false);

    fixture.destroy();
    vi.advanceTimersByTime(120000);
    expect(getSummary).toHaveBeenCalledTimes(3);
  });

  it('al cambiar el token (cambio de empresa) refresca de inmediato', () => {
    const fixture = TestBed.createComponent(ReportingController);
    fixture.detectChanges();
    expect(getSummary).toHaveBeenCalledTimes(1);
    token.set('t2');
    TestBed.flushEffects?.();
    fixture.detectChanges();
    expect(getSummary).toHaveBeenCalledTimes(2);
  });
});
