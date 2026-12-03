"""CU-041 - Reglas reutilizables de las órdenes de servicio técnico."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.packages.p5_comercial.models.cu041_reparaciones.orden_servicio import OrdenServicio

# Estados en los que la orden sigue "abierta" (la unidad está en el taller)
ESTADOS_ABIERTOS = ("recibido", "en_diagnostico", "en_reparacion", "listo")

# Transiciones válidas: cada estado solo avanza al siguiente; se puede rechazar hasta el diagnóstico
TRANSICIONES = {
    "recibido": ("en_diagnostico", "rechazado"),
    "en_diagnostico": ("en_reparacion", "rechazado"),
    "en_reparacion": ("listo",),
    "listo": ("entregado",),
    "entregado": (),
    "rechazado": (),
}


def orden_abierta_de_unidad(db: Session, idunidad: int):
    return db.execute(
        select(OrdenServicio).where(
            OrdenServicio.idunidad == idunidad, OrdenServicio.estado.in_(ESTADOS_ABIERTOS)
        ).limit(1)
    ).scalar_one_or_none()


def unidad_tiene_reparacion_abierta(db: Session, unidad) -> bool:
    """True si la unidad está en servicio técnico (CU-043 no permite transferirla)."""
    return orden_abierta_de_unidad(db, unidad.idunidad) is not None
