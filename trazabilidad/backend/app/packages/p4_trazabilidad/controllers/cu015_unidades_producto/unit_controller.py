import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_, case
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu014_ubicaciones.location import Ubicacion
from app.models.cu021_eventos_transporte.transport_event import EventoUnidad
from app.models.cu002_usuarios.user import User
from app.controllers.cu004_autenticacion.auth_controller import get_current_user
from app.controllers.shared import resolve_tenant_id, require_roles
from app.views.cu015_unidades_producto.unit_views import (
    UnitCreate,
    UnitUpdate,
    UnitResponse,
    UnitListResponse
)

router = APIRouter(tags=["Gestionar Unidades de Producto Serial/IMEI (CU-015)"])

# Roles autorizados a registrar y dar de baja unidades (units:create).
ROLES_GESTION_UNIDAD = ("AdministradorEmpresa", "GestorOperaciones")

# Además de los anteriores, GestorVentasPostventa puede actualizar estado/custodia
# (units:update: devoluciones, garantías y venta de unidades).
ROLES_EDICION_UNIDAD = ROLES_GESTION_UNIDAD + ("GestorVentasPostventa",)

# Roles autorizados para consultar unidades (incluye Auditor para solo lectura)
ROLES_CONSULTA_UNIDAD = ROLES_EDICION_UNIDAD + ("Auditor",)

requires_gestion_unidad = require_roles(*ROLES_GESTION_UNIDAD)
requires_edicion_unidad = require_roles(*ROLES_EDICION_UNIDAD)
requires_consulta_unidad = require_roles(*ROLES_CONSULTA_UNIDAD)


class UnitController:

    @staticmethod
    def list_units(
        db: Session,
        user: User,
        search: Optional[str] = None,
        estado: Optional[str] = None,
        idvariante: Optional[int] = None,
        skip: int = 0,
        limit: int = 50,
        con_eventos: Optional[bool] = None,
        sort_by: Optional[str] = None,
        idunidad: Optional[int] = None,
    ) -> UnitListResponse:
        tenant_id = resolve_tenant_id(db, user)
        query = select(UnidadProducto).where(UnidadProducto.idtenant == tenant_id)

        if idunidad:
            query = query.where(UnidadProducto.idunidad == idunidad)

        if estado and estado.strip():
            query = query.where(UnidadProducto.estado == estado.strip())

        if idvariante:
            query = query.where(UnidadProducto.idvariante == idvariante)

        if con_eventos is True:
            query = query.where(
                UnidadProducto.idunidad.in_(select(EventoUnidad.idunidad).distinct())
            )
        elif con_eventos is False:
            query = query.where(
                ~UnidadProducto.idunidad.in_(select(EventoUnidad.idunidad).distinct())
            )

        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            query = query.where(
                or_(
                    func.lower(UnidadProducto.numeroserie).like(term),
                    func.lower(UnidadProducto.imei1).like(term),
                    func.lower(UnidadProducto.imei2).like(term),
                    func.lower(UnidadProducto.eid).like(term),
                    func.lower(UnidadProducto.uuidpublico).like(term)
                )
            )

        count_stmt = select(func.count()).select_from(query.subquery())
        total = db.execute(count_stmt).scalar_one()

        if sort_by == "eventos":
            ev_subq = (
                select(
                    EventoUnidad.idunidad.label("uid"),
                    func.count(EventoUnidad.idevento).label("ev_count"),
                )
                .group_by(EventoUnidad.idunidad)
                .subquery()
            )
            query = (
                query.outerjoin(ev_subq, ev_subq.c.uid == UnidadProducto.idunidad)
                .outerjoin(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
                .outerjoin(Producto, Producto.idproducto == VarianteProducto.idproducto)
                .order_by(
                    func.coalesce(ev_subq.c.ev_count, 0).desc(),
                    case((func.lower(Producto.nombre).like("%iphone%"), 0), else_=1).asc(),
                    case((UnidadProducto.estado == "vendido", 0), else_=1).asc(),
                    UnidadProducto.idunidad.asc(),
                )
            )
        else:
            query = query.order_by(UnidadProducto.idunidad.asc())

        query = query.offset(skip).limit(limit)
        items = db.execute(query).scalars().all()

        event_counts = {}
        if items:
            unit_ids = [u.idunidad for u in items]
            rows_cnt = db.execute(
                select(EventoUnidad.idunidad, func.count(EventoUnidad.idevento))
                .where(EventoUnidad.idunidad.in_(unit_ids))
                .group_by(EventoUnidad.idunidad)
            ).all()
            event_counts = {uid: cnt for uid, cnt in rows_cnt}

        responses = []
        for item in items:
            resp = UnitResponse.model_validate(item)
            resp.total_eventos = int(event_counts.get(item.idunidad, 0))
            responses.append(resp)

        return UnitListResponse(
            total=total,
            items=responses
        )

    @staticmethod
    def create_unit(db: Session, user: User, data: UnitCreate) -> UnitResponse:
        tenant_id = resolve_tenant_id(db, user)

        # 1. Validar que la variante exista
        stmt_v = select(VarianteProducto).where(VarianteProducto.idvariante == data.idvariante)
        if not db.execute(stmt_v).scalar_one_or_none():
            raise HTTPException(status_code=404, detail=f"Variante {data.idvariante} no encontrada.")

        # 2. Validar que la variante pertenezca a la empresa (si está en catálogo de otra empresa)
        from app.models.cu008_catalogo_empresa.tenant_catalog import CatalogoTenant
        stmt_ct_mine = select(CatalogoTenant).where(
            CatalogoTenant.idtenant == tenant_id,
            CatalogoTenant.idvariante == data.idvariante
        )
        has_mine = db.execute(stmt_ct_mine).scalar_one_or_none()
        if not has_mine:
            stmt_ct_other = select(CatalogoTenant).where(
                CatalogoTenant.idtenant != tenant_id,
                CatalogoTenant.idvariante == data.idvariante
            )
            if db.execute(stmt_ct_other).scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"La variante {data.idvariante} pertenece al catálogo de otra empresa."
                )

        # 3. Validar pertenencia del custodio
        if data.idcustodioactual:
            stmt_a = select(ActorCadena).where(
                ActorCadena.idactor == data.idcustodioactual,
                ActorCadena.idtenant == tenant_id
            )
            if not db.execute(stmt_a).scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"El actor {data.idcustodioactual} no pertenece a la misma empresa de la unidad."
                )

        # 4. Validar pertenencia de la ubicación
        if data.idubicacionactual:
            stmt_u = select(Ubicacion).where(
                Ubicacion.idubicacion == data.idubicacionactual,
                Ubicacion.idtenant == tenant_id
            )
            if not db.execute(stmt_u).scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"La ubicación {data.idubicacionactual} no pertenece a la misma empresa de la unidad."
                )

        # 5. Validar número de serie duplicado
        stmt_s = select(UnidadProducto).where(
            UnidadProducto.idtenant == tenant_id,
            UnidadProducto.numeroserie == data.numeroserie
        )
        if db.execute(stmt_s).scalar_one_or_none():
            raise HTTPException(status_code=400, detail=f"El número de serie '{data.numeroserie}' ya está registrado.")

        # 6. Validar cuota de unidades del plan (CU-038)
        from app.packages.p8_suscripciones.controllers.cu038_cuotas.quota_controller import QuotaController
        QuotaController.enforce_quota(db, tenant_id, "unidadesregistradas", 1)

        unit = UnidadProducto(
            idtenant=tenant_id,
            idvariante=data.idvariante,
            idrecepciondetalle=data.idrecepciondetalle or 1,
            numeroserie=data.numeroserie,
            imei1=data.imei1,
            imei2=data.imei2,
            eid=data.eid,
            uuidpublico=str(uuid.uuid4()),
            idcustodioactual=data.idcustodioactual,
            idubicacionactual=data.idubicacionactual,
            estado=data.estado or "disponible"
        )
        db.add(unit)
        db.commit()
        db.refresh(unit)
        return UnitResponse.model_validate(unit)

    @staticmethod
    def update_unit(db: Session, user: User, idunidad: int, data: UnitUpdate) -> UnitResponse:
        tenant_id = resolve_tenant_id(db, user)
        stmt = select(UnidadProducto).where(
            UnidadProducto.idunidad == idunidad,
            UnidadProducto.idtenant == tenant_id
        )
        unit = db.execute(stmt).scalar_one_or_none()
        if not unit:
            raise HTTPException(status_code=404, detail=f"Unidad {idunidad} no encontrada.")

        # Validar pertenencia del custodio si se actualiza
        if data.idcustodioactual is not None:
            stmt_a = select(ActorCadena).where(
                ActorCadena.idactor == data.idcustodioactual,
                ActorCadena.idtenant == tenant_id
            )
            if not db.execute(stmt_a).scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"El actor {data.idcustodioactual} no pertenece a la misma empresa de la unidad."
                )
            unit.idcustodioactual = data.idcustodioactual

        # Validar pertenencia de la ubicación si se actualiza
        if data.idubicacionactual is not None:
            stmt_u = select(Ubicacion).where(
                Ubicacion.idubicacion == data.idubicacionactual,
                Ubicacion.idtenant == tenant_id
            )
            if not db.execute(stmt_u).scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"La ubicación {data.idubicacionactual} no pertenece a la misma empresa de la unidad."
                )
            unit.idubicacionactual = data.idubicacionactual

        if data.numeroserie is not None:
            unit.numeroserie = data.numeroserie
        if data.imei1 is not None:
            unit.imei1 = data.imei1
        if data.imei2 is not None:
            unit.imei2 = data.imei2
        if data.eid is not None:
            unit.eid = data.eid
        if data.estado is not None:
            unit.estado = data.estado

        db.commit()
        db.refresh(unit)
        return UnitResponse.model_validate(unit)

    @staticmethod
    def delete_unit(db: Session, user: User, idunidad: int):
        tenant_id = resolve_tenant_id(db, user)
        stmt = select(UnidadProducto).where(
            UnidadProducto.idunidad == idunidad,
            UnidadProducto.idtenant == tenant_id
        )
        unit = db.execute(stmt).scalar_one_or_none()
        if not unit:
            raise HTTPException(status_code=404, detail=f"Unidad {idunidad} no encontrada.")

        try:
            db.delete(unit)
            db.commit()
            return {"detail": f"Unidad {idunidad} eliminada."}
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No se puede eliminar: tiene registros relacionados."
            )


# Endpoints (Rutas HTTP)
@router.get("/units", response_model=UnitListResponse)
def get_units(
    search: Optional[str] = Query(None),
    estado: Optional[str] = Query(None),
    idvariante: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    con_eventos: Optional[bool] = Query(None),
    sort_by: Optional[str] = Query(None),
    idunidad: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_consulta_unidad)
):
    """Listar unidades físicas registradas (Serial/IMEI) (CU-015)."""
    return UnitController.list_units(
        db, current_user, search, estado, idvariante, skip, limit,
        con_eventos=con_eventos, sort_by=sort_by, idunidad=idunidad,
    )


@router.post("/units", response_model=UnitResponse, status_code=status.HTTP_201_CREATED)
def create_unit(
    data: UnitCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_gestion_unidad)
):
    """Registrar una nueva unidad de producto con Serial/IMEI (CU-015)."""
    return UnitController.create_unit(db, current_user, data)


@router.put("/units/{idunidad}", response_model=UnitResponse)
def update_unit(
    idunidad: int,
    data: UnitUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_edicion_unidad)
):
    """Actualizar datos o custodia de una unidad (CU-015)."""
    return UnitController.update_unit(db, current_user, idunidad, data)


@router.delete("/units/{idunidad}")
def delete_unit(
    idunidad: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_gestion_unidad)
):
    """Eliminar una unidad física (CU-015)."""
    return UnitController.delete_unit(db, current_user, idunidad)
