from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ReporteRobo(Base):
    __tablename__ = "reporterobo"
    __table_args__ = (
        CheckConstraint("tipo IN ('robo','perdida')", name="ck_reporterobo_tipo"),
        CheckConstraint("estado IN ('activo','recuperado','descartado')", name="ck_reporterobo_estado"),
        CheckConstraint(
            "idunidad IS NOT NULL OR imei IS NOT NULL OR numeroserie IS NOT NULL",
            name="ck_reporterobo_identificador",
        ),
        Index("ix_reporterobo_unidad_estado", "idunidad", "estado"),
    )

    idreporte: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idtenant: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.idtenant"), nullable=False, index=True)
    idunidad: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("unidadproducto.idunidad"), nullable=True)
    imei: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    numeroserie: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    estado: Mapped[str] = mapped_column(String(12), default="activo", nullable=False)
    fechahecho: Mapped[date] = mapped_column(Date, nullable=False)
    lugar: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    descripcion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    numerodenuncia: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    idusuarioreporta: Mapped[int] = mapped_column(Integer, ForeignKey("usuario.idusuario"), nullable=False)
    fechareporte: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    fecharesolucion: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    observacionresolucion: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    idusuarioresuelve: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("usuario.idusuario"), nullable=True)

    tenant = relationship("Tenant")
    unidad = relationship("UnidadProducto")
    usuario_reporta = relationship("User", foreign_keys=[idusuarioreporta])
    usuario_resuelve = relationship("User", foreign_keys=[idusuarioresuelve])
