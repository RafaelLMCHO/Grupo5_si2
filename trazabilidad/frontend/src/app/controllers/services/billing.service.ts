import { Injectable, inject, signal } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  Factura, FacturaListResponse, CrearFacturaRequest, RegistrarCobroRequest,
  HistorialFacturacionResponse, NotificacionesFacturacionResponse,
  ProcesarNotificacionesRequest, EnviarNotificacionRequest
} from '../../models/sprint4.model';

@Injectable({ providedIn: 'root' })
export class BillingService {
  private http = inject(HttpClient);
  private invoicesUrl = `${environment.apiUrl}/invoices`;
  private billingUrl = `${environment.apiUrl}/billing`;

  facturasSignal = signal<Factura[]>([]);
  facturasTotalSignal = signal<number>(0);
  notificacionesSignal = signal<NotificacionesFacturacionResponse | null>(null);
  loadingSignal = signal<boolean>(false);

  getInvoices(estado = '', skip = 0, limit = 100, idtenant?: number): Observable<FacturaListResponse> {
    this.loadingSignal.set(true);
    let params = new HttpParams().set('skip', String(skip)).set('limit', String(limit));
    if (estado) params = params.set('estado', estado);
    if (idtenant) params = params.set('idtenant', String(idtenant));
    return this.http.get<FacturaListResponse>(this.invoicesUrl, { params }).pipe(
      tap({ next: r => {
              this.facturasSignal.set(r.items);
              this.facturasTotalSignal.set(r.total);
              this.loadingSignal.set(false);
            },
            error: () => this.loadingSignal.set(false) })
    );
  }

  getInvoice(id: number): Observable<Factura> {
    return this.http.get<Factura>(`${this.invoicesUrl}/${id}`);
  }

  createInvoice(body: CrearFacturaRequest): Observable<Factura> {
    return this.http.post<Factura>(this.invoicesUrl, body);
  }

  registerCharge(id: number, body: RegistrarCobroRequest): Observable<Factura> {
    return this.http.post<Factura>(`${this.invoicesUrl}/${id}/charges`, body);
  }

  getBillingHistory(idtenant?: number): Observable<HistorialFacturacionResponse> {
    let params = new HttpParams();
    if (idtenant) params = params.set('idtenant', String(idtenant));
    return this.http.get<HistorialFacturacionResponse>(`${this.billingUrl}/history`, { params });
  }

  getNotifications(idtenant?: number): Observable<NotificacionesFacturacionResponse> {
    this.loadingSignal.set(true);
    let params = new HttpParams();
    if (idtenant) params = params.set('idtenant', String(idtenant));
    return this.http.get<NotificacionesFacturacionResponse>(`${this.billingUrl}/notifications`, { params }).pipe(
      tap({ next: r => { this.notificacionesSignal.set(r); this.loadingSignal.set(false); },
            error: () => this.loadingSignal.set(false) })
    );
  }

  processNotifications(body: ProcesarNotificacionesRequest, idtenant?: number): Observable<NotificacionesFacturacionResponse> {
    let params = new HttpParams();
    if (idtenant) params = params.set('idtenant', String(idtenant));
    return this.http.post<NotificacionesFacturacionResponse>(`${this.billingUrl}/notifications/process`, body, { params }).pipe(
      tap(r => this.notificacionesSignal.set(r))
    );
  }

  pushNotification(body: EnviarNotificacionRequest): Observable<{ destinatarios: number }> {
    return this.http.post<{ destinatarios: number }>(`${environment.apiUrl}/notifications/push`, body);
  }
}
