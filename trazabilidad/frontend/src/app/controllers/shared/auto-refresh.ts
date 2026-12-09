import { computed, signal } from '@angular/core';
import { Observable, Subscription } from 'rxjs';

/** Intervalo único (ms) de la actualización automática de dashboards. */
export const AUTO_REFRESH_INTERVAL_MS = 30_000;

export interface AutoRefreshOptions {
  /** Consulta que, al llegar la respuesta, actualiza las señales del controlador. Debe completar. */
  load: () => Observable<unknown>;
  /** Se invoca ante un error; `silent` = ciclo automático (sin spinner ni vaciado de datos). */
  onError?: (error: unknown, silent: boolean) => void;
  /** Se invoca al terminar bien (manual o automático). */
  onSuccess?: () => void;
  intervalMs?: number;
}

/**
 * Actualización periódica silenciosa:
 *  - no solapa consultas (omite el ciclo si la anterior sigue en curso);
 *  - se pausa con la pestaña oculta y refresca al volver;
 *  - ante un error conserva los últimos datos y marca `failed`;
 *  - ante un 401 deja de consultar hasta `restart()` (nuevo token).
 * No depende de DI: el controlador la crea y llama `start()` / `destroy()`.
 */
export class AutoRefresh {
  readonly intervalMs: number;
  readonly lastUpdated = signal<Date | null>(null);
  readonly failed = signal(false);
  readonly stopped = signal(false);
  private readonly now = signal(Date.now());

  /** «Actualizado automáticamente hace Xs · hh:mm:ss» (vacío si aún no hubo carga). */
  readonly label = computed(() => {
    const last = this.lastUpdated();
    if (!last) return '';
    const secs = Math.max(0, Math.floor((this.now() - last.getTime()) / 1000));
    const hora = last.toLocaleTimeString('es-BO', {
      hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
      timeZone: 'America/La_Paz'
    });
    return `Actualizado automáticamente hace ${secs}s · ${hora}`;
  });

  private refreshTimer: ReturnType<typeof setInterval> | null = null;
  private tickTimer: ReturnType<typeof setInterval> | null = null;
  private subscription: Subscription | null = null;
  private inFlight = false;
  private started = false;

  private readonly onVisibility = () => {
    if (this.isVisible()) {
      this.now.set(Date.now());
      this.refreshNow();
    }
  };

  constructor(private readonly options: AutoRefreshOptions) {
    this.intervalMs = options.intervalMs ?? AUTO_REFRESH_INTERVAL_MS;
  }

  get running(): boolean {
    return this.inFlight;
  }

  start(): void {
    if (this.started) return;
    this.started = true;
    this.stopped.set(false);
    this.refreshTimer = setInterval(() => {
      if (this.isVisible()) this.refreshNow();
    }, this.intervalMs);
    this.tickTimer = setInterval(() => this.now.set(Date.now()), 1000);
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', this.onVisibility);
    }
  }

  /**
   * Consulta ahora. `manual` (botón / cambio de empresa) no se omite por 401 previo;
   * `force` cancela una consulta en curso (p. ej. cambió la empresa) y lanza una nueva.
   * Devuelve false si se omitió por solape o por estar detenido.
   */
  refreshNow(opts: { manual?: boolean; force?: boolean } = {}): boolean {
    const manual = opts.manual ?? false;
    if (this.inFlight) {
      if (!opts.force) return false;
      this.subscription?.unsubscribe();
      this.inFlight = false;
    }
    if (this.stopped() && !manual) return false;
    this.inFlight = true;
    const silent = !manual;
    this.subscription = this.options.load().subscribe({
      next: () => {
        this.lastUpdated.set(new Date());
        this.now.set(Date.now());
        this.failed.set(false);
        this.stopped.set(false);
        this.options.onSuccess?.();
      },
      error: (error: unknown) => {
        this.inFlight = false;
        this.failed.set(true);
        if ((error as { status?: number } | null)?.status === 401) this.stopped.set(true);
        this.options.onError?.(error, silent);
      },
      complete: () => {
        this.inFlight = false;
      }
    });
    return true;
  }

  /** Nuevo token (cambio de empresa / reingreso): reanuda y consulta de inmediato. */
  restart(): void {
    this.stopped.set(false);
    this.refreshNow({ manual: true, force: true });
  }

  destroy(): void {
    if (this.refreshTimer) clearInterval(this.refreshTimer);
    if (this.tickTimer) clearInterval(this.tickTimer);
    this.refreshTimer = null;
    this.tickTimer = null;
    this.subscription?.unsubscribe();
    this.subscription = null;
    this.inFlight = false;
    this.started = false;
    if (typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', this.onVisibility);
    }
  }

  private isVisible(): boolean {
    return typeof document === 'undefined' || document.visibilityState === 'visible';
  }
}
