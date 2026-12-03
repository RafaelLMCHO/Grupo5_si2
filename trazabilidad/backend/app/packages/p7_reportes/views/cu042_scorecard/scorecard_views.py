"""Esquemas de respuesta del CU-042 (scorecard de proveedores y transportistas)."""
from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class ScorecardActor(BaseModel):
    idactor: int
    nombre: str
    tipoactor: str
    puntaje: Optional[int] = None
    semaforo: str
    # Métricas (None cuando no aplican al tipo de actor o no hay base de cálculo).
    base_calculo: int = 0
    registros_excluidos: int = 0
    metricas: dict = {}


class ScorecardListResponse(BaseModel):
    tipo: str
    desde: date
    hasta: date
    total: int
    items: List[ScorecardActor]


class ScorecardMes(BaseModel):
    mes: str  # AAAA-MM
    puntaje: Optional[int] = None
    semaforo: str
    base_calculo: int = 0


class ScorecardDetalleResponse(ScorecardActor):
    desde: date
    hasta: date
    tendencia: List[ScorecardMes]
