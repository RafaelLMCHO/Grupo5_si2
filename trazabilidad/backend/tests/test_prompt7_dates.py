"""Pruebas del Prompt 7: fechas no futuras, orden logico e IMEI Luhn."""
from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException

from app.controllers.shared import get_bolivia_now, validar_fecha_no_futura
from app.packages.p3_actores.models.cu014_ubicaciones.location import Ubicacion
from seed_date_utils import ETAPAS, generar_par_imei, imei_valido, plan_etapas


def test_plan_etapas_ordena_y_no_genera_futuro():
    ahora = datetime(2026, 12, 2, 19, 0)
    plan = plan_etapas(2026, 12, ahora=ahora, jitter="tenant-1")

    assert all(etapa in plan for etapa in ETAPAS)
    for anterior, siguiente in zip(ETAPAS, ETAPAS[1:]):
        assert plan[anterior] < plan[siguiente]
    assert all(fecha <= ahora for fecha in plan.values())


def test_plan_etapas_mes_pasado_mantiene_orden():
    ahora = datetime(2026, 12, 2, 19, 0)
    plan = plan_etapas(2026, 9, ahora=ahora)

    for anterior, siguiente in zip(ETAPAS, ETAPAS[1:]):
        assert plan[anterior] < plan[siguiente]
    assert plan["venta"].year == 2026
    assert plan["venta"].month == 9


def test_plan_etapas_ventana_minima_no_rompe_orden():
    ahora = datetime(2026, 12, 1, 0, 2)
    plan = plan_etapas(2026, 12, ahora=ahora)

    for anterior, siguiente in zip(ETAPAS, ETAPAS[1:]):
        assert plan[anterior] < plan[siguiente]
    assert all(fecha <= ahora for fecha in plan.values())


def test_generar_par_imei_es_luhn_y_comparte_tac():
    imei1, imei2 = generar_par_imei("HIST-01-202612-000")

    assert imei_valido(imei1)
    assert imei_valido(imei2)
    assert imei1 != imei2
    assert imei1[:8] == imei2[:8]


def test_generar_par_imei_es_determinista():
    assert generar_par_imei("serie-x") == generar_par_imei("serie-x")
    assert generar_par_imei("serie-x") != generar_par_imei("serie-y")


def test_validar_fecha_no_futura_acepta_pasado_y_rechaza_futuro():
    ahora = get_bolivia_now()
    pasada = ahora - timedelta(hours=1)

    assert validar_fecha_no_futura(pasada, "fecha", ahora=ahora) == pasada
    with pytest.raises(HTTPException) as excinfo:
        validar_fecha_no_futura(ahora + timedelta(hours=1), "fecha del evento", ahora=ahora)
    assert excinfo.value.status_code == 400
    assert "futuro" in excinfo.value.detail.lower()


def test_api_rechaza_evento_con_fecha_futura(client, auth_headers, db_session, setup_test_data):
    tenant = setup_test_data["tenant1"]
    ubicacion = Ubicacion(
        idtenant=tenant.idtenant,
        nombre="Almacén Test Fechas",
        ciudad="Santa Cruz",
        pais="Bolivia",
        tipo="almacen",
    )
    db_session.add(ubicacion)
    db_session.flush()

    body = {
        "tipoevento": "recepcion_almacen",
        "idubicacion": ubicacion.idubicacion,
        "descripcion": "Evento con fecha futura",
        "fechahora": (get_bolivia_now() + timedelta(days=1)).isoformat(),
        "anchor": False,
    }
    respuesta = client.post("/api/v1/blockchain/events", json=body, headers=auth_headers)

    assert respuesta.status_code == 400, respuesta.text
    assert "futuro" in respuesta.json()["detail"].lower()


def test_api_acepta_evento_con_fecha_pasada(client, auth_headers, db_session, setup_test_data):
    tenant = setup_test_data["tenant1"]
    ubicacion = Ubicacion(
        idtenant=tenant.idtenant,
        nombre="Almacén Test Fechas 2",
        ciudad="Santa Cruz",
        pais="Bolivia",
        tipo="almacen",
    )
    db_session.add(ubicacion)
    db_session.flush()

    fecha = get_bolivia_now() - timedelta(hours=2)
    body = {
        "tipoevento": "recepcion_almacen",
        "idubicacion": ubicacion.idubicacion,
        "descripcion": "Evento en el pasado",
        "fechahora": fecha.isoformat(),
        "anchor": False,
    }
    respuesta = client.post("/api/v1/blockchain/events", json=body, headers=auth_headers)

    assert respuesta.status_code == 200, respuesta.text
    assert datetime.fromisoformat(respuesta.json()["fechahora"]).replace(tzinfo=None) == fecha
