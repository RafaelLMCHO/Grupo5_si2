"""Seam: dueño actual de una unidad vendida (lo usan CU-041, CU-043 y CU-044).

Regla: el dueño es la fila abierta de `propietariounidad` (hasta IS NULL). Si no existe
-porque la unidad se vendió antes de CU-043-, se deduce de la última venta que la contiene.
"""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import PropietarioUnidad


def ultima_venta_de_unidad(db: Session, idunidad: int) -> Optional[Venta]:
    return db.execute(
        select(Venta)
        .join(VentaDetalle, VentaDetalle.idventa == Venta.idventa)
        .join(VentaUnidad, VentaUnidad.idventadetalle == VentaDetalle.idventadetalle)
        .where(VentaUnidad.idunidad == idunidad)
        .order_by(Venta.fechaventa.desc(), Venta.idventa.desc())
        .limit(1)
    ).scalar_one_or_none()


def dueno_actual_id(db: Session, idunidad: int) -> Optional[int]:
    """idactor del dueño actual de la unidad, o None si nunca fue vendida."""
    abierto = db.execute(
        select(PropietarioUnidad.idcliente).where(
            PropietarioUnidad.idunidad == idunidad, PropietarioUnidad.hasta.is_(None)
        )
    ).scalar_one_or_none()
    if abierto is not None:
        return abierto
    venta = ultima_venta_de_unidad(db, idunidad)
    return venta.idcliente if venta else None
