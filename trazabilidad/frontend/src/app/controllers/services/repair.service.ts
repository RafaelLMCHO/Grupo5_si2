import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CambiarEstadoOrdenRequest,
  CreateOrdenServicioRequest,
  CreateRepuestoRequest,
  FiltrosOrdenServicio,
  OrdenServicio,
  OrdenServicioListResponse
} from '../../models/repair.model';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class RepairService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/repairs`;

  list(filtros: FiltrosOrdenServicio = {}): Observable<OrdenServicioListResponse> {
    let params = new HttpParams()
      .set('skip', String(filtros.skip ?? 0))
      .set('limit', String(filtros.limit ?? 20));
    if (filtros.estado) params = params.set('estado', filtros.estado);
    if (filtros.cubiertagarantia) params = params.set('cubiertagarantia', filtros.cubiertagarantia);
    if (filtros.q?.trim()) params = params.set('q', filtros.q.trim());
    if (filtros.desde) params = params.set('desde', filtros.desde);
    if (filtros.hasta) params = params.set('hasta', filtros.hasta);
    return this.http.get<OrdenServicioListResponse>(this.apiUrl, { params });
  }

  get(idorden: number): Observable<OrdenServicio> {
    return this.http.get<OrdenServicio>(`${this.apiUrl}/${idorden}`);
  }

  create(data: CreateOrdenServicioRequest): Observable<OrdenServicio> {
    return this.http.post<OrdenServicio>(this.apiUrl, data);
  }

  changeStatus(idorden: number, data: CambiarEstadoOrdenRequest): Observable<OrdenServicio> {
    return this.http.patch<OrdenServicio>(`${this.apiUrl}/${idorden}/status`, data);
  }

  addPart(idorden: number, data: CreateRepuestoRequest): Observable<OrdenServicio> {
    return this.http.post<OrdenServicio>(`${this.apiUrl}/${idorden}/parts`, data);
  }

  removePart(idorden: number, idrepuesto: number): Observable<OrdenServicio> {
    return this.http.delete<OrdenServicio>(`${this.apiUrl}/${idorden}/parts/${idrepuesto}`);
  }
}
