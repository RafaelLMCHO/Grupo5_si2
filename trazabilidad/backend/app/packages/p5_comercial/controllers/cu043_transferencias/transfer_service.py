"""CU-043 - Reglas reutilizables de la transferencia de propiedad."""
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.packages.p4_trazabilidad.controllers.cu044_dispositivos_reportados.stolen_device_service import (
    unidad_tiene_reporte_activo,
)
from app.packages.p5_comercial.controllers.cu041_reparaciones.repair_service import (
    unidad_tiene_reparacion_abierta,
)
from app.packages.p5_comercial.models.cu029_devoluciones.devolucion import Devolucion
from app.packages.p5_comercial.models.cu030_asignacion_devolucion.devolucion_unidad import DevolucionUnidad
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import TransferenciaPropiedad
from app.services.push_gateway import PushGateway

# Alfabeto legible: sin 0/O ni 1/I para que el código se pueda dictar sin confusiones
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LARGO_CODIGO = 10
HORAS_VIGENCIA = 72


def generar_codigo(db: Session) -> str:
    """Código aleatorio criptográficamente seguro, único en toda la plataforma."""
    for _ in range(20):
        codigo = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_CODIGO))
        if not db.execute(
            select(TransferenciaPropiedad.idtransferencia).where(TransferenciaPropiedad.codigo == codigo)
        ).first():
            return codigo
    raise HTTPException(status_code=500, detail="No se pudo generar un código de transferencia único.")


def vencimiento_desde(ahora: datetime) -> datetime:
    return ahora + timedelta(hours=HORAS_VIGENCIA)


def expirar_transferencias_vencidas(db: Session, ahora: datetime, tenant_id: Optional[int] = None) -> int:
    """Pasa a 'vencida' las pendientes cuyo plazo terminó (mismo patrón que el auto-vencimiento de suscripciones)."""
    stmt = (
        update(TransferenciaPropiedad)
        .where(TransferenciaPropiedad.estado == "pendiente", TransferenciaPropiedad.fechavencimiento < ahora)
        .values(estado="vencida")
    )
    if tenant_id is not None:
        stmt = stmt.where(TransferenciaPropiedad.idtenant == tenant_id)
    return db.execute(stmt).rowcount or 0


def unidad_tiene_devolucion_abierta(db: Session, idunidad: int) -> bool:
    """Devolución solicitada o aprobada que aún involucra a la unidad."""
    return db.execute(
        select(DevolucionUnidad.iddevolucionunidad)
        .join(Devolucion, Devolucion.iddevolucion == DevolucionUnidad.iddevolucion)
        .where(DevolucionUnidad.idunidad == idunidad, Devolucion.estado.in_(("solicitada", "aprobada")))
        .limit(1)
    ).first() is not None


def validar_unidad_transferible(db: Session, unidad) -> None:
    """Reglas de negocio que impiden transferir (se validan al iniciar y otra vez al aceptar)."""
    if str(unidad.estado) != "vendido":
        raise HTTPException(status_code=409, detail="Solo se puede transferir una unidad que esté vendida a un cliente.")
    if unidad_tiene_reporte_activo(db, unidad):
        raise HTTPException(
            status_code=409,
            detail=f"La unidad {unidad.numeroserie} está reportada como robada/perdida y no se puede transferir.",
        )
    if unidad_tiene_reparacion_abierta(db, unidad):
        raise HTTPException(status_code=409, detail="La unidad tiene una reparación abierta en servicio técnico.")
    if unidad_tiene_devolucion_abierta(db, unidad.idunidad):
        raise HTTPException(status_code=409, detail="La unidad tiene una devolución abierta.")


def notificar_actor(db: Session, tenant_id: int, actor, titulo: str, contenido: str, enlace: str) -> None:
    """Notifica al usuario de la empresa cuyo correo coincide con el del actor (best-effort)."""
    try:
        if not actor or not actor.email:
            return
        idut = db.execute(
            select(UsuarioTenant.idusuariotenant)
            .join(User, User.idusuario == UsuarioTenant.idusuario)
            .where(UsuarioTenant.idtenant == tenant_id, func.lower(User.email) == actor.email.lower())
        ).scalars().first()
        if idut:
            PushGateway.notify_user(db, idut, titulo, contenido, enlace)
    except Exception:  # pragma: no cover - una notificación nunca debe frenar la operación
        pass
