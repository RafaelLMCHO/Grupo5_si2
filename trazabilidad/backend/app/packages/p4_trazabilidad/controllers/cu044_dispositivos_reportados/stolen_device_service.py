"""CU-044 - Consultas reutilizables sobre reportes de robo o perdida.

Las usan el bloqueo de ventas (CU-025), la transferencia de propiedad (CU-043)
y la consulta publica de trazabilidad (CU-016/018).
El estado de la unidad NO se modifica: el bloqueo se calcula con esta tabla.
"""
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.packages.p4_trazabilidad.models.cu044_dispositivos_reportados.reporte_robo import ReporteRobo


def _condicion_identifica_unidad(unidad):
    """Un reporte aplica a la unidad por id, por IMEI (1 o 2) o por numero de serie."""
    condiciones = [ReporteRobo.idunidad == unidad.idunidad]
    imeis = [i for i in (unidad.imei1, unidad.imei2) if i]
    if imeis:
        condiciones.append(ReporteRobo.imei.in_(imeis))
    if unidad.numeroserie:
        condiciones.append(func.lower(ReporteRobo.numeroserie) == unidad.numeroserie.lower())
    return or_(*condiciones)


def buscar_reporte_activo(db: Session, unidad, solo_empresa: bool = True) -> Optional[ReporteRobo]:
    """Devuelve el reporte activo de la unidad (el mas reciente) o None.

    solo_empresa=True: solo reportes de la empresa dueña de la unidad (bloqueos internos).
    solo_empresa=False: cruza empresas (consulta publica de autenticidad).
    """
    consulta = select(ReporteRobo).where(
        ReporteRobo.estado == "activo", _condicion_identifica_unidad(unidad)
    )
    if solo_empresa:
        consulta = consulta.where(ReporteRobo.idtenant == unidad.idtenant)
    return db.execute(consulta.order_by(ReporteRobo.fechareporte.desc()).limit(1)).scalar_one_or_none()


def unidad_tiene_reporte_activo(db: Session, unidad) -> bool:
    """True si la unidad esta reportada como robada/perdida en su empresa."""
    return buscar_reporte_activo(db, unidad, solo_empresa=True) is not None
