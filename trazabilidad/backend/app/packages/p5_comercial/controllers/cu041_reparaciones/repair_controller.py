"""CU-041 - Gestionar servicio técnico y reparaciones."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.controllers.shared import (
    get_bolivia_now, require_roles, resolve_tenant_id, validar_fecha_no_futura,
)
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p5_comercial.controllers.cu028_historial_consumidor.consumer_history_controller import (
    _resolve_cliente,
)
from app.packages.p5_comercial.controllers.cu041_reparaciones.repair_service import (
    ESTADOS_ABIERTOS, TRANSICIONES, orden_abierta_de_unidad,
)
from app.packages.p5_comercial.models.cu031_garantias.garantia import GarantiaUnidad
from app.packages.p5_comercial.models.cu041_reparaciones.orden_servicio import (
    OrdenServicio, OrdenServicioRepuesto,
)
from app.packages.p5_comercial.views.cu041_reparaciones.repair_views import (
    CambiarEstadoOrdenRequest, CreateOrdenServicioRequest, CreateRepuestoRequest,
    GarantiaOrdenInfo, OrdenServicioListResponse, OrdenServicioResponse, RepuestoResponse,
)
from app.services.push_gateway import PushGateway
from app.services.record_notarization_service import BASE_EVENTO_REPARACION, notarizar_registro
from app.services.unit_ownership_service import dueno_actual_id

router = APIRouter(prefix="/repairs", tags=["Servicio Técnico y Reparaciones (CU-041)"])
unit_repairs_router = APIRouter(prefix="/units", tags=["Servicio Técnico y Reparaciones (CU-041)"])

_ROLES_GESTION = ("SuperAdministrador", "AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa")
_requires_gestion = require_roles(*_ROLES_GESTION)
_requires_lectura = require_roles(*_ROLES_GESTION, "Auditor")
_requires_consumidor = require_roles("Consumidor")

_CERO = Decimal("0.00")


class RepairController:

    # ---------- consultas auxiliares ----------
    @staticmethod
    def _get_orden(db: Session, tenant_id: int, idorden: int) -> OrdenServicio:
        orden = db.execute(
            select(OrdenServicio).where(OrdenServicio.idorden == idorden, OrdenServicio.idtenant == tenant_id)
        ).scalar_one_or_none()
        if not orden:
            raise HTTPException(status_code=404, detail=f"Orden de servicio {idorden} no encontrada.")
        return orden

    @staticmethod
    def _total_repuestos(orden: OrdenServicio) -> Decimal:
        return sum((r.cantidad * r.costounitariousd for r in orden.repuestos), _CERO).quantize(Decimal("0.01"))

    @staticmethod
    def _recalcular_costo(orden: OrdenServicio) -> None:
        """Si no la cubre la garantía, el costo al cliente es la suma de los repuestos."""
        orden.costousd = _CERO if orden.cubiertagarantia else RepairController._total_repuestos(orden)

    @staticmethod
    def _garantia_vigente(db: Session, idunidad: int, hoy: date) -> Optional[GarantiaUnidad]:
        return db.execute(
            select(GarantiaUnidad).where(
                GarantiaUnidad.idunidad == idunidad,
                GarantiaUnidad.fechainicio <= hoy,
                GarantiaUnidad.fechafin >= hoy,
            )
        ).scalar_one_or_none()

    @staticmethod
    def _siguiente_codigo(db: Session, tenant_id: int, anio: int) -> str:
        """OS-AAAA-NNNNNN, correlativo por empresa y año."""
        prefijo = f"OS-{anio}-"
        ultimo = db.execute(
            select(func.max(OrdenServicio.codigoorden)).where(
                OrdenServicio.idtenant == tenant_id, OrdenServicio.codigoorden.like(f"{prefijo}%")
            )
        ).scalar_one_or_none()
        numero = int(ultimo.rsplit("-", 1)[1]) + 1 if ultimo else 1
        return f"{prefijo}{numero:06d}"

    @staticmethod
    def _to_response(db: Session, o: OrdenServicio, con_repuestos: bool = True) -> OrdenServicioResponse:
        fila = db.execute(
            select(UnidadProducto.numeroserie, Producto.nombre, VarianteProducto.capacidad, VarianteProducto.color)
            .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
            .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
            .where(UnidadProducto.idunidad == o.idunidad)
        ).first()
        serie, modelo = (fila[0], " ".join(p for p in fila[1:] if p)) if fila else (None, None)
        cliente = db.get(ActorCadena, o.idcliente) if o.idcliente else None
        garantia = db.get(GarantiaUnidad, o.idgarantia) if o.idgarantia else None
        return OrdenServicioResponse(
            idorden=o.idorden, codigoorden=o.codigoorden, idunidad=o.idunidad, numeroserie=serie,
            modelo=modelo, idcliente=o.idcliente, clientenombre=cliente.nombre if cliente else None,
            fechaingreso=o.fechaingreso, fechaestimada=o.fechaestimada, fechaentrega=o.fechaentrega,
            estado=o.estado, descripcionfalla=o.descripcionfalla, diagnostico=o.diagnostico,
            costousd=o.costousd, cubiertagarantia=o.cubiertagarantia, idgarantia=o.idgarantia,
            garantia=GarantiaOrdenInfo(
                idgarantia=garantia.idgarantia, fechainicio=garantia.fechainicio,
                fechafin=garantia.fechafin, proveedor=garantia.proveedor,
            ) if garantia else None,
            totalrepuestosusd=RepairController._total_repuestos(o),
            txhash=o.txhash, payloadhash=o.payloadhash,
            repuestos=[
                RepuestoResponse(
                    idrepuesto=r.idrepuesto, descripcion=r.descripcion,
                    numeroserierepuesto=r.numeroserierepuesto, cantidad=r.cantidad,
                    costounitariousd=r.costounitariousd,
                    subtotalusd=(r.cantidad * r.costounitariousd).quantize(Decimal("0.01")),
                ) for r in o.repuestos
            ] if con_repuestos else [],
        )

    @staticmethod
    def _notificar_listo(db: Session, tenant_id: int, orden: OrdenServicio) -> None:
        """Avisa al cliente que su equipo está listo (best-effort)."""
        try:
            cliente = db.get(ActorCadena, orden.idcliente) if orden.idcliente else None
            if not cliente or not cliente.email:
                return
            idut = db.execute(
                select(UsuarioTenant.idusuariotenant)
                .join(User, User.idusuario == UsuarioTenant.idusuario)
                .where(UsuarioTenant.idtenant == tenant_id, func.lower(User.email) == cliente.email.lower())
            ).scalars().first()
            if idut:
                PushGateway.notify_user(
                    db, idut, "Tu dispositivo está listo para retirar",
                    f"La orden {orden.codigoorden} terminó. Puedes retirar tu dispositivo en el servicio técnico.",
                    "/repairs/mine",
                )
        except Exception:  # pragma: no cover - nunca debe impedir el cambio de estado
            pass

    @staticmethod
    def _anclar_entrega(orden: OrdenServicio, idtenant: int) -> None:
        """Ancla el evento 'reparacion' (best-effort): si falla, la orden queda entregada igual."""
        payload = {
            "codigoorden": orden.codigoorden,
            "idunidad": orden.idunidad,
            "fechaentrega": orden.fechaentrega.isoformat() if orden.fechaentrega else None,
            "estado": orden.estado,
            "costousd": str(orden.costousd),
        }
        orden.payloadhash, orden.txhash = notarizar_registro(
            base_evento=BASE_EVENTO_REPARACION, idregistro=orden.idorden, idtenant=idtenant,
            tipo_evento="reparacion", fecha=orden.fechaentrega or get_bolivia_now(), payload=payload,
        )


@router.post("", response_model=OrdenServicioResponse, status_code=status.HTTP_201_CREATED)
def crear_orden(
    payload: CreateOrdenServicioRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_gestion),
):
    tenant_id = resolve_tenant_id(db, current_user)
    unidad = db.execute(
        select(UnidadProducto).where(
            UnidadProducto.idunidad == payload.idunidad, UnidadProducto.idtenant == tenant_id
        ).with_for_update()
    ).scalar_one_or_none()
    if not unidad:
        raise HTTPException(status_code=404, detail="La unidad no existe en su empresa.")
    if str(unidad.estado) != "vendido":
        raise HTTPException(
            status_code=400,
            detail="Solo se pueden recibir en servicio técnico unidades vendidas (en poder de un cliente).",
        )
    if orden_abierta_de_unidad(db, unidad.idunidad):
        raise HTTPException(status_code=409, detail="La unidad ya tiene una orden de servicio abierta.")

    idcliente = payload.idcliente if payload.idcliente is not None else dueno_actual_id(db, unidad.idunidad)
    if idcliente is None:
        raise HTTPException(status_code=400, detail="No se pudo determinar el cliente dueño de la unidad.")
    cliente = db.execute(
        select(ActorCadena).where(ActorCadena.idactor == idcliente, ActorCadena.idtenant == tenant_id)
    ).scalar_one_or_none()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado en su empresa.")

    ahora = get_bolivia_now()
    if payload.fechaestimada and payload.fechaestimada.date() < ahora.date():
        raise HTTPException(status_code=400, detail="La fecha estimada no puede ser anterior a hoy.")
    garantia = RepairController._garantia_vigente(db, unidad.idunidad, ahora.date())

    orden = None
    for _ in range(3):  # reintento ante choque del correlativo (dos altas simultáneas)
        try:
            with db.begin_nested():
                orden = OrdenServicio(
                    idtenant=tenant_id, idunidad=unidad.idunidad, idcliente=cliente.idactor,
                    idgarantia=garantia.idgarantia if garantia else None,
                    cubiertagarantia=garantia is not None,
                    codigoorden=RepairController._siguiente_codigo(db, tenant_id, ahora.year),
                    fechaingreso=ahora, fechaestimada=payload.fechaestimada, estado="recibido",
                    descripcionfalla=payload.descripcionfalla, costousd=_CERO,
                    idusuario=current_user.idusuario,
                )
                db.add(orden)
                db.flush()
            break
        except IntegrityError:
            orden = None
    if orden is None:
        raise HTTPException(status_code=409, detail="No se pudo generar el código de la orden. Intente de nuevo.")
    db.commit()
    db.refresh(orden)
    return RepairController._to_response(db, orden)


@router.get("", response_model=OrdenServicioListResponse)
def listar_ordenes(
    estado: Optional[str] = Query(None, pattern="^(recibido|en_diagnostico|en_reparacion|listo|entregado|rechazado)$"),
    cubiertagarantia: Optional[bool] = Query(None),
    q: Optional[str] = Query(None, description="Código de orden, número de serie o IMEI"),
    desde: Optional[date] = Query(None, description="Fecha de ingreso desde"),
    hasta: Optional[date] = Query(None, description="Fecha de ingreso hasta"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    tenant_id = resolve_tenant_id(db, current_user)
    consulta = select(OrdenServicio).where(OrdenServicio.idtenant == tenant_id)
    if estado:
        consulta = consulta.where(OrdenServicio.estado == estado)
    if cubiertagarantia is not None:
        consulta = consulta.where(OrdenServicio.cubiertagarantia.is_(cubiertagarantia))
    if desde:
        consulta = consulta.where(OrdenServicio.fechaingreso >= datetime.combine(desde, time.min))
    if hasta:
        consulta = consulta.where(OrdenServicio.fechaingreso < datetime.combine(hasta + timedelta(days=1), time.min))
    if q and q.strip():
        patron = f"%{q.strip().lower()}%"
        consulta = consulta.join(UnidadProducto, UnidadProducto.idunidad == OrdenServicio.idunidad).where(or_(
            func.lower(OrdenServicio.codigoorden).like(patron),
            func.lower(UnidadProducto.numeroserie).like(patron),
            UnidadProducto.imei1.like(patron),
            UnidadProducto.imei2.like(patron),
        ))
    total = db.execute(select(func.count()).select_from(consulta.subquery())).scalar_one()
    ordenes = db.execute(
        consulta.order_by(OrdenServicio.fechaingreso.desc(), OrdenServicio.idorden.desc()).offset(skip).limit(limit)
    ).scalars().all()
    return OrdenServicioListResponse(
        total=total, items=[RepairController._to_response(db, o, con_repuestos=False) for o in ordenes]
    )


# Ruta fija antes de /{idorden}
@router.get("/mine", response_model=OrdenServicioListResponse)
def mis_reparaciones(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_consumidor),
):
    """Reparaciones del consumidor autenticado.

    Decisión: la identidad del consumidor se resuelve igual que en CU-028 (`/consumer/history`):
    el actor de la empresa cuyo correo coincide con el del usuario. Se reutiliza `_resolve_cliente`.
    """
    tenant_id = resolve_tenant_id(db, current_user)
    cliente = _resolve_cliente(db, current_user, tenant_id, None)
    consulta = select(OrdenServicio).where(
        OrdenServicio.idtenant == tenant_id, OrdenServicio.idcliente == cliente.idactor
    )
    total = db.execute(select(func.count()).select_from(consulta.subquery())).scalar_one()
    ordenes = db.execute(
        consulta.order_by(OrdenServicio.fechaingreso.desc()).offset(skip).limit(limit)
    ).scalars().all()
    return OrdenServicioListResponse(
        total=total, items=[RepairController._to_response(db, o) for o in ordenes]
    )


@router.get("/{idorden}", response_model=OrdenServicioResponse)
def obtener_orden(
    idorden: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    tenant_id = resolve_tenant_id(db, current_user)
    return RepairController._to_response(db, RepairController._get_orden(db, tenant_id, idorden))


@router.patch("/{idorden}/status", response_model=OrdenServicioResponse)
def cambiar_estado(
    idorden: int,
    payload: CambiarEstadoOrdenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_gestion),
):
    tenant_id = resolve_tenant_id(db, current_user)
    orden = RepairController._get_orden(db, tenant_id, idorden)
    permitidos = TRANSICIONES[orden.estado]
    if payload.estado not in permitidos:
        siguientes = ", ".join(permitidos) if permitidos else "ninguno (la orden está cerrada)"
        raise HTTPException(
            status_code=409,
            detail=f"No se puede pasar de '{orden.estado}' a '{payload.estado}'. Estados permitidos: {siguientes}.",
        )

    if payload.diagnostico and payload.diagnostico.strip():
        orden.diagnostico = payload.diagnostico.strip()
    if orden.estado == "en_diagnostico" and not (orden.diagnostico or "").strip():
        raise HTTPException(status_code=400, detail="El diagnóstico es obligatorio para salir de 'en_diagnostico'.")

    if payload.estado == "entregado":
        if payload.fechaentrega is None:
            raise HTTPException(status_code=400, detail="La fecha de entrega es obligatoria al entregar el equipo.")
        validar_fecha_no_futura(payload.fechaentrega, "fecha de entrega")
        # Se compara al minuto: la pantalla envía la hora sin segundos
        if payload.fechaentrega.replace(second=0, microsecond=0) < orden.fechaingreso.replace(second=0, microsecond=0):
            raise HTTPException(status_code=400, detail="La fecha de entrega no puede ser anterior al ingreso.")
        orden.fechaentrega = payload.fechaentrega

    # Costo al cliente: la garantía lo deja en 0; si no, se acepta el valor enviado
    if orden.cubiertagarantia:
        orden.costousd = _CERO
    elif payload.costousd is not None:
        orden.costousd = payload.costousd

    orden.estado = payload.estado
    if payload.estado == "entregado":
        RepairController._anclar_entrega(orden, tenant_id)
    if payload.estado == "listo":
        RepairController._notificar_listo(db, tenant_id, orden)
    db.commit()
    db.refresh(orden)
    return RepairController._to_response(db, orden)


@router.post("/{idorden}/parts", response_model=OrdenServicioResponse, status_code=status.HTTP_201_CREATED)
def agregar_repuesto(
    idorden: int,
    payload: CreateRepuestoRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_gestion),
):
    tenant_id = resolve_tenant_id(db, current_user)
    orden = RepairController._get_orden(db, tenant_id, idorden)
    if orden.estado not in ESTADOS_ABIERTOS:
        raise HTTPException(status_code=409, detail="No se pueden modificar los repuestos de una orden cerrada.")
    orden.repuestos.append(OrdenServicioRepuesto(
        descripcion=payload.descripcion.strip(), numeroserierepuesto=payload.numeroserierepuesto,
        cantidad=payload.cantidad, costounitariousd=payload.costounitariousd,
    ))
    db.flush()
    RepairController._recalcular_costo(orden)
    db.commit()
    db.refresh(orden)
    return RepairController._to_response(db, orden)


@router.delete("/{idorden}/parts/{idrepuesto}", response_model=OrdenServicioResponse)
def quitar_repuesto(
    idorden: int,
    idrepuesto: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_gestion),
):
    tenant_id = resolve_tenant_id(db, current_user)
    orden = RepairController._get_orden(db, tenant_id, idorden)
    if orden.estado not in ESTADOS_ABIERTOS:
        raise HTTPException(status_code=409, detail="No se pueden modificar los repuestos de una orden cerrada.")
    repuesto = next((r for r in orden.repuestos if r.idrepuesto == idrepuesto), None)
    if repuesto is None:
        raise HTTPException(status_code=404, detail=f"Repuesto {idrepuesto} no encontrado en la orden.")
    orden.repuestos.remove(repuesto)
    db.flush()
    RepairController._recalcular_costo(orden)
    db.commit()
    db.refresh(orden)
    return RepairController._to_response(db, orden)


@unit_repairs_router.get("/{idunidad}/repairs", response_model=OrdenServicioListResponse)
def historial_de_unidad(
    idunidad: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    tenant_id = resolve_tenant_id(db, current_user)
    existe = db.execute(
        select(UnidadProducto.idunidad).where(
            UnidadProducto.idunidad == idunidad, UnidadProducto.idtenant == tenant_id
        )
    ).first()
    if not existe:
        raise HTTPException(status_code=404, detail="La unidad no existe en su empresa.")
    ordenes = db.execute(
        select(OrdenServicio).where(
            OrdenServicio.idunidad == idunidad, OrdenServicio.idtenant == tenant_id
        ).order_by(OrdenServicio.fechaingreso.desc())
    ).scalars().all()
    return OrdenServicioListResponse(
        total=len(ordenes), items=[RepairController._to_response(db, o) for o in ordenes]
    )
