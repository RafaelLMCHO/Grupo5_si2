"""CU-038 - Controlar cuotas y consumo por plan de suscripción (P8)."""
from datetime import datetime
from typing import Dict, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.controllers.cu004_autenticacion.auth_controller import get_current_user
from app.controllers.shared import get_bolivia_now, require_roles, resolve_tenant_id
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p8_suscripciones.controllers.cu037_suscripciones.subscription_controller import SubscriptionService
from app.packages.p8_suscripciones.models.cu036_planes.subscription_models import Plan, Suscripcion
from app.packages.p8_suscripciones.models.cu038_cuotas.uso_plan import UsoPlan
from app.packages.p8_suscripciones.views.cu038_cuotas.quota_views import (
    ConsumirCuotaRequest, CuotaResponse, LimiteItem,
)

router = APIRouter(prefix="/quotas", tags=["Cuotas y Consumo (CU-038)"])
requires_quotas = require_roles(
    "SuperAdministrador", "AdministradorEmpresa", "GestorOperaciones",
    "GestorVentasPostventa", "Auditor",
)

CONCEPTOS = ("reportesgenerados", "unidadesregistradas", "usuariosactivos")
_LIMITES_PLAN = {
    "reportesgenerados": "limitereportesmes",
    "unidadesregistradas": "limiteunidades",
    "usuariosactivos": "limiteusuarios",
}
_ETIQUETAS_CONCEPTO = {
    "reportesgenerados": "reportes generados (este mes)",
    "unidadesregistradas": "unidades registradas (total)",
    "usuariosactivos": "usuarios activos",
}


def _suscripcion_activa(db: Session, tenant_id: int, commit: bool = True):
    ahora = get_bolivia_now()
    SubscriptionService.sincronizar_vencidas(db, idtenant=tenant_id, commit=commit)
    return db.execute(
        select(Suscripcion)
        .where(
            Suscripcion.idtenant == tenant_id,
            Suscripcion.estado.in_(["trial", "activa"]),
            Suscripcion.fechafin >= ahora,
        )
        .order_by(Suscripcion.idsuscripcion.desc())
        .limit(1)
    ).scalar_one_or_none()


def _contar_reales(db: Session, tenant_id: int) -> Tuple[int, int]:
    """Devuelve (usuarios_activos_reales, unidades_totales_reales) del tenant."""
    usuarios_reales = db.execute(
        select(func.count(func.distinct(User.idusuario)))
        .join(UsuarioTenant, UsuarioTenant.idusuario == User.idusuario)
        .where(UsuarioTenant.idtenant == tenant_id, User.activo == True)
    ).scalar() or 0

    unidades_reales = db.execute(
        select(func.count(UnidadProducto.idunidad))
        .where(UnidadProducto.idtenant == tenant_id)
    ).scalar() or 0
    return int(usuarios_reales), int(unidades_reales)


def _uso_actual(db: Session, tenant_id: int, periodo: str) -> UsoPlan:
    uso = db.execute(
        select(UsoPlan).where(UsoPlan.idtenant == tenant_id, UsoPlan.periodo == periodo)
    ).scalar_one_or_none()
    if uso is None:
        uso = UsoPlan(idtenant=tenant_id, periodo=periodo, actualizadoen=get_bolivia_now())
        db.add(uso)
        db.flush()
    return uso


def _armar_response(db: Session, tenant_id: int) -> CuotaResponse:
    ahora = get_bolivia_now()
    periodo = ahora.strftime("%Y-%m")
    suscripcion = _suscripcion_activa(db, tenant_id, commit=True)
    plan = db.execute(
        select(Plan).where(Plan.idplan == suscripcion.idplan)
    ).scalar_one_or_none() if suscripcion else None

    if suscripcion is None:
        ultima = db.execute(
            select(Suscripcion)
            .where(Suscripcion.idtenant == tenant_id)
            .order_by(Suscripcion.idsuscripcion.desc())
            .limit(1)
        ).scalar_one_or_none()
        estado_sus = str(ultima.estado) if ultima else "sin_suscripcion"
        if ultima:
            plan_ult = db.execute(select(Plan).where(Plan.idplan == ultima.idplan)).scalar_one_or_none()
            nombre_plan = plan_ult.nombre if plan_ult else "Sin Plan Activo"
        else:
            nombre_plan = "Sin Plan Activo"
    else:
        estado_sus = str(suscripcion.estado)
        nombre_plan = plan.nombre if plan else "Sin Plan Activo"

    usuarios_reales, unidades_reales = _contar_reales(db, tenant_id)

    uso = _uso_actual(db, tenant_id, periodo)
    uso.usuariosactivos = usuarios_reales
    uso.unidadesregistradas = unidades_reales
    uso.actualizadoen = ahora
    try:
        db.commit()
    except Exception:
        db.rollback()

    usado_map = {
        "reportesgenerados": int(uso.reportesgenerados or 0) if uso else 0,
        "unidadesregistradas": unidades_reales,
        "usuariosactivos": usuarios_reales,
    }

    limites: Dict[str, LimiteItem] = {}
    for concepto in CONCEPTOS:
        permitido = getattr(plan, _LIMITES_PLAN[concepto], None) if plan else 0
        usado = usado_map[concepto]
        disponible = None if permitido is None else max(0, permitido - usado)
        limites[concepto] = LimiteItem(
            permitido=permitido,
            usado=usado,
            disponible=disponible,
            excedido=permitido is not None and usado >= permitido,
        )

    return CuotaResponse(
        idtenant=tenant_id,
        periodo=periodo,
        plan=nombre_plan,
        estado_suscripcion=estado_sus,
        limites=limites,
        actualizadoen=ahora,
    )


class QuotaController:
    @staticmethod
    def get_real_usage_counts(db: Session, tenant_id: int, periodo: Optional[str] = None) -> Dict[str, int]:
        """Snapshot consistente de consumo para Dashboard, Analítica y Cuotas."""
        p = periodo or get_bolivia_now().strftime("%Y-%m")
        usuarios_reales, unidades_reales = _contar_reales(db, tenant_id)
        uso = db.execute(
            select(UsoPlan).where(UsoPlan.idtenant == tenant_id, UsoPlan.periodo == p)
        ).scalar_one_or_none()
        return {
            "reportesgenerados": int(uso.reportesgenerados or 0) if uso else 0,
            "unidadesregistradas": unidades_reales,
            "usuariosactivos": usuarios_reales,
        }

    @staticmethod
    def enforce_quota(
        db: Session,
        tenant_id: int,
        concepto: str,
        cantidad: int = 1,
        auto_consume: bool = False,
        commit_on_consume: bool = True,
    ) -> None:
        """Verifica que la operación no exceda la cuota vigente del plan (CU-038)."""
        if concepto not in CONCEPTOS:
            return
        etiqueta = _ETIQUETAS_CONCEPTO[concepto]
        suscripcion = _suscripcion_activa(db, tenant_id, commit=False)
        if suscripcion is None:
            ultima = db.execute(
                select(Suscripcion)
                .where(Suscripcion.idtenant == tenant_id)
                .order_by(Suscripcion.idsuscripcion.desc())
                .limit(1)
            ).scalar_one_or_none()
            if ultima is not None:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"La suscripción de la empresa se encuentra '{ultima.estado}'. "
                        f"Renueve o active un plan para registrar {etiqueta}."
                    ),
                )
            return

        plan = db.execute(
            select(Plan).where(Plan.idplan == suscripcion.idplan)
        ).scalar_one_or_none()
        if plan is None:
            return

        permitido = getattr(plan, _LIMITES_PLAN[concepto], None)
        periodo = get_bolivia_now().strftime("%Y-%m")
        uso = _uso_actual(db, tenant_id, periodo) if concepto == "reportesgenerados" else None

        if concepto == "usuariosactivos":
            usado, _ = _contar_reales(db, tenant_id)
        elif concepto == "unidadesregistradas":
            _, usado = _contar_reales(db, tenant_id)
        else:
            usado = int(uso.reportesgenerados or 0) if uso else 0

        if permitido is not None and usado + cantidad > permitido:
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Cuota excedida para {etiqueta} en el plan '{plan.nombre}': "
                    f"uso actual {usado}, límite permitido {permitido}."
                ),
            )

        if auto_consume and concepto == "reportesgenerados" and uso is not None:
            uso.reportesgenerados = usado + cantidad
            uso.actualizadoen = get_bolivia_now()
            if commit_on_consume:
                db.commit()
            else:
                db.flush()

    @staticmethod
    def get_quotas(db: Session, user: User, requested_tenant_id: Optional[int] = None) -> CuotaResponse:
        return _armar_response(db, resolve_tenant_id(db, user, requested_tenant_id=requested_tenant_id))

    @staticmethod
    def consumir(db: Session, user: User, body: ConsumirCuotaRequest) -> CuotaResponse:
        tenant_id = resolve_tenant_id(db, user)
        if body.concepto not in CONCEPTOS:
            raise HTTPException(
                status_code=400,
                detail=f"Concepto inválido. Permitidos: {', '.join(CONCEPTOS)}.",
            )
        periodo = get_bolivia_now().strftime("%Y-%m")
        suscripcion = _suscripcion_activa(db, tenant_id, commit=True)
        plan = db.execute(
            select(Plan).where(Plan.idplan == suscripcion.idplan)
        ).scalar_one_or_none() if suscripcion else None

        uso = _uso_actual(db, tenant_id, periodo)
        usuarios_reales, unidades_reales = _contar_reales(db, tenant_id)
        permitido = getattr(plan, _LIMITES_PLAN[body.concepto], None) if plan else 0
        if body.concepto == "usuariosactivos":
            usado = usuarios_reales
        elif body.concepto == "unidadesregistradas":
            usado = unidades_reales
        else:
            usado = int(uso.reportesgenerados or 0)

        if permitido is not None and usado + body.cantidad > permitido:
            etiqueta = _ETIQUETAS_CONCEPTO[body.concepto]
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Cuota excedida para {etiqueta}: "
                    f"usado {usado}, permitido {permitido}."
                ),
            )
        setattr(uso, body.concepto, usado + body.cantidad)
        uso.actualizadoen = get_bolivia_now()
        db.commit()
        db.refresh(uso)
        return _armar_response(db, tenant_id)


@router.get("", response_model=CuotaResponse)
def get_quotas(
    idtenant: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_quotas),
):
    return QuotaController.get_quotas(db, current_user, requested_tenant_id=idtenant)


@router.post("/consume", response_model=CuotaResponse)
def consumir_cuota(
    body: ConsumirCuotaRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_quotas),
):
    return QuotaController.consumir(db, current_user, body)
