from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TransferenciaPropiedad(Base):
    __tablename__ = "transferenciapropiedad"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendiente','aceptada','rechazada','cancelada','vencida')",
            name="ck_transferenciapropiedad_estado",
        ),
    )

    idtransferencia: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idtenant: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.idtenant"), nullable=False, index=True)
    idunidad: Mapped[int] = mapped_column(Integer, ForeignKey("unidadproducto.idunidad"), nullable=False, index=True)
    idcedente: Mapped[int] = mapped_column(Integer, ForeignKey("actorcadena.idactor"), nullable=False)
    idreceptor: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("actorcadena.idactor"), nullable=True)
    codigo: Mapped[str] = mapped_column(String(12), unique=True, index=True, nullable=False)
    estado: Mapped[str] = mapped_column(String(15), default="pendiente", nullable=False, index=True)
    fechasolicitud: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    fechavencimiento: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fecharespuesta: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    nota: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    txhash: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    payloadhash: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    idusuario: Mapped[int] = mapped_column(Integer, ForeignKey("usuario.idusuario"), nullable=False)
    creadoen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    tenant = relationship("Tenant")
    unidad = relationship("UnidadProducto")
    cedente = relationship("ActorCadena", foreign_keys=[idcedente])
    receptor = relationship("ActorCadena", foreign_keys=[idreceptor])
    usuario = relationship("User")


class PropietarioUnidad(Base):
    """Historial de propietarios; la fila abierta (hasta IS NULL) es el dueno actual."""
    __tablename__ = "propietariounidad"
    __table_args__ = (
        CheckConstraint("origen IN ('venta','transferencia')", name="ck_propietariounidad_origen"),
        # Una sola fila abierta por unidad
        Index(
            "uq_propietariounidad_abierto",
            "idunidad",
            unique=True,
            postgresql_where=text("hasta IS NULL"),
        ),
    )

    idpropietario: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idtenant: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.idtenant"), nullable=False, index=True)
    idunidad: Mapped[int] = mapped_column(Integer, ForeignKey("unidadproducto.idunidad"), nullable=False, index=True)
    idcliente: Mapped[int] = mapped_column(Integer, ForeignKey("actorcadena.idactor"), nullable=False, index=True)
    desde: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    hasta: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    origen: Mapped[str] = mapped_column(String(15), nullable=False)
    idventa: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("venta.idventa"), nullable=True)
    idtransferencia: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("transferenciapropiedad.idtransferencia"), nullable=True
    )

    tenant = relationship("Tenant")
    unidad = relationship("UnidadProducto")
    cliente = relationship("ActorCadena")
    venta = relationship("Venta")
    transferencia = relationship("TransferenciaPropiedad")
