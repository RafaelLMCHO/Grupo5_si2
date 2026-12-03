from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Estados del flujo de reparacion (String + CHECK, sin enum de PostgreSQL)
ESTADOS_ORDEN_SERVICIO = ("recibido", "en_diagnostico", "en_reparacion", "listo", "entregado", "rechazado")


class OrdenServicio(Base):
    __tablename__ = "ordenservicio"
    __table_args__ = (
        UniqueConstraint("idtenant", "codigoorden", name="uq_ordenservicio_tenant_codigo"),
        CheckConstraint(
            "estado IN ('recibido','en_diagnostico','en_reparacion','listo','entregado','rechazado')",
            name="ck_ordenservicio_estado",
        ),
    )

    idorden: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idtenant: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.idtenant"), nullable=False, index=True)
    idunidad: Mapped[int] = mapped_column(Integer, ForeignKey("unidadproducto.idunidad"), nullable=False, index=True)
    idgarantia: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("garantiaunidad.idgarantia"), nullable=True)
    idcliente: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("actorcadena.idactor"), nullable=True)
    codigoorden: Mapped[str] = mapped_column(String(30), nullable=False)
    fechaingreso: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    fechaestimada: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    fechaentrega: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="recibido", nullable=False, index=True)
    descripcionfalla: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostico: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    costousd: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    cubiertagarantia: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    txhash: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    payloadhash: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    idusuario: Mapped[int] = mapped_column(Integer, ForeignKey("usuario.idusuario"), nullable=False)
    creadoen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    actualizadoen: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    tenant = relationship("Tenant")
    unidad = relationship("UnidadProducto")
    garantia = relationship("GarantiaUnidad")
    cliente = relationship("ActorCadena")
    usuario = relationship("User")
    repuestos: Mapped[List["OrdenServicioRepuesto"]] = relationship(
        "OrdenServicioRepuesto", back_populates="orden", cascade="all, delete-orphan"
    )


class OrdenServicioRepuesto(Base):
    __tablename__ = "ordenserviciorepuesto"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="ck_ordenserviciorepuesto_cantidad"),
        CheckConstraint("costounitariousd >= 0", name="ck_ordenserviciorepuesto_costo"),
    )

    idrepuesto: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idorden: Mapped[int] = mapped_column(
        Integer, ForeignKey("ordenservicio.idorden", ondelete="CASCADE"), nullable=False, index=True
    )
    descripcion: Mapped[str] = mapped_column(String(150), nullable=False)
    numeroserierepuesto: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    costounitariousd: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    orden = relationship("OrdenServicio", back_populates="repuestos")
