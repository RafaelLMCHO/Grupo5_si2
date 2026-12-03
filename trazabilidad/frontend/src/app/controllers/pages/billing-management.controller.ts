import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { BillingService } from '../services/billing.service';
import { TenantService } from '../services/tenant.service';
import { AuthService } from '../services/auth.service';
import { PaginationBarController } from '../shared/pagination-bar.controller';
import { Factura, HistorialFacturacionResponse } from '../../models/sprint4.model';
import { formatBoliviaDate } from '../shared/date-format';

@Component({
  selector: 'app-billing-management',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, PaginationBarController],
  templateUrl: '../../views/pages/billing-management.view.html',
  styleUrls: ['../../views/pages/sales-management.view.css']
})
export class BillingManagementController implements OnInit {
  private service = inject(BillingService);
  private tenantService = inject(TenantService);
  private authService = inject(AuthService);

  facturas = this.service.facturasSignal;
  totalFacturas = this.service.facturasTotalSignal;
  notificaciones = this.service.notificacionesSignal;
  isLoading = this.service.loadingSignal;
  tenants = this.tenantService.tenantsSignal;

  selectedTenantId = signal<number | undefined>(undefined);
  isSuperAdmin = computed(() =>
    (this.authService.currentUser()?.roles || []).includes('SuperAdministrador')
  );
  currentPage = signal<number>(1);
  pageSize = signal<number>(50);

  activeTab = signal<'facturas' | 'historial' | 'notificaciones'>('facturas');
  historial = signal<HistorialFacturacionResponse | null>(null);
  errorMessage = signal<string | null>(null);
  successMessage = signal<string | null>(null);

  invoiceForm = {
    idsuscripcion: 0 as number | null,
    numero: '',
    fechavencimiento: '',
    moneda: 'USD',
    concepto: 'Suscripción mensual',
    cantidad: 1 as number,
    preciounitario: '49.00'
  };
  chargeTarget = signal<Factura | null>(null);
  chargeForm = { monto: '0.00', metodopago: 'transferencia', referencia: '' };
  processForm = { diasanticipacion: 7, incluirvencidas: true };
  pushForm = { titulo: '', contenido: '', enlaceaccion: '' };

  isInvoiceOpen = signal(false);
  isPushOpen = signal(false);

  ngOnInit(): void {
    const user = this.authService.currentUser();
    const activeId = user?.tenant?.idtenant ?? user?.tenant_id;
    if (activeId) {
      this.selectedTenantId.set(Number(activeId));
    }
    if (this.isSuperAdmin()) {
      this.tenantService.getTenants('', 0, 100).subscribe();
    }
    this.loadAll();
  }

  onTenantChange(tenantId: number | string): void {
    const id = Number(tenantId);
    this.selectedTenantId.set(id > 0 ? id : undefined);
    this.currentPage.set(1);
    this.loadAll();
  }

  onPageChange(page: number): void {
    this.currentPage.set(page);
    this.loadInvoicesOnly();
  }

  onPageSizeChange(size: number): void {
    this.pageSize.set(size);
    this.currentPage.set(1);
    this.loadInvoicesOnly();
  }

  private targetTenant(): number | undefined {
    return this.isSuperAdmin() ? this.selectedTenantId() : undefined;
  }

  private loadInvoicesOnly(): void {
    const skip = (this.currentPage() - 1) * this.pageSize();
    this.service.getInvoices('', skip, this.pageSize(), this.targetTenant()).subscribe({
      error: e => this.fail(e)
    });
  }

  loadAll(): void {
    this.errorMessage.set(null);
    const tid = this.targetTenant();
    const skip = (this.currentPage() - 1) * this.pageSize();
    this.service.getInvoices('', skip, this.pageSize(), tid).subscribe({ error: e => this.fail(e) });
    this.service.getNotifications(tid).subscribe({ error: e => this.fail(e) });
    this.service.getBillingHistory(tid).subscribe({
      next: r => this.historial.set(r),
      error: e => this.fail(e)
    });
  }

  setTab(tab: 'facturas' | 'historial' | 'notificaciones'): void { this.activeTab.set(tab); }

  formatFecha(iso: string | null | undefined): string {
    return formatBoliviaDate(iso);
  }

  private fail(e: any): void { this.errorMessage.set(e?.error?.detail ?? 'No se pudo completar la operación'); }
  private ok(msg: string): void { this.successMessage.set(msg); this.errorMessage.set(null); }

  onCreateInvoice(): void {
    this.service.createInvoice({
      idsuscripcion: this.invoiceForm.idsuscripcion || null,
      numero: this.invoiceForm.numero || null,
      fechavencimiento: this.invoiceForm.fechavencimiento,
      moneda: this.invoiceForm.moneda,
      items: [{
        concepto: this.invoiceForm.concepto,
        cantidad: Number(this.invoiceForm.cantidad),
        preciounitario: this.invoiceForm.preciounitario
      }]
    }).subscribe({
      next: () => { this.isInvoiceOpen.set(false); this.ok('Factura creada (CU-039)'); this.loadAll(); },
      error: e => this.fail(e)
    });
  }

  openCharge(f: Factura): void {
    this.chargeTarget.set(f);
    this.chargeForm = { monto: f.saldo, metodopago: 'transferencia', referencia: '' };
  }

  onCharge(): void {
    const f = this.chargeTarget();
    if (!f) return;
    this.service.registerCharge(f.idfactura, {
      monto: this.chargeForm.monto,
      metodopago: this.chargeForm.metodopago,
      referencia: this.chargeForm.referencia || null
    }).subscribe({
      next: () => { this.chargeTarget.set(null); this.ok('Cobro registrado (CU-039)'); this.loadAll(); },
      error: e => this.fail(e)
    });
  }

  processNotifications(): void {
    this.service.processNotifications({
      diasanticipacion: Number(this.processForm.diasanticipacion),
      incluirvencidas: this.processForm.incluirvencidas
    }, this.targetTenant()).subscribe({
      next: r => { this.ok(`Notificaciones procesadas (CU-040): ${r.enviadas}`); this.loadAll(); },
      error: e => this.fail(e)
    });
  }

  push(): void {
    this.service.pushNotification({
      titulo: this.pushForm.titulo,
      contenido: this.pushForm.contenido,
      enlaceaccion: this.pushForm.enlaceaccion || null
    }).subscribe({
      next: r => { this.isPushOpen.set(false); this.ok(`Push enviado a ${r.destinatarios} destinatario(s) (CU-005)`); },
      error: e => this.fail(e)
    });
  }
}
