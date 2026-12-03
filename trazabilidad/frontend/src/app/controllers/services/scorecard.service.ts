import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  FiltrosScorecard,
  ScorecardDetalle,
  ScorecardListResponse,
  TipoScorecard
} from '../../models/scorecard.model';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class ScorecardService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/reports/scorecard`;

  private params(f: FiltrosScorecard): HttpParams {
    let params = new HttpParams();
    if (f.desde) params = params.set('desde', f.desde);
    if (f.hasta) params = params.set('hasta', f.hasta);
    if (f.q?.trim()) params = params.set('q', f.q.trim());
    return params;
  }

  list(tipo: TipoScorecard, filtros: FiltrosScorecard = {}): Observable<ScorecardListResponse> {
    return this.http.get<ScorecardListResponse>(`${this.apiUrl}/${tipo}`, { params: this.params(filtros) });
  }

  detail(tipo: TipoScorecard, idactor: number, filtros: FiltrosScorecard = {}): Observable<ScorecardDetalle> {
    return this.http.get<ScorecardDetalle>(`${this.apiUrl}/${tipo}/${idactor}`, {
      params: this.params({ desde: filtros.desde, hasta: filtros.hasta })
    });
  }
}
