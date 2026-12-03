from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateOrdenServicioRequest(BaseModel):
    idunidad: int
    descripcionfalla: str = Field(..., min_length=5, max_length=2000)
    fechaestimada: Optional[datetime] = None
    idcliente: Optional[int] = Field(None, description="Por defecto, el dueño actual de la unidad")

    @field_validator("descripcionfalla")
    @classmethod
    def _sin_espacios(cls, valor: str) -> str:
        valor = valor.strip()
        if len(valor) < 5:
            raise ValueError("Describa la falla con al menos 5 caracteres.")
        return valor


class CambiarEstadoOrdenRequest(BaseModel):
    estado: Literal["en_diagnostico", "en_reparacion", "listo", "entregado", "rechazado"]
    diagnostico: Optional[str] = Field(None, max_length=2000)
    costousd: Optional[Decimal] = Field(None, ge=0, max_digits=10, decimal_places=2)
    fechaentrega: Optional[datetime] = None


class CreateRepuestoRequest(BaseModel):
    descripcion: str = Field(..., min_length=2, max_length=150)
    numeroserierepuesto: Optional[str] = Field(None, max_length=100)
    cantidad: int = Field(1, gt=0, le=1000)
    costounitariousd: Decimal = Field(..., ge=0, max_digits=10, decimal_places=2)


class RepuestoResponse(BaseModel):
    idrepuesto: int
    descripcion: str
    numeroserierepuesto: Optional[str] = None
    cantidad: int
    costounitariousd: Decimal
    subtotalusd: Decimal

    model_config = ConfigDict(from_attributes=True)


class GarantiaOrdenInfo(BaseModel):
    idgarantia: int
    fechainicio: date
    fechafin: date
    proveedor: Optional[str] = None


class OrdenServicioResponse(BaseModel):
    idorden: int
    codigoorden: str
    idunidad: int
    numeroserie: Optional[str] = None
    modelo: Optional[str] = None
    idcliente: Optional[int] = None
    clientenombre: Optional[str] = None
    fechaingreso: datetime
    fechaestimada: Optional[datetime] = None
    fechaentrega: Optional[datetime] = None
    estado: str
    descripcionfalla: str
    diagnostico: Optional[str] = None
    costousd: Decimal
    cubiertagarantia: bool
    idgarantia: Optional[int] = None
    garantia: Optional[GarantiaOrdenInfo] = None
    totalrepuestosusd: Decimal = Decimal("0.00")
    txhash: Optional[str] = None
    payloadhash: Optional[str] = None
    repuestos: List[RepuestoResponse] = []

    model_config = ConfigDict(from_attributes=True)


class OrdenServicioListResponse(BaseModel):
    total: int
    items: List[OrdenServicioResponse]
