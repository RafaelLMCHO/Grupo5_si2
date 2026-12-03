import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CreateReporteRoboRequest,
  FiltrosReporteRobo,
  ReporteRobo,
  ReporteRoboListResponse,
  ResolverReporteRoboRequest
} from '../../models/stolen-device.model';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class StolenDeviceService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/stolen-devices`;

  list(filtros: FiltrosReporteRobo = {}): Observable<ReporteRoboListResponse> {
    let params = new HttpParams()
      .set('skip', String(filtros.skip ?? 0))
      .set('limit', String(filtros.limit ?? 20));
    if (filtros.estado) params = params.set('estado', filtros.estado);
    if (filtros.tipo) params = params.set('tipo', filtros.tipo);
    if (filtros.q?.trim()) params = params.set('q', filtros.q.trim());
    return this.http.get<ReporteRoboListResponse>(this.apiUrl, { params });
  }

  create(data: CreateReporteRoboRequest): Observable<ReporteRobo> {
    return this.http.post<ReporteRobo>(this.apiUrl, data);
  }

  resolve(idreporte: number, data: ResolverReporteRoboRequest): Observable<ReporteRobo> {
    return this.http.patch<ReporteRobo>(`${this.apiUrl}/${idreporte}/resolve`, data);
  }
}
