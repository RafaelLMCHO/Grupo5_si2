import { Injectable, signal, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { UnitItem, UnitCreate, UnitListResponse } from '../../models/auth.models';
import { environment } from '../../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class UnitService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/units`;

  unitsSignal = signal<UnitItem[]>([]);
  totalSignal = signal<number>(0);
  loadingSignal = signal<boolean>(false);

  getUnits(
    search: string = '',
    estado: string = '',
    idvariante?: number,
    skip: number = 0,
    limit: number = 50,
    conEventos?: boolean,
    sortBy?: string
  ): Observable<UnitListResponse> {
    this.loadingSignal.set(true);
    let params = new HttpParams()
      .set('skip', skip.toString())
      .set('limit', limit.toString());

    if (search) params = params.set('search', search);
    if (estado) params = params.set('estado', estado);
    if (idvariante) params = params.set('idvariante', idvariante.toString());
    if (conEventos !== undefined) params = params.set('con_eventos', String(conEventos));
    if (sortBy) params = params.set('sort_by', sortBy);

    return this.http.get<UnitListResponse>(this.apiUrl, { params }).pipe(
      tap({
        next: (res) => {
          this.unitsSignal.set(res.items);
          this.totalSignal.set(res.total);
          this.loadingSignal.set(false);
        },
        error: () => this.loadingSignal.set(false)
      })
    );
  }

  /** Búsqueda remota ligera para autocompletados sin mutar el listado principal. */
  searchUnits(search: string = '', limit: number = 20, idunidad?: number): Observable<UnitListResponse> {
    let params = new HttpParams()
      .set('skip', '0')
      .set('limit', limit.toString());
    if (search.trim()) params = params.set('search', search.trim());
    if (idunidad) params = params.set('idunidad', idunidad.toString());
    return this.http.get<UnitListResponse>(this.apiUrl, { params });
  }

  createUnit(data: UnitCreate): Observable<UnitItem> {
    return this.http.post<UnitItem>(this.apiUrl, data);
  }

  updateUnit(idunidad: number, data: Partial<UnitCreate>): Observable<UnitItem> {
    return this.http.put<UnitItem>(`${this.apiUrl}/${idunidad}`, data);
  }

  deleteUnit(idunidad: number): Observable<any> {
    return this.http.delete(`${this.apiUrl}/${idunidad}`);
  }
}
