import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CreateTransferenciaRequest,
  FiltrosTransferencia,
  PropietarioListResponse,
  Transferencia,
  TransferenciaListResponse
} from '../../models/transfer.model';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class TransferService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/transfers`;

  list(filtros: FiltrosTransferencia = {}): Observable<TransferenciaListResponse> {
    let params = new HttpParams()
      .set('skip', String(filtros.skip ?? 0))
      .set('limit', String(filtros.limit ?? 20));
    if (filtros.estado) params = params.set('estado', filtros.estado);
    if (filtros.q?.trim()) params = params.set('q', filtros.q.trim());
    return this.http.get<TransferenciaListResponse>(this.apiUrl, { params });
  }

  create(data: CreateTransferenciaRequest): Observable<Transferencia> {
    return this.http.post<Transferencia>(this.apiUrl, data);
  }

  cancel(idtransferencia: number): Observable<Transferencia> {
    return this.http.post<Transferencia>(`${this.apiUrl}/${idtransferencia}/cancel`, {});
  }

  owners(idunidad: number): Observable<PropietarioListResponse> {
    return this.http.get<PropietarioListResponse>(`${environment.apiUrl}/units/${idunidad}/owners`);
  }
}
