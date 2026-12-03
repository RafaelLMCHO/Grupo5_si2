"""CU-042 - Scorecard de proveedores y transportistas (P7). Solo lectura."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.controllers.shared import get_bolivia_now, require_roles, resolve_tenant_id
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.packages.p7_reportes.controllers.cu042_scorecard import scorecard_service as svc
from app.packages.p7_reportes.views.cu042_scorecard.scorecard_views import (
    ScorecardDetalleResponse, ScorecardListResponse,
)

router = APIRouter(prefix="/reports/scorecard", tags=["Scorecard de proveedores y transportistas (CU-042)"])

_requires_scorecard = require_roles("SuperAdministrador", "AdministradorEmpresa", "GestorOperaciones", "Auditor")
_TIPO = Path(..., pattern="^(providers|carriers)$", description="providers | carriers")


def _rango(desde: Optional[date], hasta: Optional[date]):
    ahora = get_bolivia_now()
    desde, hasta = svc.rango_por_defecto(desde, hasta, ahora.date())
    if desde > hasta:
        raise HTTPException(status_code=400, detail="La fecha 'desde' no puede ser posterior a 'hasta'.")
    if len(svc.meses_del_rango(desde, hasta)) > svc.MAX_MESES:
        raise HTTPException(status_code=400, detail=f"El rango no puede superar {svc.MAX_MESES} meses.")
    return desde, hasta, ahora


def _metricas(db, tipo, tenant_id, desde, hasta, ahora, idactor=None, por_mes=False):
    if tipo == "providers":
        return svc.metricas_proveedores(db, tenant_id, desde, hasta, ahora.date(), idactor, por_mes)
    return svc.metricas_transportistas(db, tenant_id, desde, hasta, ahora, idactor, por_mes)


def _listar(tipo: str, desde, hasta, q, db, current_user) -> ScorecardListResponse:
    tenant_id = resolve_tenant_id(db, current_user)
    desde, hasta, ahora = _rango(desde, hasta)
    actores = svc.listar_actores(db, tenant_id, tipo, q)
    metricas = _metricas(db, tipo, tenant_id, desde, hasta, ahora)
    items = [svc.construir_item(tipo, a, metricas.get((a.idactor,))) for a in actores]
    # Ranking: mayor puntaje primero; los 'sin_datos' al final, desempate por nombre.
    items.sort(key=lambda i: (i["puntaje"] is None, -(i["puntaje"] or 0), i["nombre"].lower()))
    return ScorecardListResponse(tipo=tipo, desde=desde, hasta=hasta, total=len(items), items=items)


@router.get("/providers", response_model=ScorecardListResponse)
def ranking_proveedores(
    desde: Optional[date] = None, hasta: Optional[date] = None, q: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db), current_user: User = Depends(_requires_scorecard),
):
    """Ranking completo (sin paginar: son pocos actores por empresa)."""
    return _listar("providers", desde, hasta, q, db, current_user)


@router.get("/carriers", response_model=ScorecardListResponse)
def ranking_transportistas(
    desde: Optional[date] = None, hasta: Optional[date] = None, q: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db), current_user: User = Depends(_requires_scorecard),
):
    return _listar("carriers", desde, hasta, q, db, current_user)


@router.get("/{tipo}/{idactor}", response_model=ScorecardDetalleResponse)
def detalle_actor(
    idactor: int, tipo: str = _TIPO, desde: Optional[date] = None, hasta: Optional[date] = None,
    db: Session = Depends(get_db), current_user: User = Depends(_requires_scorecard),
):
    tenant_id = resolve_tenant_id(db, current_user)
    desde, hasta, ahora = _rango(desde, hasta)
    actores = svc.listar_actores(db, tenant_id, tipo, idactor=idactor)
    if not actores:
        raise HTTPException(status_code=404, detail="Actor no encontrado.")
    total = _metricas(db, tipo, tenant_id, desde, hasta, ahora, idactor).get((idactor,))
    por_mes = _metricas(db, tipo, tenant_id, desde, hasta, ahora, idactor, por_mes=True)
    item = svc.construir_item(tipo, actores[0], total)
    return ScorecardDetalleResponse(
        **item, desde=desde, hasta=hasta, tendencia=svc.tendencia_mensual(tipo, desde, hasta, por_mes, idactor),
    )
