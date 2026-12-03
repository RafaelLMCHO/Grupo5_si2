import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { StolenDeviceService } from '../services/stolen-device.service';
import { AuthService } from '../services/auth.service';
import { PaginationBarController } from '../shared/pagination-bar.controller';
import { UnitAutocompleteController } from '../shared/unit-autocomplete.controller';
import { formatBoliviaDate, formatDateOnly, todayBoliviaIso } from '../shared/date-format';
import { ReporteRobo, TipoReporteRobo } from '../../models/stolen-device.model';

@Component({
  selector: 'app-stolen-device-management',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, PaginationBarController, UnitAutocompleteController],
  templateUrl: '../../views/pages/stolen-device-management.view.html',
  styleUrls: ['../../views/pages/stolen-device-management.view.css']
})
export class StolenDeviceManagementController implements OnInit {
  private stolenService = inject(StolenDeviceService);
  private authService = inject(AuthService);

  reportes = signal<ReporteRobo[]>([]);
  total = signal<number>(0);
  isLoading = signal<boolean>(false);
  hasError = signal<boolean>(false);

  filtroEstado = signal<string>('');
  filtroTipo = signal<string>('');
  filtroBusqueda = signal<string>('');
  currentPage = signal<number>(1);
  pageSize = signal<number>(20);

  errorMessage = signal<string>('');
  successMessage = signal<string>('');

  // Modal "Nuevo reporte"
  isCreateOpen = signal<boolean>(false);
  isSaving = signal<boolean>(false);
  createError = signal<string>('');
  modoIdentificacion = signal<'unidad' | 'manual'>('unidad');
  idunidadSeleccionada = signal<number | null>(null);
  hoyIso = todayBoliviaIso();
  form = this.formVacio();

  // Modal "Resolver"
  reporteAResolver = signal<ReporteRobo | null>(null);
  resolverEstado = signal<'recuperado' | 'descartado'>('recuperado');
  resolverObservacion = signal<string>('');
  resolverError = signal<string>('');

  readonly fecha = formatDateOnly;
  readonly fechaHora = (v: string | null | undefined) => formatBoliviaDate(v, true);

  /** Auditor solo lee; los demás roles autorizados pueden crear y resolver. */
  canWrite(): boolean {
    const roles = this.authService.currentUser()?.roles || [];
    return ['SuperAdministrador', 'AdministradorEmpresa', 'GestorOperaciones', 'GestorVentasPostventa']
      .some(r => roles.includes(r));
  }

  ngOnInit(): void {
    this.cargar();
  }

  private formVacio() {
    return {
      tipo: 'robo' as TipoReporteRobo,
      imei: '',
      numeroserie: '',
      fechahecho: '',
      lugar: '',
      descripcion: '',
      numerodenuncia: ''
    };
  }

  cargar(): void {
    this.isLoading.set(true);
    this.hasError.set(false);
    this.errorMessage.set('');
    this.stolenService.list({
      estado: this.filtroEstado(),
      tipo: this.filtroTipo(),
      q: this.filtroBusqueda(),
      skip: (this.currentPage() - 1) * this.pageSize(),
      limit: this.pageSize()
    }).subscribe({
      next: (res) => {
        this.reportes.set(res.items);
        this.total.set(res.total);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.reportes.set([]);
        this.total.set(0);
        this.hasError.set(true);
        this.isLoading.set(false);
        this.errorMessage.set(this.mensajeError(err, 'No se pudo cargar el listado de reportes.'));
      }
    });
  }

  aplicarFiltros(): void {
    this.currentPage.set(1);
    this.cargar();
  }

  limpiarFiltros(): void {
    this.filtroEstado.set('');
    this.filtroTipo.set('');
    this.filtroBusqueda.set('');
    this.aplicarFiltros();
  }

  onPageChange(page: number): void {
    this.currentPage.set(page);
    this.cargar();
  }

  onPageSizeChange(size: number): void {
    this.pageSize.set(size);
    this.currentPage.set(1);
    this.cargar();
  }

  // ---- Nuevo reporte ----
  openCreate(): void {
    this.form = this.formVacio();
    this.modoIdentificacion.set('unidad');
    this.idunidadSeleccionada.set(null);
    this.createError.set('');
    this.isCreateOpen.set(true);
  }

  closeCreate(): void {
    this.isCreateOpen.set(false);
  }

  guardarReporte(): void {
    const porUnidad = this.modoIdentificacion() === 'unidad';
    const idunidad = porUnidad ? this.idunidadSeleccionada() : null;
    const imei = porUnidad ? '' : this.form.imei.trim();
    const serie = porUnidad ? '' : this.form.numeroserie.trim();

    if (!idunidad && !imei && !serie) {
      this.createError.set('Seleccione una unidad o indique el IMEI o el número de serie del equipo.');
      return;
    }
    if (!this.form.fechahecho) {
      this.createError.set('La fecha del hecho es obligatoria.');
      return;
    }
    if (this.form.fechahecho > this.hoyIso) {
      this.createError.set('La fecha del hecho no puede estar en el futuro.');
      return;
    }
    this.isSaving.set(true);
    this.createError.set('');
    this.stolenService.create({
      tipo: this.form.tipo,
      idunidad,
      imei: imei || null,
      numeroserie: serie || null,
      fechahecho: this.form.fechahecho,
      lugar: this.form.lugar.trim() || null,
      descripcion: this.form.descripcion.trim() || null,
      numerodenuncia: this.form.numerodenuncia.trim() || null
    }).subscribe({
      next: () => {
        this.isSaving.set(false);
        this.closeCreate();
        this.mostrarExito('Reporte registrado. El dispositivo queda bloqueado para venta y transferencia.');
        this.currentPage.set(1);
        this.cargar();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.createError.set(this.mensajeError(err, 'No se pudo registrar el reporte.'));
      }
    });
  }

  // ---- Resolver ----
  openResolver(reporte: ReporteRobo): void {
    this.reporteAResolver.set(reporte);
    this.resolverEstado.set('recuperado');
    this.resolverObservacion.set('');
    this.resolverError.set('');
  }

  closeResolver(): void {
    this.reporteAResolver.set(null);
  }

  confirmarResolver(): void {
    const reporte = this.reporteAResolver();
    if (!reporte) return;
    if (this.resolverObservacion().trim().length < 3) {
      this.resolverError.set('Escriba una observación de al menos 3 caracteres.');
      return;
    }
    this.isSaving.set(true);
    this.stolenService.resolve(reporte.idreporte, {
      estado: this.resolverEstado(),
      observacion: this.resolverObservacion().trim()
    }).subscribe({
      next: () => {
        this.isSaving.set(false);
        this.closeResolver();
        this.mostrarExito('Reporte resuelto correctamente.');
        this.cargar();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.resolverError.set(this.mensajeError(err, 'No se pudo resolver el reporte.'));
      }
    });
  }

  tipoLabel(tipo: string): string {
    return tipo === 'robo' ? 'Robo' : 'Pérdida';
  }

  estadoLabel(estado: string): string {
    return estado === 'activo' ? 'Activo' : estado === 'recuperado' ? 'Recuperado' : 'Descartado';
  }

  private mostrarExito(mensaje: string): void {
    this.successMessage.set(mensaje);
    setTimeout(() => this.successMessage.set(''), 5000);
  }

  /** Muestra el detalle del backend en español (texto simple o lista de validaciones 422). */
  private mensajeError(err: any, porDefecto: string): string {
    const detalle = err?.error?.detail;
    if (typeof detalle === 'string') return detalle;
    if (Array.isArray(detalle) && detalle.length) {
      return detalle.map((d: any) => String(d?.msg || '').replace(/^Value error, /, '')).filter(Boolean).join(' ');
    }
    return porDefecto;
  }
}
