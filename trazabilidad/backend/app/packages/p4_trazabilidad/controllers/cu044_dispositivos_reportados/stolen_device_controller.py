"""CU-044 - Gestionar dispositivos robados o perdidos."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.controllers.shared import (
    get_bolivia_now, get_idusuariotenant, require_roles, resolve_tenant_id,
)
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p4_trazabilidad.controllers.cu044_dispositivos_reportados.stolen_device_service import (
    buscar_reporte_activo,
)
from app.packages.p4_trazabilidad.models.cu044_dispositivos_reportados.reporte_robo import ReporteRobo
from app.packages.p4_trazabilidad.views.cu044_dispositivos_reportados.stolen_device_views import (
    CreateReporteRoboRequest, ReporteRoboListResponse, ReporteRoboResponse,
    ResolverReporteRoboRequest, VerificacionRoboResponse,
)
from app.services.push_gateway import PushGateway

router = APIRouter(prefix="/stolen-devices", tags=["Dispositivos Robados o Perdidos (CU-044)"])

_ROLES_GESTION = ("SuperAdministrador", "AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa")
_requires_gestion = require_roles(*_ROLES_GESTION)
_requires_lectura = require_roles(*_ROLES_GESTION, "Auditor")
_ROLES_A_NOTIFICAR = ("AdministradorEmpresa", "GestorOperaciones")


class StolenDeviceController:

    @staticmethod
    def _buscar_unidad(db: Session, tenant_id: int, idunidad=None, imei=None, numeroserie=None):
        """Unidad de la empresa que coincide con el identificador dado (o None)."""
        consulta = select(UnidadProducto).where(UnidadProducto.idtenant == tenant_id)
        if idunidad is not None:
            consulta = consulta.where(UnidadProducto.idunidad == idunidad)
        elif imei:
            consulta = consulta.where(or_(UnidadProducto.imei1 == imei, UnidadProducto.imei2 == imei))
        else:
            consulta = consulta.where(func.lower(UnidadProducto.numeroserie) == numeroserie.lower())
        return db.execute(consulta.limit(1)).scalar_one_or_none()

    @staticmethod
    def _modelo_de(db: Session, idunidad: Optional[int]):
        """(numeroserie, imei1, modelo) de la unidad, para mostrar en la tabla."""
        if idunidad is None:
            return None, None, None
        fila = db.execute(
            select(
                UnidadProducto.numeroserie, UnidadProducto.imei1,
                Producto.nombre, VarianteProducto.capacidad, VarianteProducto.color,
            )
            .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
            .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
            .where(UnidadProducto.idunidad == idunidad)
        ).first()
        if not fila:
            return None, None, None
        serie, imei1, nombre, capacidad, color = fila
        modelo = " ".join(p for p in (nombre, capacidad, color) if p)
        return serie, imei1, modelo

    @staticmethod
    def _to_response(db: Session, r: ReporteRobo) -> ReporteRoboResponse:
        serie, imei1, modelo = StolenDeviceController._modelo_de(db, r.idunidad)
        return ReporteRoboResponse(
            idreporte=r.idreporte, idtenant=r.idtenant, idunidad=r.idunidad,
            numeroserie=serie or r.numeroserie, imei=r.imei or imei1, modelo=modelo,
            tipo=r.tipo, estado=r.estado, fechahecho=r.fechahecho, lugar=r.lugar,
            descripcion=r.descripcion, numerodenuncia=r.numerodenuncia,
            idusuarioreporta=r.idusuarioreporta, fechareporte=r.fechareporte,
            fecharesolucion=r.fecharesolucion, observacionresolucion=r.observacionresolucion,
            idusuarioresuelve=r.idusuarioresuelve,
        )

    @staticmethod
    def _get_reporte(db: Session, tenant_id: int, idreporte: int) -> ReporteRobo:
        reporte = db.execute(
            select(ReporteRobo).where(ReporteRobo.idreporte == idreporte, ReporteRobo.idtenant == tenant_id)
        ).scalar_one_or_none()
        if not reporte:
            raise HTTPException(status_code=404, detail=f"Reporte {idreporte} no encontrado.")
        return reporte

    @staticmethod
    def _notificar_responsables(db: Session, tenant_id: int, reporte: ReporteRobo, serie: Optional[str]) -> None:
        """Aviso in-app a los administradores de la empresa (best-effort: no revierte el reporte)."""
        tipo = "robado" if reporte.tipo == "robo" else "perdido"
        referencia = serie or reporte.imei or reporte.numeroserie or f"reporte {reporte.idreporte}"
        try:
            PushGateway.notify_tenant(
                db, tenant_id,
                titulo=f"Dispositivo reportado como {tipo}",
                contenido=f"Se reportó como {tipo} el dispositivo {referencia}. Queda bloqueado para venta y transferencia.",
                enlaceaccion="/stolen-devices",
                roles=_ROLES_A_NOTIFICAR,
            )
        except Exception:  # pragma: no cover - la notificacion nunca debe impedir el reporte
            pass


@router.post("", response_model=ReporteRoboResponse, status_code=status.HTTP_201_CREATED)
def crear_reporte(
    payload: CreateReporteRoboRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_gestion),
):
    tenant_id = resolve_tenant_id(db, current_user)
    if payload.fechahecho > get_bolivia_now().date():
        raise HTTPException(status_code=400, detail="La fecha del hecho no puede estar en el futuro.")

    unidad = StolenDeviceController._buscar_unidad(
        db, tenant_id, payload.idunidad, payload.imei, payload.numeroserie
    )
    if payload.idunidad is not None and unidad is None:
        raise HTTPException(status_code=404, detail="La unidad indicada no existe en su empresa.")

    # No puede haber dos reportes activos del mismo equipo (por unidad, IMEI o serie)
    duplicado = select(ReporteRobo.idreporte).where(
        ReporteRobo.idtenant == tenant_id, ReporteRobo.estado == "activo"
    )
    criterios = []
    if unidad is not None:
        criterios.append(ReporteRobo.idunidad == unidad.idunidad)
    if payload.imei:
        criterios.append(ReporteRobo.imei == payload.imei)
    if payload.numeroserie:
        criterios.append(func.lower(ReporteRobo.numeroserie) == payload.numeroserie.lower())
    if db.execute(duplicado.where(or_(*criterios)).limit(1)).first():
        raise HTTPException(status_code=409, detail="Este dispositivo ya tiene un reporte activo de robo o pérdida.")

    reporte = ReporteRobo(
        idtenant=tenant_id,
        idunidad=unidad.idunidad if unidad else None,
        imei=payload.imei,
        numeroserie=payload.numeroserie,
        tipo=payload.tipo,
        estado="activo",
        fechahecho=payload.fechahecho,
        lugar=payload.lugar,
        descripcion=payload.descripcion,
        numerodenuncia=payload.numerodenuncia,
        idusuarioreporta=current_user.idusuario,
        fechareporte=get_bolivia_now(),
    )
    db.add(reporte)
    db.flush()
    StolenDeviceController._notificar_responsables(
        db, tenant_id, reporte, unidad.numeroserie if unidad else None
    )
    db.commit()
    db.refresh(reporte)
    return StolenDeviceController._to_response(db, reporte)


@router.get("", response_model=ReporteRoboListResponse)
def listar_reportes(
    estado: Optional[str] = Query(None, pattern="^(activo|recuperado|descartado)$"),
    tipo: Optional[str] = Query(None, pattern="^(robo|perdida)$"),
    q: Optional[str] = Query(None, description="IMEI, número de serie o número de denuncia"),
    desde: Optional[date] = Query(None, description="Fecha del hecho desde"),
    hasta: Optional[date] = Query(None, description="Fecha del hecho hasta"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    tenant_id = resolve_tenant_id(db, current_user)
    consulta = select(ReporteRobo).where(ReporteRobo.idtenant == tenant_id)
    if estado:
        consulta = consulta.where(ReporteRobo.estado == estado)
    if tipo:
        consulta = consulta.where(ReporteRobo.tipo == tipo)
    if desde:
        consulta = consulta.where(ReporteRobo.fechahecho >= desde)
    if hasta:
        consulta = consulta.where(ReporteRobo.fechahecho <= hasta)
    if q and q.strip():
        patron = f"%{q.strip().lower()}%"
        # Tambien busca por los datos de la unidad enlazada (IMEI/serie guardados en la unidad)
        consulta = consulta.outerjoin(UnidadProducto, UnidadProducto.idunidad == ReporteRobo.idunidad).where(or_(
            func.lower(ReporteRobo.imei).like(patron),
            func.lower(ReporteRobo.numeroserie).like(patron),
            func.lower(ReporteRobo.numerodenuncia).like(patron),
            func.lower(UnidadProducto.numeroserie).like(patron),
            UnidadProducto.imei1.like(patron),
            UnidadProducto.imei2.like(patron),
        ))
    total = db.execute(select(func.count()).select_from(consulta.subquery())).scalar_one()
    reportes = db.execute(
        consulta.order_by(ReporteRobo.fechareporte.desc(), ReporteRobo.idreporte.desc()).offset(skip).limit(limit)
    ).scalars().all()
    return ReporteRoboListResponse(
        total=total, items=[StolenDeviceController._to_response(db, r) for r in reportes]
    )


# Ruta fija antes de /{idreporte} para que "check" no se interprete como un id
@router.get("/check", response_model=VerificacionRoboResponse)
def verificar_dispositivo(
    idunidad: Optional[int] = Query(None),
    imei: Optional[str] = Query(None, max_length=50),
    numeroserie: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    """Uso interno autenticado: ¿hay reporte activo para este equipo en la empresa activa?"""
    if idunidad is None and not imei and not numeroserie:
        raise HTTPException(status_code=400, detail="Indique idunidad, imei o numeroserie.")
    tenant_id = resolve_tenant_id(db, current_user)
    condiciones = []
    if idunidad is not None:
        condiciones.append(ReporteRobo.idunidad == idunidad)
    if imei:
        condiciones.append(ReporteRobo.imei == imei.strip())
    if numeroserie:
        condiciones.append(func.lower(ReporteRobo.numeroserie) == numeroserie.strip().lower())
    # Si el equipo esta registrado, tambien se comparan sus IMEI y serie reales
    unidad = StolenDeviceController._buscar_unidad(db, tenant_id, idunidad, imei, numeroserie)
    if unidad is not None:
        reporte = buscar_reporte_activo(db, unidad, solo_empresa=True)
    else:
        reporte = db.execute(
            select(ReporteRobo).where(
                ReporteRobo.idtenant == tenant_id, ReporteRobo.estado == "activo", or_(*condiciones)
            ).order_by(ReporteRobo.fechareporte.desc()).limit(1)
        ).scalar_one_or_none()
    if not reporte:
        return VerificacionRoboResponse(reportado=False)
    return VerificacionRoboResponse(
        reportado=True, idreporte=reporte.idreporte, tipo=reporte.tipo, fechahecho=reporte.fechahecho
    )


@router.get("/{idreporte}", response_model=ReporteRoboResponse)
def obtener_reporte(
    idreporte: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    tenant_id = resolve_tenant_id(db, current_user)
    reporte = StolenDeviceController._get_reporte(db, tenant_id, idreporte)
    return StolenDeviceController._to_response(db, reporte)


@router.patch("/{idreporte}/resolve", response_model=ReporteRoboResponse)
def resolver_reporte(
    idreporte: int,
    payload: ResolverReporteRoboRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_gestion),
):
    tenant_id = resolve_tenant_id(db, current_user)
    reporte = StolenDeviceController._get_reporte(db, tenant_id, idreporte)
    if reporte.estado != "activo":
        raise HTTPException(status_code=409, detail=f"El reporte ya fue resuelto (estado: {reporte.estado}).")
    reporte.estado = payload.estado
    reporte.observacionresolucion = payload.observacion.strip()
    reporte.fecharesolucion = get_bolivia_now()
    reporte.idusuarioresuelve = current_user.idusuario
    db.commit()
    db.refresh(reporte)
    return StolenDeviceController._to_response(db, reporte)
