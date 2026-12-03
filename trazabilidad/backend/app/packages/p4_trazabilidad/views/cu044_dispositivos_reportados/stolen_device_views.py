from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CreateReporteRoboRequest(BaseModel):
    tipo: Literal["robo", "perdida"]
    idunidad: Optional[int] = None
    imei: Optional[str] = Field(None, max_length=50)
    numeroserie: Optional[str] = Field(None, max_length=100)
    fechahecho: date
    lugar: Optional[str] = Field(None, max_length=150)
    descripcion: Optional[str] = None
    numerodenuncia: Optional[str] = Field(None, max_length=50)

    @field_validator("imei", "numeroserie", "lugar", "numerodenuncia", mode="before")
    @classmethod
    def _limpiar_espacios(cls, valor):
        if isinstance(valor, str):
            valor = valor.strip()
            return valor or None
        return valor

    @model_validator(mode="after")
    def _exigir_un_identificador(self):
        if self.idunidad is None and not self.imei and not self.numeroserie:
            raise ValueError("Indique al menos uno de: idunidad, imei o numeroserie.")
        return self


class ResolverReporteRoboRequest(BaseModel):
    estado: Literal["recuperado", "descartado"]
    observacion: str = Field(..., min_length=3, max_length=300)


class ReporteRoboResponse(BaseModel):
    idreporte: int
    idtenant: int
    idunidad: Optional[int] = None
    numeroserie: Optional[str] = None
    imei: Optional[str] = None
    modelo: Optional[str] = None
    tipo: str
    estado: str
    fechahecho: date
    lugar: Optional[str] = None
    descripcion: Optional[str] = None
    numerodenuncia: Optional[str] = None
    idusuarioreporta: int
    fechareporte: datetime
    fecharesolucion: Optional[datetime] = None
    observacionresolucion: Optional[str] = None
    idusuarioresuelve: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class ReporteRoboListResponse(BaseModel):
    total: int
    items: List[ReporteRoboResponse]


class VerificacionRoboResponse(BaseModel):
    reportado: bool
    idreporte: Optional[int] = None
    tipo: Optional[str] = None
    fechahecho: Optional[date] = None


class AlertaRobo(BaseModel):
    """Aviso publico: solo tipo y fecha, nunca datos personales ni de otras empresas."""
    activo: bool
    tipo: str
    fecha: date
