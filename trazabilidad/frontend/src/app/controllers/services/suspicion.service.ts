import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ReportarSospechaRequest, ReporteSospechaResponse, ReporteSospechaAdmin, ReporteSospechaListResponse } from '../../models/suspicion.model';
import { environment } from '../../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class SuspicionService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/reports/suspicion`;
  private managementUrl = `${environment.apiUrl}/reportes-sospecha`;

  reportSuspicion(data: ReportarSospechaRequest): Observable<ReporteSospechaResponse> {
    return this.http.post<ReporteSospechaResponse>(this.apiUrl, data);
  }

  listReports(estado = '', skip = 0, limit = 50): Observable<ReporteSospechaListResponse> {
    let url = `${this.managementUrl}?skip=${skip}&limit=${limit}`;
    if (estado) url += `&estado=${encodeURIComponent(estado)}`;
    return this.http.get<ReporteSospechaListResponse>(url);
  }

  updateStatus(id: number, estado: string, observacion?: string): Observable<ReporteSospechaAdmin> {
    return this.http.patch<ReporteSospechaAdmin>(`${this.managementUrl}/${id}/estado`, { estado, observacion });
  }
}

