import { Injectable, signal, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, tap, map } from 'rxjs';
import {
  RecepcionItem,
  RecepcionDetalle,
  RecepcionCreate,
  RecepcionActionResponse
} from '../../models/reception.model';
import { environment } from '../../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class ReceptionService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/receptions`;

  recepcionesSignal = signal<RecepcionItem[]>([]);
  totalSignal = signal<number>(0);
  loadingSignal = signal<boolean>(false);

  getRecepciones(estado: string = '', idcompra?: number, skip: number = 0, limit: number = 50): Observable<RecepcionItem[]> {
    this.loadingSignal.set(true);
    let params = new HttpParams()
      .set('skip', skip.toString())
      .set('limit', limit.toString())
      .set('paginated', 'true');

    if (estado) params = params.set('estado', estado);
    if (idcompra) params = params.set('idcompra', idcompra.toString());

    return this.http.get<any>(this.apiUrl, { params, observe: 'response' }).pipe(
      tap({
        next: (res) => {
          const body = res.body;
          const items: RecepcionItem[] = Array.isArray(body) ? body : (body?.items || []);
          const totalHeader = res.headers.get('X-Total-Count');
          const total = !Array.isArray(body) && typeof body?.total === 'number'
            ? body.total
            : (totalHeader ? parseInt(totalHeader, 10) : items.length);
          this.recepcionesSignal.set(items);
          this.totalSignal.set(total);
          this.loadingSignal.set(false);
        },
        error: () => this.loadingSignal.set(false)
      }),
      map(res => (Array.isArray(res.body) ? res.body : (res.body?.items || [])))
    );
  }

  getRecepcion(idrecepcion: number): Observable<RecepcionDetalle> {
    return this.http.get<RecepcionDetalle>(`${this.apiUrl}/${idrecepcion}`);
  }

  createRecepcion(data: RecepcionCreate): Observable<RecepcionActionResponse> {
    return this.http.post<RecepcionActionResponse>(this.apiUrl, data);
  }

  updateEstado(idrecepcion: number, estado: string): Observable<RecepcionActionResponse> {
    return this.http.patch<RecepcionActionResponse>(`${this.apiUrl}/${idrecepcion}/estado`, { estado });
  }
}
