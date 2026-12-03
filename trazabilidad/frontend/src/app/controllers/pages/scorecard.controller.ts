import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ScorecardService } from '../services/scorecard.service';
import { todayBoliviaIso } from '../shared/date-format';
import {
  FORMULA,
  SEMAFORO_TEXTO,
  ScorecardActor,
  ScorecardDetalle,
  Semaforo,
  TipoScorecard
} from '../../models/scorecard.model';

interface Factor { nombre: string; detalle: string; penalizacion: number; }

@Component({
  selector: 'app-scorecard',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: '../../views/pages/scorecard.view.html',
  styleUrls: ['../../views/pages/scorecard.view.css']
})
export class ScorecardController implements OnInit {
  private service = inject(ScorecardService);

  tipo = signal<TipoScorecard>('providers');
  items = signal<ScorecardActor[]>([]);
  isLoading = signal(false);
  hasError = signal(false);
  errorMessage = signal('');

  hoyIso = todayBoliviaIso();
  desde = signal<string>(this.haceUnAnio());
  hasta = signal<string>(this.hoyIso);
  busqueda = signal('');

  detalle = signal<ScorecardDetalle | null>(null);
  detalleLoading = signal(false);
  detalleError = signal('');

  readonly semaforoTexto = SEMAFORO_TEXTO;
  readonly umbrales = { verde: 80, amarillo: 60 };

  resumen = computed(() => {
    const lista = this.items();
    const cuenta: Record<Semaforo, number> = { verde: 0, amarillo: 0, rojo: 0, sin_datos: 0 };
    lista.forEach(i => cuenta[i.semaforo]++);
    const conPuntaje = lista.filter(i => i.puntaje !== null);
    const promedio = conPuntaje.length
      ? Math.round(conPuntaje.reduce((a, i) => a + (i.puntaje as number), 0) / conPuntaje.length)
      : null;
    return { cuenta, promedio, excluidos: lista.reduce((a, i) => a + i.registros_excluidos, 0) };
  });

  ngOnInit(): void {
    this.cargar();
  }

  private haceUnAnio(): string {
    const d = new Date(todayBoliviaIso() + 'T12:00:00');
    d.setFullYear(d.getFullYear() - 1);
    return d.toISOString().slice(0, 10);
  }

  cambiarTipo(t: TipoScorecard): void {
    if (this.tipo() === t) return;
    this.tipo.set(t);
    this.cerrarDetalle();
    this.cargar();
  }

  /** Devuelve un mensaje en español si el rango no es válido. */
  validarRango(): string {
    if (!this.desde() || !this.hasta()) return 'Indique las fechas "desde" y "hasta".';
    if (this.desde() > this.hasta()) return 'La fecha "desde" no puede ser posterior a "hasta".';
    if (this.hasta() > this.hoyIso) return 'No se permiten fechas futuras.';
    return '';
  }

  cargar(): void {
    const error = this.validarRango();
    if (error) {
      this.errorMessage.set(error);
      return;
    }
    this.isLoading.set(true);
    this.hasError.set(false);
    this.errorMessage.set('');
    this.service.list(this.tipo(), { desde: this.desde(), hasta: this.hasta(), q: this.busqueda() }).subscribe({
      next: (res) => {
        this.items.set(res.items);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.items.set([]);
        this.hasError.set(true);
        this.isLoading.set(false);
        this.errorMessage.set(this.mensajeError(err, 'No se pudo cargar el scorecard.'));
      }
    });
  }

  limpiar(): void {
    this.desde.set(this.haceUnAnio());
    this.hasta.set(this.hoyIso);
    this.busqueda.set('');
    this.cargar();
  }

  abrirDetalle(actor: ScorecardActor): void {
    this.detalle.set(null);
    this.detalleError.set('');
    this.detalleLoading.set(true);
    this.service.detail(this.tipo(), actor.idactor, { desde: this.desde(), hasta: this.hasta() }).subscribe({
      next: (d) => {
        this.detalle.set(d);
        this.detalleLoading.set(false);
      },
      error: (err) => {
        this.detalleLoading.set(false);
        this.detalleError.set(this.mensajeError(err, 'No se pudo cargar el detalle.'));
      }
    });
  }

  cerrarDetalle(): void {
    this.detalle.set(null);
    this.detalleError.set('');
    this.detalleLoading.set(false);
  }

  detalleAbierto(): boolean {
    return this.detalleLoading() || !!this.detalle() || !!this.detalleError();
  }

  /** Penalización que aporta cada factor (misma fórmula que el backend). */
  factores(a: ScorecardActor): Factor[] {
    const m = a.metricas;
    if (a.puntaje === null) return [];
    if (this.tipo() === 'providers') {
      const parc = (m.pct_recepciones_parciales ?? 0);
      const rech = (m.pct_compras_rechazadas ?? 0);
      const dias = (m.dias_promedio_recepcion ?? FORMULA.DIAS_TOLERADOS);
      return [
        { nombre: 'Recepciones parciales', detalle: `${this.pct(parc)} de las recepciones`, penalizacion: FORMULA.PESO_PARCIALES * parc },
        { nombre: 'Compras rechazadas', detalle: `${this.pct(rech)} de las compras`, penalizacion: FORMULA.PESO_RECHAZADAS * rech },
        { nombre: 'Demora de recepción', detalle: `${dias.toFixed(1)} días promedio (tolerancia ${FORMULA.DIAS_TOLERADOS})`,
          penalizacion: Math.min(FORMULA.TOPE_DEMORA, Math.max(0, dias - FORMULA.DIAS_TOLERADOS) * FORMULA.PENAL_DIA_DEMORA) }
      ];
    }
    const aTiempo = (m.pct_entregas_a_tiempo ?? 0);
    const retraso = (m.retraso_promedio_dias ?? 0);
    const inc = (m.incidentes_por_envio ?? 0);
    return [
      { nombre: 'Entregas fuera de plazo', detalle: `${this.pct(1 - aTiempo)} de los envíos`, penalizacion: FORMULA.PESO_NO_A_TIEMPO * (1 - aTiempo) },
      { nombre: 'Retraso promedio', detalle: `${retraso.toFixed(1)} días en los envíos tardíos`, penalizacion: Math.min(FORMULA.TOPE_RETRASO, retraso * FORMULA.PENAL_DIA_RETRASO) },
      { nombre: 'Incidentes de transporte', detalle: `${m.incidentes ?? 0} incidentes (${inc.toFixed(2)} por envío)`, penalizacion: Math.min(FORMULA.TOPE_INCIDENTES, inc * FORMULA.PENAL_INCIDENTES) }
    ];
  }

  /** Línea de tendencia en SVG (sin dependencias); los meses sin datos cortan la línea. */
  grafico = computed(() => {
    const d = this.detalle();
    if (!d) return null;
    const W = 600, H = 180, PX = 30, PY = 15;
    const n = d.tendencia.length;
    const x = (i: number) => PX + (n <= 1 ? (W - 2 * PX) / 2 : (i * (W - 2 * PX)) / (n - 1));
    const y = (v: number) => H - PY - (v / 100) * (H - 2 * PY);
    const puntos = d.tendencia.map((p, i) => ({ x: x(i), y: p.puntaje === null ? null : y(p.puntaje), mes: p.mes, val: p.puntaje, semaforo: p.semaforo }));
    let path = '';
    let abierto = false;
    puntos.forEach(p => {
      if (p.y === null) { abierto = false; return; }
      path += `${abierto ? 'L' : 'M'}${p.x.toFixed(1)},${p.y.toFixed(1)} `;
      abierto = true;
    });
    const guias = [0, 60, 80, 100].map(v => ({ v, y: y(v) }));
    return { W, H, path: path.trim(), puntos, guias, etiquetas: puntos.filter((_, i) => i % Math.max(1, Math.ceil(n / 6)) === 0 || i === n - 1) };
  });

  pct(v: number | null | undefined): string {
    return v === null || v === undefined ? '—' : `${(v * 100).toFixed(0)}%`;
  }

  num(v: number | null | undefined, dec = 1): string {
    return v === null || v === undefined ? '—' : v.toFixed(dec);
  }

  mesLabel(mes: string): string {
    const [y, m] = mes.split('-');
    return `${m}/${y.slice(2)}`;
  }

  private mensajeError(err: any, porDefecto: string): string {
    const detalle = err?.error?.detail;
    if (typeof detalle === 'string') return detalle;
    if (Array.isArray(detalle) && detalle.length) {
      return detalle.map((d: any) => String(d?.msg || '').replace(/^Value error, /, '')).filter(Boolean).join(' ');
    }
    return porDefecto;
  }
}
