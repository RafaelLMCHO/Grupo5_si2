import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { QuotasService } from '../services/quotas.service';
import { TenantService } from '../services/tenant.service';
import { AuthService } from '../services/auth.service';
import { CuotaDetalle } from '../../models/sprint4.model';
import { formatBoliviaDate } from '../shared/date-format';

@Component({
  selector: 'app-quotas-management',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: '../../views/pages/quotas-management.view.html',
  styleUrls: ['../../views/pages/sales-management.view.css']
})
export class QuotasManagementController implements OnInit {
  private service = inject(QuotasService);
  private tenantService = inject(TenantService);
  private authService = inject(AuthService);

  cuotas = this.service.cuotasSignal;
  isLoading = this.service.loadingSignal;
  tenants = this.tenantService.tenantsSignal;
  errorMessage = signal<string | null>(null);
  successMessage = signal<string | null>(null);
  selectedTenantId = signal<number | undefined>(undefined);
  isSuperAdmin = computed(() =>
    (this.authService.currentUser()?.roles || []).includes('SuperAdministrador')
  );

  concepto = 'reportesgenerados';
  cantidad = 1;
  readonly conceptos = ['reportesgenerados', 'unidadesregistradas', 'usuariosactivos'];

  ngOnInit(): void {
    const user = this.authService.currentUser();
    const activeId = user?.tenant?.idtenant ?? user?.tenant_id;
    if (activeId) {
      this.selectedTenantId.set(Number(activeId));
    }
    if (this.isSuperAdmin()) {
      this.tenantService.getTenants('', 0, 100).subscribe();
    }
    this.load();
  }

  onTenantChange(tenantId: number | string): void {
    const id = Number(tenantId);
    this.selectedTenantId.set(id > 0 ? id : undefined);
    this.load();
  }

  load(): void {
    this.errorMessage.set(null);
    this.service.getQuotas(this.isSuperAdmin() ? this.selectedTenantId() : undefined).subscribe({
      error: e => this.fail(e)
    });
  }

  consume(): void {
    this.service.consume({ concepto: this.concepto, cantidad: Number(this.cantidad) }).subscribe({
      next: () => {
        this.errorMessage.set(null);
        this.successMessage.set(`Cuota consumida: ${this.formatConcepto(this.concepto)} (CU-038)`);
      },
      error: e => this.fail(e)
    });
  }

  entries(limites: Record<string, CuotaDetalle> | null | undefined): Array<{ key: string; value: CuotaDetalle }> {
    if (!limites) return [];
    return Object.entries(limites).map(([key, value]) => ({ key, value }));
  }

  formatConcepto(key: string): string {
    const map: Record<string, string> = {
      reportesgenerados: 'Reportes generados (este mes)',
      unidadesregistradas: 'Unidades registradas (total)',
      usuariosactivos: 'Usuarios activos (total)'
    };
    return map[key] || key;
  }

  formatRegla(key: string): string {
    const map: Record<string, string> = {
      reportesgenerados: 'Conteo mensual del periodo en curso',
      unidadesregistradas: 'Total acumulado de dispositivos del tenant',
      usuariosactivos: 'Total de usuarios con cuenta activa'
    };
    return map[key] || '';
  }

  tenantLabel(idtenant: number): string {
    const found = this.tenants().find(t => t.idtenant === idtenant);
    if (found) return found.nombre;
    const u = this.authService.currentUser();
    if (u?.tenant?.idtenant === idtenant && u.tenant.nombre) return u.tenant.nombre;
    return `Tenant #${idtenant}`;
  }

  formatFecha(iso: string | null | undefined): string {
    return formatBoliviaDate(iso, true);
  }

  private fail(e: any): void {
    this.errorMessage.set(
      e?.status === 429
        ? (e?.error?.detail ?? 'Límite de plan excedido (429)')
        : (e?.error?.detail ?? 'No se pudo cargar la cuota')
    );
  }
}
