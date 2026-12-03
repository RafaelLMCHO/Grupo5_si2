"""CU-043 - Transferencia de propiedad certificada (P5)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from app.controllers.shared import (
    get_bolivia_now, get_idusuariotenant, get_user_role_names, require_roles, resolve_tenant_id,
)
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p5_comercial.controllers.cu028_historial_consumidor.consumer_history_controller import (
    _resolve_cliente,
)
from app.packages.p5_comercial.controllers.cu043_transferencias import transfer_service as reglas
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import (
    PropietarioUnidad, TransferenciaPropiedad,
)
from app.packages.p5_comercial.views.cu043_transferencias.transfer_views import (
    AceptarTransferenciaRequest, CreateTransferenciaRequest, DispositivoPropio, DispositivoPropioListResponse,
    PropietarioListResponse, PropietarioResponse,
    TransferenciaListResponse, TransferenciaPrevia, TransferenciaResponse,
)
from app.services.record_notarization_service import BASE_EVENTO_TRANSFERENCIA, notarizar_registro
from app.services.unit_ownership_service import propietario_actual, ultima_venta_de_unidad
from app.services.unit_state_service import UnitAvailabilityService

router = APIRouter(prefix="/transfers", tags=["Transferencia de Propiedad (CU-043)"])
unit_owners_router = APIRouter(prefix="/units", tags=["Transferencia de Propiedad (CU-043)"])

_GESTORES = ("SuperAdministrador", "AdministradorEmpresa", "GestorVentasPostventa")
_requires_participante = require_roles(*_GESTORES, "Consumidor")
_requires_lectura = require_roles(*_GESTORES, "Auditor", "Consumidor")
_requires_consumidor = require_roles("Consumidor")
_requires_historial = require_roles(*_GESTORES, "GestorOperaciones", "Auditor")
_requires_gestor = require_roles(*_GESTORES)


class _Contexto:
    """Quién consulta: empresa activa y si actúa como gestor (todo lo de la empresa) o como consumidor."""

    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.tenant_id = resolve_tenant_id(db, user)
        roles = set(get_user_role_names(db, get_idusuariotenant(db, user)))
        if "SuperAdministrador" in (getattr(user, "roles", []) or []):
            roles.add("SuperAdministrador")
        self.es_gestor = bool(roles & set(_GESTORES))
        self.es_auditor = "Auditor" in roles
        self._cliente: Optional[ActorCadena] = None

    def cliente(self) -> ActorCadena:
        """Actor cliente del usuario: el de su empresa con el mismo correo (igual que CU-028)."""
        if self._cliente is None:
            self._cliente = _resolve_cliente(self.db, self.user, self.tenant_id, None)
        return self._cliente

    def idcliente_o_none(self) -> Optional[int]:
        try:
            return self.cliente().idactor
        except HTTPException:
            return None


def _enmascarar(nombre: Optional[str]) -> Optional[str]:
    """'Juan Pérez' -> 'J*** P***' (para el Auditor, que no necesita ver el nombre completo)."""
    if not nombre:
        return nombre
    return " ".join(p[0] + "***" for p in nombre.split())


def _get_transferencia(db: Session, tenant_id: int, idtransferencia: int, bloquear: bool = False) -> TransferenciaPropiedad:
    stmt = select(TransferenciaPropiedad).where(
        TransferenciaPropiedad.idtransferencia == idtransferencia, TransferenciaPropiedad.idtenant == tenant_id
    )
    t = db.execute(stmt.with_for_update() if bloquear else stmt).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail=f"Transferencia {idtransferencia} no encontrada.")
    return t


def _info_unidad(db: Session, idunidad: int):
    fila = db.execute(
        select(UnidadProducto.numeroserie, Producto.nombre, VarianteProducto.capacidad, VarianteProducto.color)
        .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
        .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
        .where(UnidadProducto.idunidad == idunidad)
    ).first()
    return (fila[0], " ".join(p for p in fila[1:] if p)) if fila else (None, None)


def _to_response(db: Session, t: TransferenciaPropiedad, mostrar_codigo: bool, enmascarar: bool = False) -> TransferenciaResponse:
    serie, modelo = _info_unidad(db, t.idunidad)
    cedente = db.get(ActorCadena, t.idcedente)
    receptor = db.get(ActorCadena, t.idreceptor) if t.idreceptor else None
    nombre = (lambda a: (_enmascarar(a.nombre) if enmascarar else a.nombre) if a else None)
    return TransferenciaResponse(
        idtransferencia=t.idtransferencia, idunidad=t.idunidad, numeroserie=serie, modelo=modelo,
        idcedente=t.idcedente, cedentenombre=nombre(cedente), idreceptor=t.idreceptor, receptornombre=nombre(receptor),
        codigo=t.codigo if mostrar_codigo else None, estado=t.estado, fechasolicitud=t.fechasolicitud,
        fechavencimiento=t.fechavencimiento, fecharespuesta=t.fecharespuesta, nota=t.nota,
        txhash=t.txhash, payloadhash=t.payloadhash,
    )


def _es_cedente(ctx: _Contexto, t: TransferenciaPropiedad) -> bool:
    return ctx.idcliente_o_none() == t.idcedente


def _respuesta(ctx: _Contexto, t: TransferenciaPropiedad) -> TransferenciaResponse:
    return _to_response(ctx.db, t, mostrar_codigo=ctx.es_gestor or _es_cedente(ctx, t),
                        enmascarar=ctx.es_auditor and not ctx.es_gestor)


def _exigir_pendiente_vigente(db: Session, t: TransferenciaPropiedad) -> None:
    """Si el plazo terminó la marca 'vencida' (y lo guarda) y responde 410; si ya no está pendiente, 409."""
    if t.estado == "pendiente" and t.fechavencimiento < get_bolivia_now():
        t.estado = "vencida"
        db.commit()
    if t.estado == "vencida":
        raise HTTPException(status_code=410, detail="El código de transferencia venció. Solicite uno nuevo al propietario.")
    if t.estado != "pendiente":
        raise HTTPException(status_code=409, detail=f"La transferencia ya está '{t.estado}'.")


# ---------------------------------------------------------------- crear
@router.post("", response_model=TransferenciaResponse, status_code=201)
def iniciar_transferencia(
    payload: CreateTransferenciaRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_participante),
):
    ctx = _Contexto(db, current_user)
    ahora = get_bolivia_now()
    reglas.expirar_transferencias_vencidas(db, ahora, ctx.tenant_id)
    unidad = UnitAvailabilityService.lock_units(db, ctx.tenant_id, [payload.idunidad])[0]
    if str(unidad.estado) != "vendido":
        raise HTTPException(status_code=409, detail="Solo se puede transferir una unidad que esté vendida a un cliente.")

    actual = propietario_actual(db, unidad)
    if actual is None:
        raise HTTPException(status_code=409, detail="La unidad no tiene un propietario registrado.")
    if ctx.es_gestor:
        if payload.idcedente is not None and payload.idcedente != actual.idcliente:
            raise HTTPException(status_code=409, detail="El cedente indicado no es el propietario actual de la unidad.")
    elif ctx.cliente().idactor != actual.idcliente:
        raise HTTPException(status_code=403, detail="Solo el propietario actual puede transferir esta unidad.")

    if db.execute(
        select(TransferenciaPropiedad.idtransferencia).where(
            TransferenciaPropiedad.idunidad == unidad.idunidad, TransferenciaPropiedad.estado == "pendiente"
        )
    ).first():
        raise HTTPException(status_code=409, detail="La unidad ya tiene una transferencia pendiente.")
    reglas.validar_unidad_transferible(db, unidad)

    t = TransferenciaPropiedad(
        idtenant=ctx.tenant_id, idunidad=unidad.idunidad, idcedente=actual.idcliente,
        codigo=reglas.generar_codigo(db), estado="pendiente", fechasolicitud=ahora,
        fechavencimiento=reglas.vencimiento_desde(ahora), nota=(payload.nota or "").strip() or None,
        idusuario=current_user.idusuario,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return _respuesta(ctx, t)


# ---------------------------------------------------------------- aceptar
@router.post("/accept", response_model=TransferenciaResponse)
def aceptar_transferencia(
    payload: AceptarTransferenciaRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_consumidor),
):
    ctx = _Contexto(db, current_user)
    t = db.execute(
        select(TransferenciaPropiedad).where(
            TransferenciaPropiedad.codigo == payload.codigo, TransferenciaPropiedad.idtenant == ctx.tenant_id
        ).with_for_update()
    ).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Código de transferencia no válido para su empresa.")
    _exigir_pendiente_vigente(db, t)

    receptor = ctx.cliente()
    if receptor.idactor == t.idcedente:
        raise HTTPException(status_code=409, detail="El receptor no puede ser el mismo propietario que cede la unidad.")

    # Todo desde aquí es una sola transacción: cierra al dueño anterior y abre al nuevo
    unidad = UnitAvailabilityService.lock_units(db, ctx.tenant_id, [t.idunidad])[0]
    reglas.validar_unidad_transferible(db, unidad)
    actual = propietario_actual(db, unidad)
    if actual is None or actual.idcliente != t.idcedente:
        raise HTTPException(status_code=409, detail="El cedente ya no es el propietario de la unidad.")

    ahora = get_bolivia_now()
    actual.hasta = ahora
    db.flush()  # libera el índice único (una sola fila abierta por unidad) antes de abrir la nueva
    db.add(PropietarioUnidad(
        idtenant=ctx.tenant_id, idunidad=unidad.idunidad, idcliente=receptor.idactor,
        desde=ahora, origen="transferencia", idtransferencia=t.idtransferencia,
    ))
    t.estado = "aceptada"
    t.idreceptor = receptor.idactor
    t.fecharespuesta = ahora
    db.flush()

    # Anclaje best-effort: si falla, la transferencia queda aceptada y sin txhash (ADR-018)
    t.payloadhash, t.txhash = notarizar_registro(
        base_evento=BASE_EVENTO_TRANSFERENCIA, idregistro=t.idtransferencia, idtenant=ctx.tenant_id,
        tipo_evento="transferencia", fecha=ahora,
        payload={
            "codigo": t.codigo, "unidad": unidad.numeroserie, "cedente": t.idcedente,
            "receptor": receptor.idactor, "fecha": ahora.isoformat(timespec="seconds"), "estado": "aceptada",
        },
    )
    reglas.notificar_actor(
        db, ctx.tenant_id, db.get(ActorCadena, t.idcedente), "Transferencia aceptada",
        f"{receptor.nombre} aceptó la transferencia de la unidad {unidad.numeroserie}.", "/transfers",
    )
    db.commit()
    db.refresh(t)
    return _respuesta(ctx, t)


# ---------------------------------------------------------------- consulta por código (receptor)
@router.get("/by-code/{codigo}", response_model=TransferenciaPrevia)
def consultar_por_codigo(
    codigo: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_consumidor),
):
    """Vista previa para el receptor antes de aceptar o rechazar; no expone datos de otras empresas."""
    ctx = _Contexto(db, current_user)
    reglas.expirar_transferencias_vencidas(db, get_bolivia_now(), ctx.tenant_id)
    t = db.execute(
        select(TransferenciaPropiedad).where(
            TransferenciaPropiedad.codigo == codigo.strip().upper(), TransferenciaPropiedad.idtenant == ctx.tenant_id
        )
    ).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Código de transferencia no válido para su empresa.")
    serie, modelo = _info_unidad(db, t.idunidad)
    cedente = db.get(ActorCadena, t.idcedente)
    db.commit()
    return TransferenciaPrevia(
        idtransferencia=t.idtransferencia, estado=t.estado, fechavencimiento=t.fechavencimiento,
        numeroserie=serie, modelo=modelo, cedentenombre=_enmascarar(cedente.nombre) if cedente else None,
    )


# ---------------------------------------------------------------- rechazar / cancelar
@router.post("/{idtransferencia}/reject", response_model=TransferenciaResponse)
def rechazar_transferencia(
    idtransferencia: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_consumidor),
):
    ctx = _Contexto(db, current_user)
    t = _get_transferencia(db, ctx.tenant_id, idtransferencia, bloquear=True)
    _exigir_pendiente_vigente(db, t)
    receptor = ctx.cliente()
    if receptor.idactor == t.idcedente:
        raise HTTPException(status_code=409, detail="El propietario que cede la unidad no puede rechazar su propia transferencia; cancélela.")
    t.estado = "rechazada"
    t.idreceptor = receptor.idactor
    t.fecharespuesta = get_bolivia_now()
    reglas.notificar_actor(
        db, ctx.tenant_id, db.get(ActorCadena, t.idcedente), "Transferencia rechazada",
        f"{receptor.nombre} rechazó la transferencia de la unidad #{t.idunidad}.", "/transfers",
    )
    db.commit()
    db.refresh(t)
    return _respuesta(ctx, t)


@router.post("/{idtransferencia}/cancel", response_model=TransferenciaResponse)
def cancelar_transferencia(
    idtransferencia: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_participante),
):
    ctx = _Contexto(db, current_user)
    t = _get_transferencia(db, ctx.tenant_id, idtransferencia, bloquear=True)
    if not ctx.es_gestor and not _es_cedente(ctx, t):
        raise HTTPException(status_code=403, detail="Solo el propietario que cede la unidad o un gestor puede cancelarla.")
    _exigir_pendiente_vigente(db, t)
    t.estado = "cancelada"
    t.fecharespuesta = get_bolivia_now()
    db.commit()
    db.refresh(t)
    return _respuesta(ctx, t)


# ---------------------------------------------------------------- listado y detalle
@router.get("", response_model=TransferenciaListResponse)
def listar_transferencias(
    estado: Optional[str] = Query(None, pattern="^(pendiente|aceptada|rechazada|cancelada|vencida)$"),
    q: Optional[str] = Query(None, max_length=50),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    ctx = _Contexto(db, current_user)
    reglas.expirar_transferencias_vencidas(db, get_bolivia_now(), ctx.tenant_id)
    db.commit()
    consulta = select(TransferenciaPropiedad).where(TransferenciaPropiedad.idtenant == ctx.tenant_id)
    if not (ctx.es_gestor or ctx.es_auditor):
        # Consumidor: solo las suyas, como cedente o como receptor
        yo = ctx.idcliente_o_none()
        if yo is None:
            return TransferenciaListResponse(total=0, items=[])
        consulta = consulta.where(or_(TransferenciaPropiedad.idcedente == yo, TransferenciaPropiedad.idreceptor == yo))
    if estado:
        consulta = consulta.where(TransferenciaPropiedad.estado == estado)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        consulta = consulta.join(UnidadProducto, UnidadProducto.idunidad == TransferenciaPropiedad.idunidad).where(
            or_(TransferenciaPropiedad.codigo.ilike(patron), UnidadProducto.numeroserie.ilike(patron))
        )
    total = db.execute(select(func.count()).select_from(consulta.subquery())).scalar_one()
    filas = db.execute(
        consulta.order_by(TransferenciaPropiedad.fechasolicitud.desc(), TransferenciaPropiedad.idtransferencia.desc())
        .offset(skip).limit(limit)
    ).scalars().all()
    return TransferenciaListResponse(total=total, items=[_respuesta(ctx, t) for t in filas])


@router.get("/my-devices", response_model=DispositivoPropioListResponse)
def mis_dispositivos(
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_consumidor),
):
    """Unidades que el consumidor posee hoy y puede transferir.

    Sale del dueño actual (fila abierta de `propietariounidad`, o la venta si aún no tiene fila), no del
    historial de compras: tras una transferencia la compra original sigue figurando al primer comprador.
    """
    ctx = _Contexto(db, current_user)
    yo = ctx.cliente().idactor
    fila_abierta = exists().where(PropietarioUnidad.idunidad == UnidadProducto.idunidad, PropietarioUnidad.hasta.is_(None))
    por_fila = select(PropietarioUnidad.idunidad).where(
        PropietarioUnidad.idtenant == ctx.tenant_id, PropietarioUnidad.idcliente == yo, PropietarioUnidad.hasta.is_(None)
    )
    por_venta = (
        select(VentaUnidad.idunidad)
        .join(VentaDetalle, VentaDetalle.idventadetalle == VentaUnidad.idventadetalle)
        .join(Venta, Venta.idventa == VentaDetalle.idventa)
        .join(UnidadProducto, UnidadProducto.idunidad == VentaUnidad.idunidad)
        .where(Venta.idtenant == ctx.tenant_id, Venta.idcliente == yo, ~fila_abierta)
    )
    pendiente = exists().where(
        TransferenciaPropiedad.idunidad == UnidadProducto.idunidad, TransferenciaPropiedad.estado == "pendiente"
    )
    filas = db.execute(
        select(UnidadProducto, pendiente.label("pendiente"))
        .where(
            UnidadProducto.idtenant == ctx.tenant_id, UnidadProducto.estado == "vendido",
            or_(UnidadProducto.idunidad.in_(por_fila), UnidadProducto.idunidad.in_(por_venta)),
        )
        .order_by(UnidadProducto.idunidad.desc())
    ).all()
    items = [
        DispositivoPropio(idunidad=u.idunidad, numeroserie=u.numeroserie, uuidpublico=u.uuidpublico,
                          modelo=_info_unidad(db, u.idunidad)[1], transferencia_pendiente=bool(pend))
        for u, pend in filas
    ]
    return DispositivoPropioListResponse(total=len(items), items=items)


@router.get("/{idtransferencia}", response_model=TransferenciaResponse)
def obtener_transferencia(
    idtransferencia: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_lectura),
):
    ctx = _Contexto(db, current_user)
    t = _get_transferencia(db, ctx.tenant_id, idtransferencia)
    if not (ctx.es_gestor or ctx.es_auditor):
        yo = ctx.idcliente_o_none()
        if yo is None or yo not in (t.idcedente, t.idreceptor):
            raise HTTPException(status_code=404, detail=f"Transferencia {idtransferencia} no encontrada.")
    return _respuesta(ctx, t)


# ---------------------------------------------------------------- historial de propietarios
@unit_owners_router.get("/{idunidad}/owners", response_model=PropietarioListResponse)
def historial_de_propietarios(
    idunidad: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(_requires_historial),
):
    """Historial cronológico. Solo lectura: si el dueño actual aún no tiene fila (unidad anterior a CU-043)
    se muestra la deducida de la última venta sin guardarla. El Auditor ve los nombres enmascarados."""
    ctx = _Contexto(db, current_user)
    unidad = db.execute(
        select(UnidadProducto).where(UnidadProducto.idunidad == idunidad, UnidadProducto.idtenant == ctx.tenant_id)
    ).scalar_one_or_none()
    if not unidad:
        raise HTTPException(status_code=404, detail="La unidad no existe en su empresa.")
    filas = db.execute(
        select(PropietarioUnidad).where(PropietarioUnidad.idunidad == idunidad).order_by(PropietarioUnidad.desde, PropietarioUnidad.idpropietario)
    ).scalars().all()
    venta = ultima_venta_de_unidad(db, idunidad)
    items = []
    for f in filas:
        items.append(dict(idpropietario=f.idpropietario, idcliente=f.idcliente, desde=f.desde,
                          hasta=f.hasta, origen=f.origen,
                          idventa=f.idventa, idtransferencia=f.idtransferencia))
    if venta is not None and not any(i["hasta"] is None for i in items):
        items.append(dict(idpropietario=None, idcliente=venta.idcliente, desde=venta.fechaventa, hasta=None,
                          origen="venta", idventa=venta.idventa, idtransferencia=None))
    enmascarar = not ctx.es_gestor
    hashes = dict(db.execute(
        select(TransferenciaPropiedad.idtransferencia, TransferenciaPropiedad.txhash)
        .where(TransferenciaPropiedad.idunidad == idunidad)
    ).all())
    respuesta = []
    for i in items:
        actor = db.get(ActorCadena, i["idcliente"])
        nombre = actor.nombre if actor else None
        respuesta.append(PropietarioResponse(
            **i, txhash=hashes.get(i["idtransferencia"]), clientenombre=_enmascarar(nombre) if enmascarar else nombre,
            actual=i["hasta"] is None,
        ))
    return PropietarioListResponse(idunidad=idunidad, total=len(respuesta), items=respuesta)
