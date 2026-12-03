"""Pruebas de Prompt 7: orden cronológico en seeds y rechazo de fechas futuras."""
from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException

from app.controllers.shared import get_bolivia_now, validar_fecha_no_futura
from seed_historical_6m import plan_etapas


def test_validar_fecha_no_futura_rechaza_futuro():
    ahora = get_bolivia_now()
    validar_fecha_no_futura(ahora - timedelta(minutes=1), "fecha de venta")

    with pytest.raises(HTTPException) as exc:
        validar_fecha_no_futura(ahora + timedelta(days=1), "fecha del evento")
    assert exc.value.status_code == 400
    assert "futuro" in exc.value.detail.lower()


def test_plan_etapas_respeta_orden_y_tope_actual():
    ahora = datetime(2026, 11, 24, 15, 0)
    for anio, mes in [(2026, 9), (2026, 10), (2026, 11), (2026, 12)]:
        # Para 2026-12 usamos un ahora en diciembre
        tope = datetime(2026, 12, 2, 10, 0) if (anio, mes) == (2026, 12) else ahora
        p = plan_etapas(anio, mes, ahora=tope, jitter=f"2-{anio}-{mes:02d}")
        assert p["compra"] <= p["recepcion"]
        assert p["recepcion"] < p["ingreso"]
        assert p["ingreso"] < p["qr"]
        assert p["qr"] < p["envio"]
        assert p["envio"] < p["venta"]
        assert p["venta"] <= tope
