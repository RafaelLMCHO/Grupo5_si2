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


def _fila_abierta(db: Session, idunidad: int) -> Optional[PropietarioUnidad]:
    return db.execute(
        select(PropietarioUnidad).where(
            PropietarioUnidad.idunidad == idunidad, PropietarioUnidad.hasta.is_(None)
        )
    ).scalar_one_or_none()


def dueno_actual_id(db: Session, idunidad: int) -> Optional[int]:
    """idactor del dueño actual de la unidad, o None si nunca fue vendida (solo lectura)."""
    abierto = _fila_abierta(db, idunidad)
    if abierto is not None:
        return abierto.idcliente
    venta = ultima_venta_de_unidad(db, idunidad)
    return venta.idcliente if venta else None


def propietario_actual(db: Session, unidad) -> Optional[PropietarioUnidad]:
    """Fila abierta del dueño actual (CU-043). Si falta, la crea desde la venta (una unidad solo se vende una vez).

    Inicialización perezosa: las unidades vendidas antes de CU-043 no tienen historial; el primer
    movimiento lo genera dentro de la misma transacción del llamador (no hace commit).
    """
    abierto = _fila_abierta(db, unidad.idunidad)
    if abierto is not None:
        return abierto
    venta = ultima_venta_de_unidad(db, unidad.idunidad)
    if venta is None:
        return None
    nueva = PropietarioUnidad(
        idtenant=unidad.idtenant, idunidad=unidad.idunidad, idcliente=venta.idcliente,
        desde=venta.fechaventa, origen="venta", idventa=venta.idventa,
    )
    db.add(nueva)
    db.flush()
    return nueva
