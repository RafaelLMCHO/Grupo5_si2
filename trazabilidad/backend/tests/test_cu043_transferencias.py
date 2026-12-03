"""CU-043 - Transferencia de propiedad certificada."""
from datetime import timedelta
import uuid

import pytest
from sqlalchemy import func, select

from app.controllers.shared import get_bolivia_now
from app.core.security import hash_password
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu003_roles_permisos.role import Role
from app.models.cu003_roles_permisos.usuario_tenant_rol import UsuarioTenantRol
from app.models.cu005_bitacora.notification import Notificacion
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu016_codigos_qr.qr_code import CodigoQR
from app.packages.p5_comercial.controllers.cu043_transferencias import transfer_service
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import (
    PropietarioUnidad, TransferenciaPropiedad,
)
from app.services import record_notarization_service
from app.services.unit_ownership_service import dueno_actual_id, propietario_actual
from tests.test_cu044_dispositivos_reportados import _headers_con_rol
from tests.test_sprint4_comercial_cu025_a_cu031 import _contexto, _venta_payload

URL = "/api/v1/transfers"
SLUG1, SLUG2 = "empresa-test-1", "empresa-test-2"


def _consumidor(client, db, tenant, slug):
    """Usuario con rol Consumidor y su actor cliente (mismo correo, como en CU-028). Devuelve (headers, email, actor)."""
    suf = uuid.uuid4().hex[:8]
    email = f"cons-{suf}@test.com"
    user = User(nombrecompleto=f"Consumidor {suf}", email=email, contrasenahash=hash_password("MiClave@123"), activo=True)
    db.add(user)
    db.flush()
    ut = UsuarioTenant(idusuario=user.idusuario, idtenant=tenant.idtenant)
    db.add(ut)
    db.flush()
    rol = db.execute(select(Role).where(Role.nombrerol == "Consumidor")).scalar_one_or_none()
    if not rol:
        rol = Role(nombrerol="Consumidor", descripcion="Consumidor (test)")
        db.add(rol)
        db.flush()
    db.add(UsuarioTenantRol(idusuariotenant=ut.idusuariotenant, idrol=rol.idrol))
    actor = ActorCadena(idtenant=tenant.idtenant, nombre=f"Cliente {suf}", email=email, tipoactor="CONSUMIDOR")
    db.add(actor)
    db.commit()
    r = client.post("/api/v1/auth/login", json={"tenant_slug": slug, "email": email, "password": "MiClave@123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, email, actor


def _vender_a(client, db, headers, tenant, actor, cantidad=2):
    """Vende unidades nuevas por la API al actor cliente indicado: quedan 'vendido' con ese dueño."""
    var, _otro, unidades = _contexto(db, tenant, cantidad_unidades=cantidad)
    resp = client.post("/api/v1/sales", json=_venta_payload(var, actor, unidades), headers=headers)
    assert resp.status_code == 201, resp.text
    return unidades


@pytest.fixture
def escena(client, db_session, setup_test_data, auth_headers):
    """Consumidores A (dueño de 2 unidades vendidas) y B (receptor), más un gestor."""
    t1 = setup_test_data["tenant1"]
    ha, ea, actor_a = _consumidor(client, db_session, t1, SLUG1)
    hb, eb, actor_b = _consumidor(client, db_session, t1, SLUG1)
    unidades = _vender_a(client, db_session, auth_headers, t1, actor_a)
    return dict(t1=t1, ha=ha, hb=hb, a=actor_a, b=actor_b, unidades=unidades, gestor=auth_headers)


def _iniciar(client, headers, unidad, **extra):
    return client.post(URL, json={"idunidad": unidad.idunidad, **extra}, headers=headers)


def _aceptar(client, headers, codigo):
    return client.post(f"{URL}/accept", json={"codigo": codigo}, headers=headers)


@pytest.fixture
def ancla_ok(monkeypatch):
    llamadas = []

    def _anchor(event_id, payloadhash, idtenant, occurred_at, event_type):
        llamadas.append((event_id, event_type))
        return "0xTR" + payloadhash[:10]

    monkeypatch.setattr(record_notarization_service.blockchain_registry, "anchor_hash", _anchor)
    return llamadas


# ------------------------------- flujo feliz -------------------------------
def test_flujo_completo_y_historial_de_dos_propietarios(client, db_session, escena, ancla_ok):
    e = escena
    r = _iniciar(client, e["ha"], e["unidades"][0], nota="Reventa")
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["estado"] == "pendiente" and t["codigo"] and t["idcedente"] == e["a"].idactor
    venc = (get_bolivia_now() + timedelta(hours=72) - __import__("datetime").datetime.fromisoformat(t["fechavencimiento"]))
    assert abs(venc.total_seconds()) < 120

    r = _aceptar(client, e["hb"], t["codigo"])
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["estado"] == "aceptada" and data["idreceptor"] == e["b"].idactor and data["fecharespuesta"]
    assert data["codigo"] is None  # el receptor no ve el código
    assert data["txhash"].startswith("0xTR") and data["payloadhash"]
    assert ancla_ok and ancla_ok[0][1] == "transferencia" and ancla_ok[0][0] >= 3_000_000_000

    owners = client.get(f"/api/v1/units/{e['unidades'][0].idunidad}/owners", headers=e["gestor"]).json()
    assert owners["total"] == 2
    primero, segundo = owners["items"]
    assert primero["idcliente"] == e["a"].idactor and primero["hasta"] is not None and primero["origen"] == "venta"
    assert segundo["idcliente"] == e["b"].idactor and segundo["hasta"] is None and segundo["actual"] is True
    assert segundo["origen"] == "transferencia" and segundo["idtransferencia"] == t["idtransferencia"]
    assert segundo["txhash"] == data["txhash"] and primero["txhash"] is None
    assert dueno_actual_id(db_session, e["unidades"][0].idunidad) == e["b"].idactor
    # El cedente fue notificado
    assert db_session.execute(select(func.count()).select_from(Notificacion).where(
        Notificacion.titulo == "Transferencia aceptada")).scalar_one() >= 1


def test_inicializacion_perezosa_desde_la_venta(client, db_session, escena):
    e = escena
    unidad = e["unidades"][0]
    assert db_session.execute(select(func.count()).select_from(PropietarioUnidad)
                              .where(PropietarioUnidad.idunidad == unidad.idunidad)).scalar_one() == 0
    # Consultar el historial no guarda nada, pero muestra al dueño deducido de la venta
    owners = client.get(f"/api/v1/units/{unidad.idunidad}/owners", headers=e["gestor"]).json()
    assert owners["total"] == 1 and owners["items"][0]["idpropietario"] is None and owners["items"][0]["actual"]
    assert db_session.execute(select(func.count()).select_from(PropietarioUnidad)
                              .where(PropietarioUnidad.idunidad == unidad.idunidad)).scalar_one() == 0
    # El primer movimiento sí crea la fila (origen venta)
    assert _iniciar(client, e["ha"], unidad).status_code == 201
    fila = db_session.execute(select(PropietarioUnidad).where(PropietarioUnidad.idunidad == unidad.idunidad)).scalar_one()
    assert fila.origen == "venta" and fila.hasta is None and fila.idcliente == e["a"].idactor and fila.idventa


def test_codigo_legible_y_unico(client, escena):
    e = escena
    a = _iniciar(client, e["ha"], e["unidades"][0]).json()["codigo"]
    b = _iniciar(client, e["ha"], e["unidades"][1]).json()["codigo"]
    assert a != b
    for c in (a, b):
        assert 8 <= len(c) <= 12 and c.isalnum() and c == c.upper()
        assert not set(c) & set("01OI")


def test_gestor_inicia_en_nombre_del_dueno_y_ve_el_codigo(client, escena):
    e = escena
    mal = _iniciar(client, e["gestor"], e["unidades"][0], idcedente=e["b"].idactor)
    assert mal.status_code == 409
    ok = _iniciar(client, e["gestor"], e["unidades"][0], idcedente=e["a"].idactor)
    assert ok.status_code == 201 and ok.json()["codigo"] and ok.json()["idcedente"] == e["a"].idactor


def test_consulta_previa_por_codigo(client, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    r = client.get(f"{URL}/by-code/{t['codigo'].lower()}", headers=e["hb"])
    assert r.status_code == 200 and r.json()["idtransferencia"] == t["idtransferencia"]
    assert r.json()["numeroserie"] == e["unidades"][0].numeroserie and "***" in r.json()["cedentenombre"]
    assert client.get(f"{URL}/by-code/NOEXISTE22", headers=e["hb"]).status_code == 404


# ------------------------------- reglas de negocio -------------------------
def test_no_se_inicia_una_unidad_no_vendida(client, db_session, setup_test_data, escena):
    _v, _c, libres = _contexto(db_session, setup_test_data["tenant1"], cantidad_unidades=1)
    r = _iniciar(client, escena["gestor"], libres[0])
    assert r.status_code == 409 and "vendida" in r.json()["detail"]


def test_no_se_inicia_si_no_eres_el_dueno(client, db_session, setup_test_data, escena):
    otro, _e, _a = _consumidor(client, db_session, setup_test_data["tenant1"], SLUG1)
    assert _iniciar(client, otro, escena["unidades"][0]).status_code == 403
    assert _iniciar(client, escena["hb"], escena["unidades"][0]).status_code == 403


def test_una_sola_transferencia_pendiente_por_unidad(client, escena):
    e = escena
    assert _iniciar(client, e["ha"], e["unidades"][0]).status_code == 201
    r = _iniciar(client, e["ha"], e["unidades"][0])
    assert r.status_code == 409 and "pendiente" in r.json()["detail"]


def test_bloqueos_devolucion_reparacion_y_robo(client, escena):
    e, g = escena, escena["gestor"]
    u_dev, u_rep = e["unidades"]
    # reparación abierta
    assert client.post("/api/v1/repairs", json={"idunidad": u_rep.idunidad, "descripcionfalla": "No enciende nada"},
                       headers=g).status_code == 201
    r = _iniciar(client, e["ha"], u_rep)
    assert r.status_code == 409 and "reparación" in r.json()["detail"]
    # robo activo
    assert client.post("/api/v1/stolen-devices", json={
        "tipo": "robo", "idunidad": u_dev.idunidad, "fechahecho": str(get_bolivia_now().date()), "descripcion": "Robo"},
        headers=g).status_code == 201
    r = _iniciar(client, e["ha"], u_dev)
    assert r.status_code == 409 and "robada" in r.json()["detail"]


def test_bloqueo_por_devolucion_abierta(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    ha, _ea, actor = _consumidor(client, db_session, t1, SLUG1)
    var, _c, unidades = _contexto(db_session, t1, cantidad_unidades=1)
    venta = client.post("/api/v1/sales", json=_venta_payload(var, actor, unidades), headers=auth_headers).json()
    dev = client.post("/api/v1/returns", json={"idventa": venta["idventa"], "motivo": "defecto_fabrica",
                      "descripcion": "No enciende", "idunidades": [unidades[0].idunidad]}, headers=auth_headers)
    assert dev.status_code == 201, dev.text
    assert transfer_service.unidad_tiene_devolucion_abierta(db_session, unidades[0].idunidad) is True
    r = _iniciar(client, ha, unidades[0])
    assert r.status_code == 409 and "devolución" in r.json()["detail"]


def test_se_revalida_robo_al_aceptar(client, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    client.post("/api/v1/stolen-devices", json={
        "tipo": "perdida", "idunidad": e["unidades"][0].idunidad,
        "fechahecho": str(get_bolivia_now().date()), "descripcion": "Perdido"}, headers=e["gestor"])
    r = _aceptar(client, e["hb"], t["codigo"])
    assert r.status_code == 409 and "robada" in r.json()["detail"]


# ------------------------------- aceptación --------------------------------
def test_transferencia_vencida_no_se_puede_aceptar(client, db_session, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    fila = db_session.get(TransferenciaPropiedad, t["idtransferencia"])
    fila.fechavencimiento = get_bolivia_now() - timedelta(hours=1)
    db_session.commit()

    r = _aceptar(client, e["hb"], t["codigo"])
    assert r.status_code == 410 and "venció" in r.json()["detail"]
    db_session.expire_all()
    assert db_session.get(TransferenciaPropiedad, t["idtransferencia"]).estado == "vencida"
    assert client.get(f"{URL}/{t['idtransferencia']}", headers=e["ha"]).json()["estado"] == "vencida"
    # vencida libera la unidad: se puede iniciar otra
    assert _iniciar(client, e["ha"], e["unidades"][0]).status_code == 201


def test_listar_marca_vencidas(client, db_session, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    db_session.get(TransferenciaPropiedad, t["idtransferencia"]).fechavencimiento = get_bolivia_now() - timedelta(minutes=1)
    db_session.commit()
    items = client.get(URL, params={"estado": "vencida"}, headers=e["ha"]).json()["items"]
    assert [i["idtransferencia"] for i in items] == [t["idtransferencia"]]
    assert transfer_service.expirar_transferencias_vencidas(db_session, get_bolivia_now()) == 0


def test_receptor_igual_al_cedente_y_codigo_invalido(client, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    r = _aceptar(client, e["ha"], t["codigo"])
    assert r.status_code == 409 and "mismo" in r.json()["detail"]
    assert _aceptar(client, e["hb"], "ZZZZZZZZZZ").status_code == 404


def test_receptor_de_otra_empresa_no_puede_aceptar(client, db_session, setup_test_data, escena):
    t = _iniciar(client, escena["ha"], escena["unidades"][0]).json()
    h2, _e2, _a2 = _consumidor(client, db_session, setup_test_data["tenant2"], SLUG2)
    r = _aceptar(client, h2, t["codigo"])
    assert r.status_code == 404
    assert client.get(f"{URL}/{t['idtransferencia']}", headers=h2).status_code == 404


def test_codigo_de_un_solo_uso(client, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    assert _aceptar(client, e["hb"], t["codigo"]).status_code == 200
    r = _aceptar(client, e["hb"], t["codigo"])
    assert r.status_code == 409 and "aceptada" in r.json()["detail"]


def test_rechazo_y_cancelacion(client, db_session, setup_test_data, escena):
    e = escena
    t1 = _iniciar(client, e["ha"], e["unidades"][0]).json()
    assert client.post(f"{URL}/{t1['idtransferencia']}/reject", headers=e["ha"]).status_code == 409  # el cedente cancela, no rechaza
    r = client.post(f"{URL}/{t1['idtransferencia']}/reject", headers=e["hb"])
    assert r.status_code == 200 and r.json()["estado"] == "rechazada" and r.json()["idreceptor"] == e["b"].idactor
    assert _aceptar(client, e["hb"], t1["codigo"]).status_code == 409

    t2 = _iniciar(client, e["ha"], e["unidades"][0]).json()  # la unidad quedó libre otra vez
    otro, _e, _a = _consumidor(client, db_session, setup_test_data["tenant1"], SLUG1)
    assert client.post(f"{URL}/{t2['idtransferencia']}/cancel", headers=otro).status_code == 403
    c = client.post(f"{URL}/{t2['idtransferencia']}/cancel", headers=e["ha"])
    assert c.status_code == 200 and c.json()["estado"] == "cancelada"
    assert client.post(f"{URL}/{t2['idtransferencia']}/cancel", headers=e["ha"]).status_code == 409

    t3 = _iniciar(client, e["ha"], e["unidades"][0]).json()
    assert client.post(f"{URL}/{t3['idtransferencia']}/cancel", headers=e["gestor"]).json()["estado"] == "cancelada"


def test_una_sola_fila_abierta_tras_ir_y_volver(client, db_session, escena, ancla_ok):
    e = escena
    unidad = e["unidades"][0]
    t = _iniciar(client, e["ha"], unidad).json()
    assert _aceptar(client, e["hb"], t["codigo"]).status_code == 200
    vuelta = _iniciar(client, e["hb"], unidad).json()          # ahora B es el dueño
    assert _iniciar(client, e["ha"], unidad).status_code == 403  # A ya no puede
    assert _aceptar(client, e["ha"], vuelta["codigo"]).status_code == 200
    filas = db_session.execute(select(PropietarioUnidad).where(PropietarioUnidad.idunidad == unidad.idunidad)
                               .order_by(PropietarioUnidad.idpropietario)).scalars().all()
    assert len(filas) == 3 and sum(1 for f in filas if f.hasta is None) == 1
    assert filas[-1].idcliente == e["a"].idactor
    assert propietario_actual(db_session, unidad).idpropietario == filas[-1].idpropietario


# ------------------------------- anclaje -----------------------------------
def test_anclaje_con_fallo_no_revierte_la_transferencia(client, escena, monkeypatch):
    def _falla(*a, **k):
        raise RuntimeError("red caída")

    monkeypatch.setattr(record_notarization_service.blockchain_registry, "anchor_hash", _falla)
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    r = _aceptar(client, e["hb"], t["codigo"])
    assert r.status_code == 200 and r.json()["estado"] == "aceptada"
    assert r.json()["txhash"] is None and r.json()["payloadhash"]


def test_transferencia_aparece_en_la_linea_de_tiempo(client, db_session, escena, ancla_ok):
    e = escena
    unidad = e["unidades"][0]
    db_session.add(CodigoQR(idunidad=unidad.idunidad, tokenpublico=uuid.uuid4().hex,
                            url=f"https://example.com/trace/{unidad.uuidpublico}", activo=True))
    db_session.commit()
    t = _iniciar(client, e["ha"], unidad).json()
    assert not [x for x in client.get(f"/api/v1/trace/{unidad.uuidpublico}").json()["eventos"]
                if x["tipoevento"] == "transferencia"]
    _aceptar(client, e["hb"], t["codigo"])
    ev = [x for x in client.get(f"/api/v1/trace/{unidad.uuidpublico}").json()["eventos"]
          if x["tipoevento"] == "transferencia"]
    assert len(ev) == 1 and ev[0]["descripcion"] == "Transferencia de propiedad" and ev[0]["txhash"].startswith("0xTR")
    assert "cedente" not in str(ev[0]).lower()


# ------------------------------- listado, detalle, permisos ----------------
def test_listado_paginado_y_visibilidad_del_codigo(client, db_session, setup_test_data, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    _iniciar(client, e["ha"], e["unidades"][1])
    propias = client.get(URL, headers=e["ha"]).json()
    assert propias["total"] == 2 and all(i["codigo"] for i in propias["items"])
    pag = client.get(URL, params={"limit": 1, "skip": 1}, headers=e["ha"]).json()
    assert pag["total"] == 2 and len(pag["items"]) == 1
    assert client.get(URL, params={"q": e["unidades"][0].numeroserie}, headers=e["ha"]).json()["total"] == 1
    assert client.get(URL, params={"q": t["codigo"][:5]}, headers=e["gestor"]).json()["total"] >= 1
    # B (no participa todavía) no ve nada; un tercero tampoco puede ver el detalle
    assert client.get(URL, headers=e["hb"]).json()["total"] == 0
    assert client.get(f"{URL}/{t['idtransferencia']}", headers=e["hb"]).status_code == 404
    # el gestor ve todas y con código
    todas = client.get(URL, headers=e["gestor"]).json()
    assert todas["total"] >= 2 and all(i["codigo"] for i in todas["items"])


def test_permisos_por_rol(client, db_session, setup_test_data, escena):
    e = escena
    t1 = setup_test_data["tenant1"]
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    ops = _headers_con_rol(client, db_session, t1, SLUG1, "GestorOperaciones")
    assert client.get(URL, headers=ops).status_code == 403
    assert _iniciar(client, ops, e["unidades"][1]).status_code == 403
    aud = _headers_con_rol(client, db_session, t1, SLUG1, "Auditor")
    lista = client.get(URL, headers=aud)
    assert lista.status_code == 200 and lista.json()["total"] >= 1
    assert all(i["codigo"] is None for i in lista.json()["items"])  # el Auditor no ve códigos
    assert "***" in lista.json()["items"][0]["cedentenombre"]
    assert _iniciar(client, aud, e["unidades"][1]).status_code == 403
    assert client.post(f"{URL}/accept", json={"codigo": t["codigo"]}, headers=aud).status_code == 403
    assert client.post(f"{URL}/accept", json={"codigo": t["codigo"]}, headers=e["gestor"]).status_code in (403, 404)
    # historial de propietarios: Auditor enmascarado, gestor completo, Consumidor sin acceso
    ow_a = client.get(f"/api/v1/units/{e['unidades'][0].idunidad}/owners", headers=aud).json()["items"][0]
    ow_g = client.get(f"/api/v1/units/{e['unidades'][0].idunidad}/owners", headers=e["gestor"]).json()["items"][0]
    assert "***" in ow_a["clientenombre"] and "***" not in ow_g["clientenombre"]
    assert client.get(f"/api/v1/units/{e['unidades'][0].idunidad}/owners", headers=e["ha"]).status_code == 403


def test_aislamiento_entre_empresas(client, db_session, setup_test_data, escena):
    e = escena
    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    g2 = _headers_con_rol(client, db_session, setup_test_data["tenant2"], SLUG2, "AdministradorEmpresa")
    assert client.get(f"{URL}/{t['idtransferencia']}", headers=g2).status_code == 404
    assert client.post(f"{URL}/{t['idtransferencia']}/cancel", headers=g2).status_code == 404
    assert t["idtransferencia"] not in [i["idtransferencia"] for i in client.get(URL, headers=g2).json()["items"]]
    assert client.get(f"/api/v1/units/{e['unidades'][0].idunidad}/owners", headers=g2).status_code == 404
    assert _iniciar(client, g2, e["unidades"][0]).status_code == 404



def test_mis_dispositivos_sigue_al_dueno_actual(client, db_session, escena):
    e = escena
    de_a = client.get(f"{URL}/my-devices", headers=e["ha"]).json()
    assert de_a["total"] == 2 and {i["idunidad"] for i in de_a["items"]} == {u.idunidad for u in e["unidades"]}
    assert all(i["modelo"] and not i["transferencia_pendiente"] for i in de_a["items"])
    assert client.get(f"{URL}/my-devices", headers=e["hb"]).json()["total"] == 0

    t = _iniciar(client, e["ha"], e["unidades"][0]).json()
    pend = {i["idunidad"]: i["transferencia_pendiente"] for i in client.get(f"{URL}/my-devices", headers=e["ha"]).json()["items"]}
    assert pend[e["unidades"][0].idunidad] is True and pend[e["unidades"][1].idunidad] is False

    assert _aceptar(client, e["hb"], t["codigo"]).status_code == 200
    # tras aceptar, el equipo pasa a B y deja de figurar en A
    assert [i["idunidad"] for i in client.get(f"{URL}/my-devices", headers=e["hb"]).json()["items"]] == [e["unidades"][0].idunidad]
    assert [i["idunidad"] for i in client.get(f"{URL}/my-devices", headers=e["ha"]).json()["items"]] == [e["unidades"][1].idunidad]
    # solo el Consumidor lo usa
    assert client.get(f"{URL}/my-devices", headers=e["gestor"]).status_code == 403
