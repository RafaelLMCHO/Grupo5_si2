"""Utilidades compartidas para fechas e IMEIs de los seeds (Prompts 7 y 8).

Objetivos:
  * Ninguna fecha operativa generada por un seed puede quedar en el futuro.
  * Las etapas de una unidad mantienen el orden logico:
    compra < recepcion < ingreso < QR < envio < venta.
  * Los IMEI generados son validos segun Luhn (digito verificador real) y
    ``imei2`` es distinto de ``imei1`` pero comparte TAC/serie.

El modulo no toca la base de datos: solo calcula valores deterministas.
"""
from __future__ import annotations

import calendar
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Optional

from app.controllers.shared import get_bolivia_now

ETAPAS = ("compra", "recepcion", "ingreso", "qr", "envio", "venta")

# TAC (primeros 8 digitos) de fabricas Apple usados en el catalogo demo.
APPLE_TACS = [
    "35294111", "35849210", "35981208", "35401923", "35182944",
    "35392211", "35672098", "35018327",
]


def clamp_no_futuro(dt: datetime, ahora: Optional[datetime] = None) -> datetime:
    """Devuelve ``dt`` acotado a ``ahora`` (por defecto, hora de Bolivia)."""
    ahora = ahora or get_bolivia_now()
    return dt if dt <= ahora else ahora - timedelta(minutes=1)


def plan_etapas(
    anio: int,
    mes: int,
    *,
    ahora: Optional[datetime] = None,
    jitter: Optional[str] = None,
) -> Dict[str, datetime]:
    """Plan de fechas estrictamente creciente y nunca futuro para un periodo.

    Las seis etapas se distribuyen sobre la ventana disponible del mes,
    recortada a ``ahora`` cuando el periodo es el mes en curso. Para meses
    pasados la ventana llega hasta el ultimo dia del mes. Si la ventana es
    muy corta (primeros minutos del mes) las etapas se comprimen hacia atras
    desde ``ahora`` manteniendo el orden.
    """
    ahora = ahora or get_bolivia_now()
    inicio = datetime(anio, mes, 1)
    ultimo_dia = calendar.monthrange(anio, mes)[1]
    fin = min(datetime(anio, mes, ultimo_dia, 23, 59, 59), ahora)
    if fin <= inicio:
        # Periodo futuro o ventana inexistente: comprimir antes de ahora.
        fin = ahora
        inicio = fin - timedelta(days=1)

    duracion = max((fin - inicio).total_seconds(), 0.0)
    fracciones = [0.05, 0.20, 0.35, 0.45, 0.60, 0.80]
    if jitter:
        # Pequeno desfase determinista para que dos tenants no compartan
        # exactamente la misma hora. Se mantiene dentro de +-2 %.
        crudo = hashlib.sha256(str(jitter).encode("utf-8")).digest()
        ajustes = [(b / 255.0 - 0.5) * 0.04 for b in crudo[: len(fracciones)]]
        fracciones = [max(0.01, min(0.95, f + a)) for f, a in zip(fracciones, ajustes)]
        fracciones.sort()

    puntos = [inicio + timedelta(seconds=duracion * f) for f in fracciones]
    plan: Dict[str, datetime] = {}
    anterior: Optional[datetime] = None
    for etapa, punto in zip(ETAPAS, puntos):
        if anterior is not None and punto <= anterior:
            punto = anterior + timedelta(minutes=1)
        plan[etapa] = punto
        anterior = punto

    tope = ahora - timedelta(minutes=1)
    if plan["venta"] > tope:
        desplazamiento = plan["venta"] - tope
        for etapa in ETAPAS:
            plan[etapa] -= desplazamiento

    return plan


# ---------------------------------------------------------------------------
# IMEI / Luhn
# ---------------------------------------------------------------------------
def luhn_check_digit(payload: str) -> str:
    """Calcula el digito verificador Luhn para un payload numerico."""
    if not payload.isdigit():
        raise ValueError("El payload Luhn debe contener solo digitos")
    total = 0
    for posicion, caracter in enumerate(reversed(payload)):
        digito = int(caracter)
        if posicion % 2 == 0:
            digito *= 2
            if digito > 9:
                digito -= 9
        total += digito
    return str((10 - total % 10) % 10)


def imei_valido(imei: Optional[str]) -> bool:
    """True si ``imei`` tiene 15 digitos y su digito verificador es Luhn."""
    if not imei or len(imei) != 15 or not imei.isdigit():
        return False
    return luhn_check_digit(imei[:14]) == imei[14]


def _imei_desde_payload(payload: str) -> str:
    return payload + luhn_check_digit(payload)


def generar_par_imei(semilla: object) -> tuple[str, str]:
    """Genera (imei1, imei2) Luhn-validos y distintos entre si.

    Ambos comparten el mismo TAC (8 digitos) y una serie correlativa; solo
    cambia el numero de serie embebido (14 digitos antes del check).
    """
    crudo = hashlib.sha256(str(semilla).encode("utf-8")).hexdigest()
    tac = APPLE_TACS[int(crudo[:2], 16) % len(APPLE_TACS)]
    serie = int(crudo[2:14], 16) % 900000 + 100000  # 6 digitos
    imei1 = _imei_desde_payload(f"{tac}{serie:06d}")
    serie2 = (serie + 1) % 1000000
    imei2 = _imei_desde_payload(f"{tac}{serie2:06d}")
    if imei2 == imei1:  # improbable, pero garantiza distincion
        serie2 = (serie + 2) % 1000000
        imei2 = _imei_desde_payload(f"{tac}{serie2:06d}")
    return imei1, imei2
