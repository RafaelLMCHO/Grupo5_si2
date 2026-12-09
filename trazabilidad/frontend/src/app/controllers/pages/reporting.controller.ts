import { Component, OnDestroy, OnInit, effect, inject, signal, untracked } from '@angular/core';
import { forkJoin, tap } from 'rxjs';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ReportingService } from '../services/reporting.service';
import { ReporteResumen, ReporteTrazabilidad, DashboardResponse } from '../../models/sprint4.model';
import { AnalyticsPanelController } from './analytics-panel.controller';
import { AuthService } from '../services/auth.service';
import { AutoRefresh } from '../shared/auto-refresh';

@Component({
  selector: 'app-reporting',
  standalone: true,
  imports: [CommonModule, RouterLink, AnalyticsPanelController],
  templateUrl: '../../views/pages/reporting.view.html',
  styleUrls: ['../../views/pages/sales-management.view.css']
})
export class ReportingController implements OnInit, OnDestroy {
  private service = inject(ReportingService);
  private auth = inject(AuthService);

  resumen = signal<ReporteResumen | null>(null);
  trazabilidad = signal<ReporteTrazabilidad | null>(null);
  dashboard = signal<DashboardResponse | null>(null);
  isLoading = signal(false);
  errorMessage = signal<string | null>(null);
  successMessage = signal<string | null>(null);

  /** Actualización automática silenciosa cada 30 s (ver AutoRefresh). */
  readonly refresh = new AutoRefresh({
    load: () => forkJoin({
      resumen: this.service.getSummary(),
      trazabilidad: this.service.getTraceability(),
      dashboard: this.service.getDashboard()
    }).pipe(tap(r => {
      // Las señales se actualizan solo cuando llega la respuesta completa.
      this.resumen.set(r.resumen);
      this.trazabilidad.set(r.trazabilidad);
      this.dashboard.set(r.dashboard);
      this.errorMessage.set(null);
      this.isLoading.set(false);
    })),
    onError: (e, silent) => {
      this.isLoading.set(false);
      // Ciclo automático: se conservan los últimos datos y solo se avisa discretamente.
      if (!silent) this.fail(e);
    }
  });

  private firstToken = true;
  private tokenWatcher = effect(() => {
    this.auth.token();
    if (this.firstToken) { this.firstToken = false; return; }
    // Cambio de empresa (superadmin) o reingreso: usar el token nuevo y refrescar ya.
    if (this.auth.token()) untracked(() => this.refresh.restart());
  });

  ngOnInit(): void {
    this.loadAll();
    this.refresh.start();
  }

  ngOnDestroy(): void {
    this.refresh.destroy();
  }

  /** Botón «Recargar»: fuerza una consulta (muestra «Generando reportes…»). */
  loadAll(): void {
    this.isLoading.set(true);
    this.refresh.refreshNow({ manual: true });
  }

  downloadPdf(): void {
    this.service.downloadPdf().subscribe({
      next: blob => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'reporte-trazabilidad.pdf';
        a.click();
        URL.revokeObjectURL(url);
        this.successMessage.set('Reporte PDF descargado (CU-035)');
      },
      error: e => this.fail(e)
    });
  }

  entries(obj: Record<string, number> | null | undefined): Array<{ key: string; value: number }> {
    if (!obj) return [];
    return Object.entries(obj).map(([key, value]) => ({ key, value }));
  }

  private fail(e: any): void {
    this.errorMessage.set(e?.error?.detail ?? 'No se pudo cargar el reporte');
  }
}
