import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { RepairService } from '../services/repair.service';
import { AfterSalesService } from '../services/after-sales.service';
import { AuthService } from '../services/auth.service';
import { PaginationBarController } from '../shared/pagination-bar.controller';
import { UnitAutocompleteController } from '../shared/unit-autocomplete.controller';
import { formatBoliviaDate, formatDateOnly } from '../shared/date-format';
import { EstadoOrdenServicio, OrdenServicio, PASOS_ORDEN } from '../../models/repair.model';

type AvisoGarantia = { tipo: 'vigente' | 'sin' | 'desconocida'; texto: string } | null;

@Component({
  selector: 'app-repair-management',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, PaginationBarController, UnitAutocompleteController],
  templateUrl: '../../views/pages/repair-management.view.html',
  styleUrls: ['../../views/pages/repair-management.view.css']
})
export class RepairManagementController implements OnInit {
  private repairService = inject(RepairService);
  private afterSales = inject(AfterSalesService);
  private authService = inject(AuthService);

  ordenes = signal<OrdenServicio[]>([]);
  total = signal<number>(0);
  isLoading = signal<boolean>(false);
  hasError = signal<boolean>(false);

  filtroEstado = signal<string>('');
  filtroGarantia = signal<string>('');
  filtroBusqueda = signal<string>('');
  filtroDesde = signal<string>('');
  filtroHasta = signal<string>('');
  currentPage = signal<number>(1);
  pageSize = signal<number>(20);

  errorMessage = signal<string>('');
  successMessage = signal<string>('');

  // Nueva orden
  isCreateOpen = signal<boolean>(false);
  isSaving = signal<boolean>(false);
  createError = signal<string>('');
  idunidadSeleccionada = signal<number | null>(null);
  avisoGarantia = signal<AvisoGarantia>(null);
  formCrear = { descripcionfalla: '', fechaestimada: '' };

  // Detalle
  detalle = signal<OrdenServicio | null>(null);
  detalleError = signal<string>('');
  formPaso = { diagnostico: '', costousd: null as number | null, fechaentrega: '' };
  formRepuesto = { descripcion: '', numeroserierepuesto: '', cantidad: 1, costounitariousd: null as number | null };

  readonly pasos = PASOS_ORDEN;
  readonly fecha = formatDateOnly;
  readonly fechaHora = (v: string | null | undefined) => formatBoliviaDate(v, true);

  private readonly siguiente: Record<string, EstadoOrdenServicio | null> = {
    recibido: 'en_diagnostico',
    en_diagnostico: 'en_reparacion',
    en_reparacion: 'listo',
    listo: 'entregado',
    entregado: null,
    rechazado: null
  };

  /** Auditor solo lee; los demás roles autorizados gestionan. */
  canWrite(): boolean {
    const roles = this.authService.currentUser()?.roles || [];
    return ['SuperAdministrador', 'AdministradorEmpresa', 'GestorOperaciones', 'GestorVentasPostventa']
      .some(r => roles.includes(r));
  }

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.isLoading.set(true);
    this.hasError.set(false);
    this.errorMessage.set('');
    this.repairService.list({
      estado: this.filtroEstado(),
      cubiertagarantia: this.filtroGarantia(),
      q: this.filtroBusqueda(),
      desde: this.filtroDesde(),
      hasta: this.filtroHasta(),
      skip: (this.currentPage() - 1) * this.pageSize(),
      limit: this.pageSize()
    }).subscribe({
      next: (res) => {
        this.ordenes.set(res.items);
        this.total.set(res.total);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.ordenes.set([]);
        this.total.set(0);
        this.hasError.set(true);
        this.isLoading.set(false);
        this.errorMessage.set(this.mensajeError(err, 'No se pudo cargar las órdenes de servicio.'));
      }
    });
  }

  aplicarFiltros(): void {
    this.currentPage.set(1);
    this.cargar();
  }

  limpiarFiltros(): void {
    this.filtroEstado.set('');
    this.filtroGarantia.set('');
    this.filtroBusqueda.set('');
    this.filtroDesde.set('');
    this.filtroHasta.set('');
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

  // ---- Nueva orden ----
  openCreate(): void {
    this.formCrear = { descripcionfalla: '', fechaestimada: '' };
    this.idunidadSeleccionada.set(null);
    this.avisoGarantia.set(null);
    this.createError.set('');
    this.isCreateOpen.set(true);
  }

  closeCreate(): void {
    this.isCreateOpen.set(false);
  }

  /** Al elegir la unidad se consulta si tiene garantía vigente (solo informativo; el backend la detecta al crear). */
  onUnidadSeleccionada(idunidad: number | null): void {
    this.idunidadSeleccionada.set(idunidad);
    this.avisoGarantia.set(null);
    if (!idunidad) return;
    this.afterSales.getWarrantyByUnit(idunidad).subscribe({
      next: (g) => this.avisoGarantia.set(g.vigente
        ? { tipo: 'vigente', texto: `Garantía vigente hasta el ${formatDateOnly(g.fechafin)} (${g.proveedor || 'proveedor no indicado'}). La reparación no tendrá costo para el cliente.` }
        : { tipo: 'sin', texto: `La garantía venció el ${formatDateOnly(g.fechafin)}. La reparación tendrá costo.` }),
      error: (err) => this.avisoGarantia.set(err?.status === 404
        ? { tipo: 'sin', texto: 'La unidad no tiene garantía registrada. La reparación tendrá costo.' }
        : { tipo: 'desconocida', texto: 'No se pudo consultar la garantía ahora; el sistema la detectará al registrar la orden.' })
    });
  }

  guardarOrden(): void {
    const idunidad = this.idunidadSeleccionada();
    if (!idunidad) {
      this.createError.set('Seleccione la unidad que ingresa a servicio técnico.');
      return;
    }
    if (this.formCrear.descripcionfalla.trim().length < 5) {
      this.createError.set('Describa la falla reportada (mínimo 5 caracteres).');
      return;
    }
    this.isSaving.set(true);
    this.createError.set('');
    this.repairService.create({
      idunidad,
      descripcionfalla: this.formCrear.descripcionfalla.trim(),
      fechaestimada: this.formCrear.fechaestimada ? `${this.formCrear.fechaestimada}T23:59:00` : null
    }).subscribe({
      next: (orden) => {
        this.isSaving.set(false);
        this.closeCreate();
        this.mostrarExito(`Orden ${orden.codigoorden} registrada${orden.cubiertagarantia ? ' (cubierta por garantía)' : ''}.`);
        this.currentPage.set(1);
        this.cargar();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.createError.set(this.mensajeError(err, 'No se pudo registrar la orden.'));
      }
    });
  }

  // ---- Detalle ----
  abrirDetalle(orden: OrdenServicio): void {
    this.detalleError.set('');
    this.repairService.get(orden.idorden).subscribe({
      next: (o) => this.mostrarDetalle(o),
      error: (err) => this.errorMessage.set(this.mensajeError(err, 'No se pudo abrir la orden.'))
    });
  }

  private mostrarDetalle(o: OrdenServicio): void {
    this.detalle.set(o);
    this.formPaso = { diagnostico: o.diagnostico || '', costousd: null, fechaentrega: this.ahoraLocalIso() };
    this.formRepuesto = { descripcion: '', numeroserierepuesto: '', cantidad: 1, costounitariousd: null };
  }

  cerrarDetalle(): void {
    this.detalle.set(null);
  }

  /** Índice del paso actual para pintar el indicador (rechazado = -1). */
  indicePaso(estado: string): number {
    return this.pasos.findIndex(p => p.estado === estado);
  }

  siguienteEstado(orden: OrdenServicio): EstadoOrdenServicio | null {
    return this.siguiente[orden.estado] ?? null;
  }

  puedeRechazar(orden: OrdenServicio): boolean {
    return orden.estado === 'recibido' || orden.estado === 'en_diagnostico';
  }

  etiquetaEstado(estado: string): string {
    return this.pasos.find(p => p.estado === estado)?.etiqueta ?? (estado === 'rechazado' ? 'Rechazado' : estado);
  }

  estaAbierta(orden: OrdenServicio): boolean {
    return orden.estado !== 'entregado' && orden.estado !== 'rechazado';
  }

  /** Qué dato pide el backend en cada paso: diagnóstico al salir de diagnóstico, fecha al entregar. */
  pideDiagnostico(orden: OrdenServicio, destino: string): boolean {
    return orden.estado === 'en_diagnostico' && (destino === 'en_reparacion' || destino === 'rechazado');
  }

  cambiarEstado(destino: EstadoOrdenServicio): void {
    const orden = this.detalle();
    if (!orden) return;
    this.detalleError.set('');
    if (this.pideDiagnostico(orden, destino) && !this.formPaso.diagnostico.trim()) {
      this.detalleError.set('Escriba el diagnóstico antes de continuar.');
      return;
    }
    if (destino === 'entregado' && !this.formPaso.fechaentrega) {
      this.detalleError.set('Indique la fecha de entrega.');
      return;
    }
    this.isSaving.set(true);
    this.repairService.changeStatus(orden.idorden, {
      estado: destino as any,
      diagnostico: this.formPaso.diagnostico.trim() || null,
      costousd: !orden.cubiertagarantia && this.formPaso.costousd !== null ? this.formPaso.costousd : null,
      fechaentrega: destino === 'entregado' ? `${this.formPaso.fechaentrega}:00` : null
    }).subscribe({
      next: (o) => {
        this.isSaving.set(false);
        this.mostrarDetalle(o);
        this.mostrarExito(`Orden ${o.codigoorden}: ${this.etiquetaEstado(o.estado)}.`);
        this.cargar();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.detalleError.set(this.mensajeError(err, 'No se pudo cambiar el estado.'));
      }
    });
  }

  agregarRepuesto(): void {
    const orden = this.detalle();
    if (!orden) return;
    if (this.formRepuesto.descripcion.trim().length < 2 || this.formRepuesto.costounitariousd === null || this.formRepuesto.costounitariousd < 0) {
      this.detalleError.set('Indique la descripción y el costo unitario del repuesto.');
      return;
    }
    this.detalleError.set('');
    this.repairService.addPart(orden.idorden, {
      descripcion: this.formRepuesto.descripcion.trim(),
      numeroserierepuesto: this.formRepuesto.numeroserierepuesto.trim() || null,
      cantidad: Number(this.formRepuesto.cantidad) || 1,
      costounitariousd: Number(this.formRepuesto.costounitariousd)
    }).subscribe({
      next: (o) => { this.mostrarDetalle(o); this.cargar(); },
      error: (err) => this.detalleError.set(this.mensajeError(err, 'No se pudo agregar el repuesto.'))
    });
  }

  quitarRepuesto(idrepuesto: number): void {
    const orden = this.detalle();
    if (!orden) return;
    this.repairService.removePart(orden.idorden, idrepuesto).subscribe({
      next: (o) => { this.mostrarDetalle(o); this.cargar(); },
      error: (err) => this.detalleError.set(this.mensajeError(err, 'No se pudo quitar el repuesto.'))
    });
  }

  copiarHash(hash: string): void {
    navigator.clipboard?.writeText(hash).then(
      () => this.mostrarExito('Hash copiado al portapapeles.'),
      () => this.errorMessage.set('No se pudo copiar el hash.')
    );
  }

  abreviar(hash: string): string {
    return hash.length > 20 ? `${hash.slice(0, 10)}...${hash.slice(-6)}` : hash;
  }

  /** Fecha y hora actual de Bolivia como yyyy-MM-ddTHH:mm (valor de un input datetime-local). */
  ahoraLocalIso(): string {
    const f = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/La_Paz', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).format(new Date());
    return f.replace(' ', 'T');
  }

  private mostrarExito(mensaje: string): void {
    this.successMessage.set(mensaje);
    setTimeout(() => this.successMessage.set(''), 5000);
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
