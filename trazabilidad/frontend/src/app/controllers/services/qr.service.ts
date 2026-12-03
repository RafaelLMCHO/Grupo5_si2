import { Injectable, signal, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, tap, map } from 'rxjs';
import { UnitQrItem, GenerateQRResult, BulkQRResponse } from '../../models/qr.model';
import { environment } from '../../../environments/environment';

@Injectable({
  providedIn: 'root'
})
export class QrService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/qr`;

  unitsSignal = signal<UnitQrItem[]>([]);
  totalSignal = signal<number>(0);
  loadingSignal = signal<boolean>(false);

  getUnits(tieneQr?: boolean, search: string = '', skip: number = 0, limit: number = 50): Observable<UnitQrItem[]> {
    this.loadingSignal.set(true);
    let params = new HttpParams()
      .set('skip', skip.toString())
      .set('limit', limit.toString())
      .set('paginated', 'true');

    if (tieneQr !== undefined && tieneQr !== null) {
      params = params.set('tiene_qr', tieneQr.toString());
    }
    if (search) {
      params = params.set('search', search);
    }

    return this.http.get<any>(`${this.apiUrl}/units`, { params, observe: 'response' }).pipe(
      tap({
        next: (res) => {
          const body = res.body;
          const items: UnitQrItem[] = Array.isArray(body) ? body : (body?.items || []);
          const totalHeader = res.headers.get('X-Total-Count');
          const total = !Array.isArray(body) && typeof body?.total === 'number'
            ? body.total
            : (totalHeader ? parseInt(totalHeader, 10) : items.length);
          this.unitsSignal.set(items);
          this.totalSignal.set(total);
          this.loadingSignal.set(false);
        },
        error: () => this.loadingSignal.set(false)
      }),
      map(res => (Array.isArray(res.body) ? res.body : (res.body?.items || [])))
    );
  }

  generateQr(idunidad: number): Observable<GenerateQRResult> {
    return this.http.post<GenerateQRResult>(`${this.apiUrl}/generate/${idunidad}`, {});
  }

  downloadQrBlob(idunidad: number): Observable<Blob> {
    return this.http.get(`${this.apiUrl}/${idunidad}/image?download=true`, {
      responseType: 'blob'
    });
  }

  generateBulk(idunidades: number[]): Observable<BulkQRResponse> {
    return this.http.post<BulkQRResponse>(`${this.apiUrl}/generate-bulk`, { idunidades });
  }
}
