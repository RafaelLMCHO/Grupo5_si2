from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class CreateTransferenciaRequest(BaseModel):
    idunidad: int
    idcedente: Optional[int] = Field(None, description="Solo gestores: dueño en cuyo nombre se inicia")
    nota: Optional[str] = Field(None, max_length=200)


class AceptarTransferenciaRequest(BaseModel):
    codigo: str = Field(..., min_length=8, max_length=12)

    @field_validator("codigo")
    @classmethod
    def _normalizar(cls, valor: str) -> str:
        return valor.strip().upper()


class TransferenciaResponse(BaseModel):
    idtransferencia: int
    idunidad: int
    numeroserie: Optional[str] = None
    modelo: Optional[str] = None
    idcedente: int
    cedentenombre: Optional[str] = None
    idreceptor: Optional[int] = None
    receptornombre: Optional[str] = None
    codigo: Optional[str] = None  # solo lo ve el cedente y los gestores
    estado: str
    fechasolicitud: datetime
    fechavencimiento: datetime
    fecharespuesta: Optional[datetime] = None
    nota: Optional[str] = None
    txhash: Optional[str] = None
    payloadhash: Optional[str] = None


class TransferenciaListResponse(BaseModel):
    total: int
    items: List[TransferenciaResponse]


class TransferenciaPrevia(BaseModel):
    """Lo que ve el receptor antes de aceptar o rechazar con el código."""
    idtransferencia: int
    estado: str
    fechavencimiento: datetime
    numeroserie: Optional[str] = None
    modelo: Optional[str] = None
    cedentenombre: Optional[str] = None


class PropietarioResponse(BaseModel):
    idpropietario: Optional[int] = None  # None: fila deducida de la venta, aún sin guardar
    idcliente: int
    clientenombre: Optional[str] = None
    desde: datetime
    hasta: Optional[datetime] = None
    origen: str
    idventa: Optional[int] = None
    idtransferencia: Optional[int] = None
    txhash: Optional[str] = None  # anclaje de la transferencia que originó esta fila
    actual: bool


class PropietarioListResponse(BaseModel):
    idunidad: int
    total: int
    items: List[PropietarioResponse]


class DispositivoPropio(BaseModel):
    idunidad: int
    numeroserie: str
    uuidpublico: Optional[str] = None
    modelo: Optional[str] = None
    transferencia_pendiente: bool = False


class DispositivoPropioListResponse(BaseModel):
    total: int
    items: List[DispositivoPropio]
