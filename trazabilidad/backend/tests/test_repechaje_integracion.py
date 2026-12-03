"""Repechaje (CU-041 a CU-044): integración entre casos de uso, matriz RBAC y aislamiento entre empresas."""
import uuid

import pytest

from app.controllers.shared import get_bolivia_now
from app.models.cu016_codigos_qr.qr_code import CodigoQR
from app.packages.p3_actores.models.cu014_ubicaciones.location import Ubicacion
from app.services import record_notarization_service
from tests.test_cu041_reparaciones import _avanzar, _crear
from tests.test_cu043_transferencias import _aceptar, _consumidor, _iniciar, _vender_a
from tests.test_cu044_dispositivos_reportados import _headers_con_rol, _payload
from tests.test_sprint4_comercial_cu025_a_cu031 import _contexto, _venta_payload

SLUG1, SLUG2 = "empresa-test-1", "empresa-test-2"
ROBOS = "/api/v1/stolen-devices"
REPARACIONES = "/api/v1/repairs"
TRANSFERENCIAS = "/api/v1/transfers"
SCORECARD = "/api/v1/reports/scorecard"


@pytest.fixture(autouse=True)
def ancla_simulada(monkeypatch):
    """La red blockchain no se usa en las pruebas: el anclaje devuelve un hash falso."""
    monkeypatch.setattr(
        record_notarization_service.blockchain_registry, "anchor_hash",
        lambda event_id, payloadhash, idtenant, occurred_at, event_type: "0xTX" + payloadhash[:10],
    )


@pytest.fixture
def mundo(client, db_session, setup_test_data, auth_headers):
    """Empresa 1 con una ubicación (para el evento de venta), dos consumidores y dos unidades vendidas al primero."""
    t1 = setup_test_data["tenant1"]
    db_session.add(Ubicacion(idtenant=t1.idtenant, nombre=f"Alm-{uuid.uuid4().hex[:6]}", tipo="almacen"))
    db_session.commit()
    ha, _ea, a = _consumidor(client, db_session, t1, SLUG1)
    hb, _eb, b = _consumidor(client, db_session, t1, SLUG1)
    unidades = _vender_a(client, db_session, auth_headers, t1, a)
    return dict(t1=t1, ha=ha, hb=hb, a=a, b=b, unidades=unidades, g=auth_headers)


def _con_qr(db_session, unidad):
    db_session.add(CodigoQR(idunidad=unidad.idunidad, tokenpublico=uuid.uuid4().hex,
                            url=f"https://example.com/trace/{unidad.uuidpublico}", activo=True))
    db_session.commit()


def _entregar(client, headers, idorden):
    _avanzar(client, headers, idorden, "en_diagnostico")
    _avanzar(client, headers, idorden, "en_reparacion", diagnostico="Falla de placa")
    _avanzar(client, headers, idorden, "listo")
    r = _avanzar(client, headers, idorden, "entregado", fechaentrega=get_bolivia_now().isoformat())
    assert r.status_code == 200, r.text


# --------------------------------------------------------------------------- CU-044 -> CU-025 / CU-043
def test_robo_activo_bloquea_venta_y_transferencia_hasta_resolverse(client, db_session, setup_test_data, mundo):
    g = mundo["g"]
    # Venta (CU-044 -> CU-025)
    var, cliente, libres = _contexto(db_session, setup_test_data["tenant1"], cantidad_unidades=1)
    rep = client.post(ROBOS, json=_payload(idunidad=libres[0].idunidad), headers=g).json()
    venta = client.post("/api/v1/sales", json=_venta_payload(var, cliente, libres), headers=g)
    assert venta.status_code == 409 and "robada" in venta.json()["detail"]
    client.patch(f"{ROBOS}/{rep['idreporte']}/resolve", json={"estado": "recuperado", "observacion": "Recuperado"}, headers=g)
    assert client.post("/api/v1/sales", json=_venta_payload(var, cliente, libres), headers=g).status_code == 201

    # Transferencia (CU-044 -> CU-043)
    u = mundo["unidades"][0]
    rep = client.post(ROBOS, json=_payload(idunidad=u.idunidad), headers=g).json()
    bloqueada = _iniciar(client, mundo["ha"], u)
    assert bloqueada.status_code == 409 and "robada" in bloqueada.json()["detail"]
    client.patch(f"{ROBOS}/{rep['idreporte']}/resolve", json={"estado": "descartado", "observacion": "Falsa alarma"}, headers=g)
    assert _iniciar(client, mundo["ha"], u).status_code == 201


# --------------------------------------------------------------------------- CU-041 -> CU-043
def test_reparacion_abierta_bloquea_transferencia_hasta_entregarse(client, mundo):
    g, u = mundo["g"], mundo["unidades"][0]
    orden = _crear(client, g, u).json()
    bloqueada = _iniciar(client, mundo["ha"], u)
    assert bloqueada.status_code == 409 and "reparación" in bloqueada.json()["detail"]
    _entregar(client, g, orden["idorden"])
    assert _iniciar(client, mundo["ha"], u).status_code == 201


# --------------------------------------------------------------------------- CU-043 -> CU-041
def test_tras_transferir_el_nuevo_dueno_es_el_cliente_de_la_orden(client, mundo):
    g, u = mundo["g"], mundo["unidades"][0]
    codigo = _iniciar(client, mundo["ha"], u).json()["codigo"]
    assert _aceptar(client, mundo["hb"], codigo).status_code == 200

    orden = _crear(client, g, u)
    assert orden.status_code == 201, orden.text
    assert orden.json()["idcliente"] == mundo["b"].idactor
    mias_b = client.get(f"{REPARACIONES}/mine", headers=mundo["hb"]).json()
    assert [o["idorden"] for o in mias_b["items"]] == [orden.json()["idorden"]]
    assert client.get(f"{REPARACIONES}/mine", headers=mundo["ha"]).json()["total"] == 0


# --------------------------------------------------------------------------- línea de tiempo
def test_linea_de_tiempo_muestra_venta_transferencia_y_reparacion_en_orden(client, db_session, mundo):
    g, u = mundo["g"], mundo["unidades"][0]
    _con_qr(db_session, u)
    codigo = _iniciar(client, mundo["ha"], u).json()["codigo"]
    assert _aceptar(client, mundo["hb"], codigo).status_code == 200
    _entregar(client, g, _crear(client, g, u).json()["idorden"])

    eventos = client.get(f"/api/v1/trace/{u.uuidpublico}").json()["eventos"]
    relevantes = [e for e in eventos if e["tipoevento"] in ("venta", "transferencia", "reparacion")]
    assert [e["tipoevento"] for e in relevantes] == ["venta", "transferencia", "reparacion"]
    fechas = [e["fechahora"] for e in relevantes]
    assert fechas == sorted(fechas)
    # el resto de la línea de tiempo también está ordenada
    todas = [e["fechahora"] for e in eventos]
    assert todas == sorted(todas)


# --------------------------------------------------------------------------- verificación pública
def test_alerta_de_robo_publica_solo_mientras_esta_activa_y_sin_datos_internos(client, db_session, mundo):
    g, u = mundo["g"], mundo["unidades"][0]
    _con_qr(db_session, u)
    ruta = f"/api/v1/trace/{u.uuidpublico}"
    assert client.get(ruta).json()["alerta_robo"] is None

    rep = client.post(ROBOS, json=_payload(idunidad=u.idunidad, lugar="Calle Secreta 123",
                                           numerodenuncia="DEN-PRIVADA-77"), headers=g).json()
    publico = client.get(ruta)
    alerta = publico.json()["alerta_robo"]
    assert alerta["activo"] is True and set(alerta) == {"activo", "tipo", "fecha"}
    assert "Calle Secreta" not in publico.text and "DEN-PRIVADA-77" not in publico.text

    client.patch(f"{ROBOS}/{rep['idreporte']}/resolve", json={"estado": "recuperado", "observacion": "Resuelto"}, headers=g)
    assert client.get(ruta).json()["alerta_robo"] is None


# --------------------------------------------------------------------------- aislamiento entre empresas
def test_ningun_cu_nuevo_filtra_ni_acepta_datos_de_otra_empresa(client, db_session, setup_test_data, mundo):
    g, u = mundo["g"], mundo["unidades"][0]
    # Datos de la empresa 1
    orden = _crear(client, g, u).json()
    reporte = client.post(ROBOS, json=_payload(idunidad=mundo["unidades"][1].idunidad), headers=g).json()
    transf = _iniciar(client, mundo["ha"], mundo["unidades"][1])
    assert transf.status_code == 409  # robo activo: usamos otra unidad para la transferencia
    _entregar(client, g, orden["idorden"])
    t = _iniciar(client, mundo["ha"], u).json()
    from tests.test_cu042_scorecard import _actor
    prov = _actor(db_session, mundo["t1"], "PROVEEDOR_EEUU", "Prov Empresa 1")
    db_session.commit()

    # Usuarios de la empresa 2
    t2 = setup_test_data["tenant2"]
    admin2 = _headers_con_rol(client, db_session, t2, SLUG2, "AdministradorEmpresa")
    cons2, _e2, _a2 = _consumidor(client, db_session, t2, SLUG2)

    # CU-041
    assert client.get(f"{REPARACIONES}/{orden['idorden']}", headers=admin2).status_code == 404
    assert client.patch(f"{REPARACIONES}/{orden['idorden']}/status", json={"estado": "rechazado"}, headers=admin2).status_code == 404
    assert client.get(f"/api/v1/units/{u.idunidad}/repairs", headers=admin2).status_code == 404
    assert client.post(REPARACIONES, json={"idunidad": u.idunidad, "descripcionfalla": "Intento ajeno"}, headers=admin2).status_code == 404
    assert client.get(REPARACIONES, headers=admin2).json()["total"] == 0
    assert client.get(f"{REPARACIONES}/mine", headers=cons2).json()["total"] == 0
    # CU-044
    assert client.get(f"{ROBOS}/{reporte['idreporte']}", headers=admin2).status_code == 404
    assert client.patch(f"{ROBOS}/{reporte['idreporte']}/resolve", json={"estado": "descartado", "observacion": "Intento"}, headers=admin2).status_code == 404
    assert client.get(ROBOS, headers=admin2).json()["total"] == 0
    assert client.get(f"{ROBOS}/check", params={"idunidad": u.idunidad}, headers=admin2).status_code in (200, 404)
    # CU-043
    assert client.get(f"{TRANSFERENCIAS}/{t['idtransferencia']}", headers=admin2).status_code == 404
    assert client.post(f"{TRANSFERENCIAS}/{t['idtransferencia']}/cancel", headers=admin2).status_code == 404
    assert client.get(TRANSFERENCIAS, headers=admin2).json()["total"] == 0
    assert _aceptar(client, cons2, t["codigo"]).status_code == 404
    assert client.get(f"{TRANSFERENCIAS}/by-code/{t['codigo']}", headers=cons2).status_code == 404
    assert client.get(f"/api/v1/units/{u.idunidad}/owners", headers=admin2).status_code == 404
    assert client.get(f"{TRANSFERENCIAS}/my-devices", headers=cons2).status_code in (200, 404)
    # CU-042
    assert client.get(f"{SCORECARD}/providers/{prov.idactor}", headers=admin2).status_code == 404
    assert "Prov Empresa 1" not in [i["nombre"] for i in client.get(f"{SCORECARD}/providers", headers=admin2).json()["items"]]


# --------------------------------------------------------------------------- matriz RBAC
INEXISTENTE = 999_999_999
# (método, ruta, cuerpo, roles con acceso). Los demás roles deben recibir 403.
_LECTURA_REPAIR = {"AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa", "Auditor"}
_GESTION_REPAIR = {"AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa"}
_LECTURA_TRANSFER = {"AdministradorEmpresa", "GestorVentasPostventa", "Auditor", "Consumidor"}
MATRIZ = [
    # CU-041
    ("GET", REPARACIONES, None, _LECTURA_REPAIR),
    ("GET", f"{REPARACIONES}/{INEXISTENTE}", None, _LECTURA_REPAIR),
    ("POST", REPARACIONES, {"idunidad": INEXISTENTE, "descripcionfalla": "No enciende"}, _GESTION_REPAIR),
    ("PATCH", f"{REPARACIONES}/{INEXISTENTE}/status", {"estado": "en_diagnostico"}, _GESTION_REPAIR),
    ("POST", f"{REPARACIONES}/{INEXISTENTE}/parts", {"descripcion": "Pantalla", "cantidad": 1, "costounitariousd": "10"}, _GESTION_REPAIR),
    ("DELETE", f"{REPARACIONES}/{INEXISTENTE}/parts/{INEXISTENTE}", None, _GESTION_REPAIR),
    ("GET", f"{REPARACIONES}/mine", None, {"Consumidor"}),
    ("GET", f"/api/v1/units/{INEXISTENTE}/repairs", None, _LECTURA_REPAIR),
    # CU-044
    ("GET", ROBOS, None, _LECTURA_REPAIR),
    ("GET", f"{ROBOS}/{INEXISTENTE}", None, _LECTURA_REPAIR),
    ("POST", ROBOS, {"tipo": "robo"}, _GESTION_REPAIR),
    ("PATCH", f"{ROBOS}/{INEXISTENTE}/resolve", {"estado": "recuperado", "observacion": "Intento"}, _GESTION_REPAIR),
    # CU-042
    ("GET", f"{SCORECARD}/providers", None, {"AdministradorEmpresa", "GestorOperaciones", "Auditor"}),
    ("GET", f"{SCORECARD}/carriers", None, {"AdministradorEmpresa", "GestorOperaciones", "Auditor"}),
    ("GET", f"{SCORECARD}/providers/{INEXISTENTE}", None, {"AdministradorEmpresa", "GestorOperaciones", "Auditor"}),
    # CU-043
    ("GET", TRANSFERENCIAS, None, _LECTURA_TRANSFER),
    ("GET", f"{TRANSFERENCIAS}/{INEXISTENTE}", None, _LECTURA_TRANSFER),
    ("POST", TRANSFERENCIAS, {"idunidad": INEXISTENTE}, {"AdministradorEmpresa", "GestorVentasPostventa", "Consumidor"}),
    ("POST", f"{TRANSFERENCIAS}/{INEXISTENTE}/cancel", None, {"AdministradorEmpresa", "GestorVentasPostventa", "Consumidor"}),
    ("POST", f"{TRANSFERENCIAS}/{INEXISTENTE}/reject", None, {"Consumidor"}),
    ("POST", f"{TRANSFERENCIAS}/accept", {"codigo": "ZZZZZZZZZZ"}, {"Consumidor"}),
    ("GET", f"{TRANSFERENCIAS}/by-code/ZZZZZZZZZZ", None, {"Consumidor"}),
    ("GET", f"{TRANSFERENCIAS}/my-devices", None, {"Consumidor"}),
    ("GET", f"/api/v1/units/{INEXISTENTE}/owners", None, {"AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa", "Auditor"}),
]
ROLES = ["AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa", "Auditor", "Consumidor"]


@pytest.mark.parametrize("rol", ROLES)
def test_matriz_rbac_de_los_endpoints_nuevos(client, db_session, setup_test_data, rol):
    headers = _headers_con_rol(client, db_session, setup_test_data["tenant1"], SLUG1, rol)
    for metodo, ruta, cuerpo, permitidos in MATRIZ:
        r = client.request(metodo, ruta, json=cuerpo, headers=headers)
        if rol in permitidos:
            assert r.status_code not in (401, 403), f"{rol} debería acceder a {metodo} {ruta}: {r.status_code} {r.text}"
        else:
            assert r.status_code == 403, f"{rol} no debería acceder a {metodo} {ruta}: {r.status_code}"


def test_los_endpoints_nuevos_exigen_autenticacion(client):
    for metodo, ruta, cuerpo, _roles in MATRIZ:
        r = client.request(metodo, ruta, json=cuerpo)
        assert r.status_code in (401, 403), f"{metodo} {ruta} respondió {r.status_code} sin token"


def test_superadministrador_solo_accede_donde_esta_permitido(client, auth_headers):
    """El SuperAdministrador (con roles de empresa en este usuario de pruebas) opera la empresa activa en los CU nuevos."""
    for ruta in (REPARACIONES, ROBOS, TRANSFERENCIAS, f"{SCORECARD}/providers"):
        assert client.get(ruta, headers=auth_headers).status_code == 200, ruta


def test_auditor_es_solo_lectura_en_los_cuatro_cu(client, db_session, setup_test_data):
    aud = _headers_con_rol(client, db_session, setup_test_data["tenant1"], SLUG1, "Auditor")
    escrituras = [m for m in MATRIZ if m[0] != "GET"]
    assert escrituras
    for metodo, ruta, cuerpo, _permitidos in escrituras:
        assert client.request(metodo, ruta, json=cuerpo, headers=aud).status_code == 403, f"{metodo} {ruta}"
