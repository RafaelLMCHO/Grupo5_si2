"""CU-041 - Servicio técnico y reparaciones."""
from datetime import date, datetime, timedelta
from decimal import Decimal
import uuid

import pytest
from sqlalchemy import select

from app.controllers.shared import get_bolivia_now
from app.core.security import hash_password
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu003_roles_permisos.role import Role
from app.models.cu003_roles_permisos.usuario_tenant_rol import UsuarioTenantRol
from app.models.cu005_bitacora.notification import Notificacion
from app.models.cu016_codigos_qr.qr_code import CodigoQR
from app.packages.p5_comercial.controllers.cu041_reparaciones.repair_service import (
    unidad_tiene_reparacion_abierta,
)
from app.packages.p5_comercial.models.cu031_garantias.garantia import GarantiaUnidad
from app.services import record_notarization_service
from tests.test_cu044_dispositivos_reportados import _headers_con_rol
from tests.test_sprint4_comercial_cu025_a_cu031 import _contexto, _venta_payload

URL = "/api/v1/repairs"


def _vender(client, db_session, headers, tenant, email=None, cantidad=2):
    """Crea unidades y las vende por la API: quedan 'vendido' con un cliente dueño."""
    var, cliente, unidades = _contexto(db_session, tenant, email=email, cantidad_unidades=cantidad)
    resp = client.post("/api/v1/sales", json=_venta_payload(var, cliente, unidades), headers=headers)
    assert resp.status_code == 201, resp.text
    return cliente, unidades


def _crear(client, headers, unidad, **extra):
    body = {"idunidad": unidad.idunidad, "descripcionfalla": "La pantalla no enciende"}
    body.update(extra)
    return client.post(URL, json=body, headers=headers)


def _avanzar(client, headers, idorden, estado, **extra):
    return client.patch(f"{URL}/{idorden}/status", json={"estado": estado, **extra}, headers=headers)


@pytest.fixture
def ancla_ok(monkeypatch):
    llamadas = []

    def _anchor(event_id, payloadhash, idtenant, occurred_at, event_type):
        llamadas.append((event_id, payloadhash, event_type))
        return "0xTX" + payloadhash[:10]

    monkeypatch.setattr(record_notarization_service.blockchain_registry, "anchor_hash", _anchor)
    return llamadas


def test_crear_orden_sin_garantia(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    resp = _crear(client, auth_headers, unidades[0])
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["estado"] == "recibido"
    assert data["cubiertagarantia"] is False and data["idgarantia"] is None
    assert data["codigoorden"] == f"OS-{get_bolivia_now().year}-000001"
    assert data["idcliente"] and data["clientenombre"]


def test_crear_orden_con_garantia_vigente_costo_cero(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    hoy = date.today()
    garantia = GarantiaUnidad(
        idunidad=unidades[0].idunidad, fechainicio=hoy - timedelta(days=30), fechafin=hoy + timedelta(days=300),
        proveedor="Apple",
    )
    db_session.add(garantia)
    db_session.commit()

    orden = _crear(client, auth_headers, unidades[0]).json()
    assert orden["cubiertagarantia"] is True and orden["idgarantia"] == garantia.idgarantia
    assert orden["garantia"]["proveedor"] == "Apple"

    # con repuestos y costo manual, el cliente sigue pagando 0
    client.post(f"{URL}/{orden['idorden']}/parts",
                json={"descripcion": "Pantalla OLED", "cantidad": 1, "costounitariousd": "250.00"}, headers=auth_headers)
    detalle = client.get(f"{URL}/{orden['idorden']}", headers=auth_headers).json()
    assert Decimal(detalle["costousd"]) == 0 and Decimal(detalle["totalrepuestosusd"]) == Decimal("250.00")
    _avanzar(client, auth_headers, orden["idorden"], "en_diagnostico")
    r = _avanzar(client, auth_headers, orden["idorden"], "en_reparacion", diagnostico="Pantalla dañada", costousd="99.00")
    assert Decimal(r.json()["costousd"]) == 0


def test_garantia_vencida_no_cubre(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    hoy = date.today()
    db_session.add(GarantiaUnidad(idunidad=unidades[0].idunidad, fechainicio=hoy - timedelta(days=400),
                                  fechafin=hoy - timedelta(days=35)))
    db_session.commit()
    assert _crear(client, auth_headers, unidades[0]).json()["cubiertagarantia"] is False


def test_codigo_correlativo_por_empresa(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    a = _crear(client, auth_headers, unidades[0]).json()
    b = _crear(client, auth_headers, unidades[1]).json()
    assert a["codigoorden"].endswith("000001") and b["codigoorden"].endswith("000002")


def test_orden_duplicada_y_unidad_invalida(client, db_session, setup_test_data, auth_headers):
    t1, t2 = setup_test_data["tenant1"], setup_test_data["tenant2"]
    _cli, unidades = _vender(client, db_session, auth_headers, t1)
    assert _crear(client, auth_headers, unidades[0]).status_code == 201
    assert _crear(client, auth_headers, unidades[0]).status_code == 409

    _var, _c, disponibles = _contexto(db_session, t1)  # 'disponible', no vendida
    assert _crear(client, auth_headers, disponibles[0]).status_code == 400

    _var2, _c2, ajenas = _contexto(db_session, t2)
    assert _crear(client, auth_headers, ajenas[0]).status_code == 404
    assert client.post(URL, json={"idunidad": unidades[1].idunidad, "descripcionfalla": "x"},
                       headers=auth_headers).status_code == 422


def test_flujo_completo_con_anclaje_exitoso(client, db_session, setup_test_data, auth_headers, ancla_ok):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    orden = _crear(client, auth_headers, unidades[0]).json()
    oid = orden["idorden"]

    # transiciones inválidas
    assert _avanzar(client, auth_headers, oid, "listo").status_code == 409
    assert _avanzar(client, auth_headers, oid, "entregado").status_code == 409

    assert _avanzar(client, auth_headers, oid, "en_diagnostico").status_code == 200
    # diagnóstico obligatorio al salir de en_diagnostico
    assert _avanzar(client, auth_headers, oid, "en_reparacion").status_code == 400
    ok = _avanzar(client, auth_headers, oid, "en_reparacion", diagnostico="Batería hinchada")
    assert ok.status_code == 200 and ok.json()["diagnostico"] == "Batería hinchada"

    client.post(f"{URL}/{oid}/parts", json={"descripcion": "Batería", "cantidad": 1, "costounitariousd": "80.00"},
                headers=auth_headers)
    assert _avanzar(client, auth_headers, oid, "listo").status_code == 200

    # entregado: fecha obligatoria y no futura
    assert _avanzar(client, auth_headers, oid, "entregado").status_code == 400
    futura = (get_bolivia_now() + timedelta(days=2)).isoformat()
    assert _avanzar(client, auth_headers, oid, "entregado", fechaentrega=futura).status_code == 400
    entrega = get_bolivia_now().isoformat()
    final = _avanzar(client, auth_headers, oid, "entregado", fechaentrega=entrega)
    assert final.status_code == 200, final.text
    data = final.json()
    assert data["estado"] == "entregado" and Decimal(data["costousd"]) == Decimal("80.00")
    assert data["txhash"].startswith("0xTX") and len(data["payloadhash"]) == 64
    assert ancla_ok and ancla_ok[0][2] == "reparacion"

    # cerrada: no hay más transiciones ni repuestos, pero la unidad puede ingresar de nuevo
    assert _avanzar(client, auth_headers, oid, "rechazado").status_code == 409
    assert client.post(f"{URL}/{oid}/parts", json={"descripcion": "Otro", "cantidad": 1, "costounitariousd": "1"},
                       headers=auth_headers).status_code == 409
    assert _crear(client, auth_headers, unidades[0]).status_code == 201


def test_anclaje_con_fallo_no_revierte_la_entrega(client, db_session, setup_test_data, auth_headers, monkeypatch):
    def _falla(*args, **kwargs):
        raise RuntimeError("red caída")

    monkeypatch.setattr(record_notarization_service.blockchain_registry, "anchor_hash", _falla)
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    oid = _crear(client, auth_headers, unidades[0]).json()["idorden"]
    _avanzar(client, auth_headers, oid, "en_diagnostico")
    _avanzar(client, auth_headers, oid, "en_reparacion", diagnostico="Falla")
    _avanzar(client, auth_headers, oid, "listo")
    r = _avanzar(client, auth_headers, oid, "entregado", fechaentrega=get_bolivia_now().isoformat())
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "entregado" and r.json()["txhash"] is None and r.json()["payloadhash"]


def test_rechazar_solo_hasta_diagnostico(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    a = _crear(client, auth_headers, unidades[0]).json()["idorden"]
    assert _avanzar(client, auth_headers, a, "rechazado").status_code == 200

    b = _crear(client, auth_headers, unidades[1]).json()["idorden"]
    _avanzar(client, auth_headers, b, "en_diagnostico")
    _avanzar(client, auth_headers, b, "en_reparacion", diagnostico="ok")
    assert _avanzar(client, auth_headers, b, "rechazado").status_code == 409


def test_repuestos_alta_baja_y_recalculo(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    oid = _crear(client, auth_headers, unidades[0]).json()["idorden"]
    r1 = client.post(f"{URL}/{oid}/parts", json={"descripcion": "Pantalla", "cantidad": 2, "costounitariousd": "50.00"},
                     headers=auth_headers)
    assert r1.status_code == 201 and Decimal(r1.json()["costousd"]) == Decimal("100.00")
    r2 = client.post(f"{URL}/{oid}/parts", json={"descripcion": "Cable", "cantidad": 1, "costounitariousd": "12.50"},
                     headers=auth_headers).json()
    assert Decimal(r2["costousd"]) == Decimal("112.50") and len(r2["repuestos"]) == 2
    idrep = r2["repuestos"][0]["idrepuesto"]
    quitado = client.delete(f"{URL}/{oid}/parts/{idrep}", headers=auth_headers)
    assert quitado.status_code == 200 and len(quitado.json()["repuestos"]) == 1
    assert Decimal(quitado.json()["costousd"]) == Decimal("12.50")
    assert client.delete(f"{URL}/{oid}/parts/999999", headers=auth_headers).status_code == 404
    assert client.post(f"{URL}/{oid}/parts", json={"descripcion": "X", "cantidad": 0, "costounitariousd": "1"},
                       headers=auth_headers).status_code == 422


def test_listado_filtros_y_detalle(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    a = _crear(client, auth_headers, unidades[0]).json()
    _crear(client, auth_headers, unidades[1])
    _avanzar(client, auth_headers, a["idorden"], "rechazado")

    todos = client.get(URL, headers=auth_headers).json()
    assert todos["total"] == 2
    assert client.get(f"{URL}?estado=rechazado", headers=auth_headers).json()["total"] == 1
    assert client.get(f"{URL}?cubiertagarantia=true", headers=auth_headers).json()["total"] == 0
    assert client.get(f"{URL}?q={a['codigoorden']}", headers=auth_headers).json()["total"] == 1
    assert client.get(f"{URL}?q={unidades[1].numeroserie}", headers=auth_headers).json()["total"] == 1
    assert client.get(f"{URL}?limit=1", headers=auth_headers).json()["items"].__len__() == 1
    manana = str(date.today() + timedelta(days=1))
    assert client.get(f"{URL}?desde={manana}", headers=auth_headers).json()["total"] == 0
    assert client.get(f"{URL}/{a['idorden']}", headers=auth_headers).json()["codigoorden"] == a["codigoorden"]

    hist = client.get(f"/api/v1/units/{unidades[0].idunidad}/repairs", headers=auth_headers).json()
    assert hist["total"] == 1


def test_aislamiento_entre_empresas(client, db_session, setup_test_data, auth_headers):
    t2 = setup_test_data["tenant2"]
    headers2 = _headers_con_rol(client, db_session, t2, "empresa-test-2", "AdministradorEmpresa")
    cliente2, unidades2 = _vender(client, db_session, headers2, t2)
    ajena = _crear(client, headers2, unidades2[0]).json()

    assert client.get(f"{URL}/{ajena['idorden']}", headers=auth_headers).status_code == 404
    assert _avanzar(client, auth_headers, ajena["idorden"], "rechazado").status_code == 404
    assert client.post(f"{URL}/{ajena['idorden']}/parts",
                       json={"descripcion": "x1", "cantidad": 1, "costounitariousd": "1"}, headers=auth_headers).status_code == 404
    assert client.get(URL, headers=auth_headers).json()["total"] == 0
    assert client.get(f"/api/v1/units/{unidades2[0].idunidad}/repairs", headers=auth_headers).status_code == 404


def test_permisos_por_rol(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    _cli, unidades = _vender(client, db_session, auth_headers, t1)
    oid = _crear(client, auth_headers, unidades[0]).json()["idorden"]

    auditor = _headers_con_rol(client, db_session, t1, "empresa-test-1", "Auditor")
    assert client.get(URL, headers=auditor).status_code == 200
    assert client.get(f"{URL}/{oid}", headers=auditor).status_code == 200
    assert _crear(client, auditor, unidades[1]).status_code == 403
    assert _avanzar(client, auditor, oid, "en_diagnostico").status_code == 403

    consumidor = _headers_con_rol(client, db_session, t1, "empresa-test-1", "Consumidor")
    assert client.get(URL, headers=consumidor).status_code == 403
    assert _crear(client, consumidor, unidades[1]).status_code == 403

    for rol in ("GestorVentasPostventa", "GestorOperaciones", "AdministradorEmpresa"):
        h = _headers_con_rol(client, db_session, t1, "empresa-test-1", rol)
        assert client.get(URL, headers=h).status_code == 200


def _consumidor_headers(client, db_session, tenant, email):
    user = User(nombrecompleto="Cliente Real", email=email, contrasenahash=hash_password("MiClave@123"), activo=True)
    db_session.add(user)
    db_session.flush()
    ut = UsuarioTenant(idusuario=user.idusuario, idtenant=tenant.idtenant)
    db_session.add(ut)
    db_session.flush()
    rol = db_session.execute(select(Role).where(Role.nombrerol == "Consumidor")).scalar_one_or_none()
    if not rol:
        rol = Role(nombrerol="Consumidor", descripcion="Consumidor (test)")
        db_session.add(rol)
        db_session.flush()
    db_session.add(UsuarioTenantRol(idusuariotenant=ut.idusuariotenant, idrol=rol.idrol))
    db_session.commit()
    resp = client.post("/api/v1/auth/login", json={"tenant_slug": "empresa-test-1", "email": email, "password": "MiClave@123"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}, ut


def test_mine_solo_devuelve_las_del_consumidor_y_notifica_listo(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    correo = f"cliente-{uuid.uuid4().hex[:8]}@test.com"
    _cli, suyas = _vender(client, db_session, auth_headers, t1, email=correo, cantidad=1)
    _otro, ajenas = _vender(client, db_session, auth_headers, t1, cantidad=1)
    mia = _crear(client, auth_headers, suyas[0]).json()
    _crear(client, auth_headers, ajenas[0])

    cons_headers, ut = _consumidor_headers(client, db_session, t1, correo)
    res = client.get(f"{URL}/mine", headers=cons_headers)
    assert res.status_code == 200, res.text
    assert [o["idorden"] for o in res.json()["items"]] == [mia["idorden"]]
    # un consumidor no puede ver el detalle de gestión ni listar todas
    assert client.get(f"{URL}/{mia['idorden']}", headers=cons_headers).status_code == 403
    # el personal no usa /mine
    assert client.get(f"{URL}/mine", headers=auth_headers).status_code == 403

    _avanzar(client, auth_headers, mia["idorden"], "en_diagnostico")
    _avanzar(client, auth_headers, mia["idorden"], "en_reparacion", diagnostico="Falla")
    _avanzar(client, auth_headers, mia["idorden"], "listo")
    avisos = db_session.execute(
        select(Notificacion).where(Notificacion.idusuariotenant == ut.idusuariotenant)
    ).scalars().all()
    assert any("listo para retirar" in n.titulo for n in avisos)


def test_unidad_tiene_reparacion_abierta(client, db_session, setup_test_data, auth_headers):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    assert unidad_tiene_reparacion_abierta(db_session, unidades[0]) is False
    oid = _crear(client, auth_headers, unidades[0]).json()["idorden"]
    assert unidad_tiene_reparacion_abierta(db_session, unidades[0]) is True
    _avanzar(client, auth_headers, oid, "rechazado")
    assert unidad_tiene_reparacion_abierta(db_session, unidades[0]) is False


def test_reparacion_entregada_aparece_en_la_linea_de_tiempo(client, db_session, setup_test_data, auth_headers, ancla_ok):
    _cli, unidades = _vender(client, db_session, auth_headers, setup_test_data["tenant1"])
    unidad = unidades[0]
    db_session.add(CodigoQR(idunidad=unidad.idunidad, tokenpublico=uuid.uuid4().hex,
                            url=f"https://example.com/trace/{unidad.uuidpublico}", activo=True))
    db_session.commit()

    oid = _crear(client, auth_headers, unidad).json()["idorden"]
    assert not [e for e in client.get(f"/api/v1/trace/{unidad.uuidpublico}").json()["eventos"]
                if e["tipoevento"] == "reparacion"]
    _avanzar(client, auth_headers, oid, "en_diagnostico")
    _avanzar(client, auth_headers, oid, "en_reparacion", diagnostico="x diag")
    _avanzar(client, auth_headers, oid, "listo")
    _avanzar(client, auth_headers, oid, "entregado", fechaentrega=get_bolivia_now().isoformat())

    eventos = [e for e in client.get(f"/api/v1/trace/{unidad.uuidpublico}").json()["eventos"]
               if e["tipoevento"] == "reparacion"]
    assert len(eventos) == 1
    assert eventos[0]["descripcion"] == "Reparación en servicio técnico"
    assert eventos[0]["txhash"].startswith("0xTX") and eventos[0]["payloadhash"]
