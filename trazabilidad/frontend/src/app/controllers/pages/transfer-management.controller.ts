import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TransferService } from '../services/transfer.service';
import { AuthService } from '../services/auth.service';
import { PaginationBarController } from '../shared/pagination-bar.controller';
import { UnitAutocompleteController } from '../shared/unit-autocomplete.controller';
import { formatBoliviaDate } from '../shared/date-format';
import { Propietario, Transferencia } from '../../models/transfer.model';

@Component({
  selector: 'app-transfer-management',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, PaginationBarController, UnitAutocompleteController],
  templateUrl: '../../views/pages/transfer-management.view.html',
  styleUrls: ['../../views/pages/transfer-management.view.css']
})
export class TransferManagementController implements OnInit {
  private service = inject(TransferService);
  private authService = inject(AuthService);

  transferencias = signal<Transferencia[]>([]);
  total = signal(0);
  isLoading = signal(false);
  hasError = signal(false);
  filtroEstado = signal('');
  filtroBusqueda = signal('');
  currentPage = signal(1);
  pageSize = signal(20);
  errorMessage = signal('');
  successMessage = signal('');

  // Modal "Nueva transferencia"
  isCreateOpen = signal(false);
  isSaving = signal(false);
  createError = signal('');
  idunidadSeleccionada = signal<number | null>(null);
  duenoActual = signal<Propietario | null>(null);
  duenoAviso = signal('');
  nota = '';
  creada = signal<Transferencia | null>(null); // resultado: muestra el código

  // Historial de propietarios
  historialAbierto = signal(false);
  historialUnidad = signal<number | null>(null);
  historialTitulo = signal('');
  historial = signal<Propietario[]>([]);
  historialLoading = signal(false);
  historialError = signal('');

  readonly fechaHora = (v: string | null | undefined) => formatBoliviaDate(v, true);

  /** Auditor solo lee; el resto de roles autorizados puede crear y cancelar. */
  canWrite(): boolean {
    const roles = this.authService.currentUser()?.roles || [];
    return ['SuperAdministrador', 'AdministradorEmpresa', 'GestorVentasPostventa'].some(r => roles.includes(r));
  }

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.isLoading.set(true);
    this.hasError.set(false);
    this.errorMessage.set('');
    this.service.list({
      estado: this.filtroEstado(), q: this.filtroBusqueda(),
      skip: (this.currentPage() - 1) * this.pageSize(), limit: this.pageSize()
    }).subscribe({
      next: (res) => {
        this.transferencias.set(res.items);
        this.total.set(res.total);
        this.isLoading.set(false);
      },
      error: (err) => {
        this.transferencias.set([]);
        this.total.set(0);
        this.hasError.set(true);
        this.isLoading.set(false);
        this.errorMessage.set(this.mensajeError(err, 'No se pudo cargar el listado de transferencias.'));
      }
    });
  }

  aplicarFiltros(): void {
    this.currentPage.set(1);
    this.cargar();
  }

  limpiarFiltros(): void {
    this.filtroEstado.set('');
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

  // ---- Nueva transferencia ----
  openCreate(): void {
    this.idunidadSeleccionada.set(null);
    this.duenoActual.set(null);
    this.duenoAviso.set('');
    this.nota = '';
    this.createError.set('');
    this.creada.set(null);
    this.isCreateOpen.set(true);
  }

  closeCreate(): void {
    this.isCreateOpen.set(false);
  }

  /** Al elegir la unidad se consulta quién es su dueño actual (la fila "actual" del historial). */
  onUnidadSeleccionada(idunidad: number | null): void {
    this.idunidadSeleccionada.set(idunidad);
    this.duenoActual.set(null);
    this.duenoAviso.set('');
    if (!idunidad) return;
    this.service.owners(idunidad).subscribe({
      next: (res) => {
        const actual = res.items.find(p => p.actual) || null;
        this.duenoActual.set(actual);
        if (!actual) this.duenoAviso.set('La unidad aún no tiene un propietario registrado (no está vendida).');
      },
      error: (err) => this.duenoAviso.set(this.mensajeError(err, 'No se pudo consultar el propietario actual.'))
    });
  }

  guardar(): void {
    const idunidad = this.idunidadSeleccionada();
    if (!idunidad) {
      this.createError.set('Seleccione la unidad a transferir.');
      return;
    }
    this.isSaving.set(true);
    this.createError.set('');
    const dueno = this.duenoActual();
    this.service.create({
      idunidad,
      ...(dueno ? { idcedente: dueno.idcliente } : {}),
      ...(this.nota.trim() ? { nota: this.nota.trim() } : {})
    }).subscribe({
      next: (t) => {
        this.isSaving.set(false);
        this.creada.set(t);
        this.cargar();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.createError.set(this.mensajeError(err, 'No se pudo crear la transferencia.'));
      }
    });
  }

  cancelar(t: Transferencia): void {
    if (!window.confirm(`¿Cancelar la transferencia de la unidad ${t.numeroserie || '#' + t.idunidad}? El código dejará de servir.`)) return;
    this.service.cancel(t.idtransferencia).subscribe({
      next: () => {
        this.mostrarExito('Transferencia cancelada.');
        this.cargar();
      },
      error: (err) => this.errorMessage.set(this.mensajeError(err, 'No se pudo cancelar la transferencia.'))
    });
  }

  // ---- Historial de propietarios ----
  verHistorial(idunidad: number, titulo: string): void {
    this.historialUnidad.set(idunidad);
    this.historialTitulo.set(titulo);
    this.historial.set([]);
    this.historialError.set('');
    this.historialLoading.set(true);
    this.historialAbierto.set(true);
    this.service.owners(idunidad).subscribe({
      next: (res) => {
        this.historial.set(res.items);
        this.historialLoading.set(false);
      },
      error: (err) => {
        this.historialLoading.set(false);
        this.historialError.set(this.mensajeError(err, 'No se pudo cargar el historial de propietarios.'));
      }
    });
  }

  /** Desde el buscador de unidad del propio panel. */
  onUnidadHistorial(idunidad: number | null): void {
    if (idunidad) this.verHistorial(idunidad, `Unidad #${idunidad}`);
  }

  cerrarHistorial(): void {
    this.historialAbierto.set(false);
  }

  abrirHistorialBuscador(): void {
    this.historialUnidad.set(null);
    this.historialTitulo.set('');
    this.historial.set([]);
    this.historialError.set('');
    this.historialLoading.set(false);
    this.historialAbierto.set(true);
  }

  copiar(texto: string, mensaje: string): void {
    navigator.clipboard?.writeText(texto).then(
      () => this.mostrarExito(mensaje),
      () => this.errorMessage.set('No se pudo copiar al portapapeles.')
    );
  }

  abreviar(hash: string): string {
    return hash.length > 20 ? `${hash.slice(0, 10)}...${hash.slice(-6)}` : hash;
  }

  estadoLabel(estado: string): string {
    return estado.charAt(0).toUpperCase() + estado.slice(1);
  }

  private mostrarExito(msg: string): void {
    this.successMessage.set(msg);
    setTimeout(() => this.successMessage.set(''), 4000);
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
