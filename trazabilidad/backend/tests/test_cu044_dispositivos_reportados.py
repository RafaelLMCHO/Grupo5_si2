"""CU-044 - Dispositivos robados o perdidos (API, permisos, aislamiento y bloqueos)."""
from datetime import date, timedelta
import uuid

from sqlalchemy import select

from app.core.security import hash_password
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu003_roles_permisos.role import Role
from app.models.cu003_roles_permisos.usuario_tenant_rol import UsuarioTenantRol
from app.models.cu005_bitacora.notification import Notificacion
from app.models.cu016_codigos_qr.qr_code import CodigoQR
from tests.test_sprint4_comercial_cu025_a_cu031 import _contexto, _venta_payload

URL = "/api/v1/stolen-devices"


def _headers_con_rol(client, db_session, tenant, slug, rol):
    """Crea un usuario con UN solo rol en la empresa y devuelve sus headers."""
    suf = uuid.uuid4().hex[:8]
    user = User(
        nombrecompleto=f"Usuario {rol} {suf}", email=f"{rol.lower()}-{suf}@test.com",
        contrasenahash=hash_password("MiClave@123"), activo=True,
    )
    db_session.add(user)
    db_session.flush()
    ut = UsuarioTenant(idusuario=user.idusuario, idtenant=tenant.idtenant)
    db_session.add(ut)
    db_session.flush()
    r = db_session.execute(select(Role).where(Role.nombrerol == rol)).scalar_one_or_none()
    if not r:
        r = Role(nombrerol=rol, descripcion=f"{rol} (test)")
        db_session.add(r)
        db_session.flush()
    db_session.add(UsuarioTenantRol(idusuariotenant=ut.idusuariotenant, idrol=r.idrol))
    db_session.commit()
    resp = client.post("/api/v1/auth/login", json={"tenant_slug": slug, "email": user.email, "password": "MiClave@123"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _payload(**extra):
    base = {"tipo": "robo", "fechahecho": str(date.today() - timedelta(days=1)), "lugar": "Santa Cruz",
            "descripcion": "Robo en la calle", "numerodenuncia": "DEN-001"}
    base.update(extra)
    return base


def test_crear_reporte_por_unidad(client, db_session, setup_test_data, auth_headers):
    _var, _cli, unidades = _contexto(db_session, setup_test_data["tenant1"])
    resp = client.post(URL, json=_payload(idunidad=unidades[0].idunidad), headers=auth_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["estado"] == "activo"
    assert data["numeroserie"] == unidades[0].numeroserie
    assert data["modelo"]


def test_crear_reporte_por_imei_enlaza_la_unidad(client, db_session, setup_test_data, auth_headers):
    _var, _cli, unidades = _contexto(db_session, setup_test_data["tenant1"])
    unidades[0].imei1 = "356938035643809"
    db_session.commit()
    resp = client.post(URL, json=_payload(imei="356938035643809"), headers=auth_headers)
    assert resp.status_code == 201, resp.text
    assert resp.json()["idunidad"] == unidades[0].idunidad


def test_crear_reporte_de_equipo_no_registrado_por_serie(client, setup_test_data, auth_headers):
    resp = client.post(URL, json=_payload(tipo="perdida", numeroserie="SERIE-NO-REGISTRADA"), headers=auth_headers)
    assert resp.status_code == 201, resp.text
    assert resp.json()["idunidad"] is None
    assert resp.json()["tipo"] == "perdida"


def test_validaciones_de_campos(client, db_session, setup_test_data, auth_headers):
    # sin ningun identificador -> 422
    assert client.post(URL, json=_payload(), headers=auth_headers).status_code == 422
    # tipo invalido -> 422
    assert client.post(URL, json=_payload(tipo="hurto", imei="1"), headers=auth_headers).status_code == 422
    # unidad inexistente en la empresa -> 404
    assert client.post(URL, json=_payload(idunidad=99999999), headers=auth_headers).status_code == 404


def test_fecha_futura_rechazada(client, setup_test_data, auth_headers):
    futura = str(date.today() + timedelta(days=3))
    resp = client.post(URL, json=_payload(imei="111", fechahecho=futura), headers=auth_headers)
    assert resp.status_code == 400


def test_duplicado_activo_409_por_unidad_e_imei(client, db_session, setup_test_data, auth_headers):
    _var, _cli, unidades = _contexto(db_session, setup_test_data["tenant1"])
    assert client.post(URL, json=_payload(idunidad=unidades[0].idunidad), headers=auth_headers).status_code == 201
    assert client.post(URL, json=_payload(idunidad=unidades[0].idunidad), headers=auth_headers).status_code == 409
    assert client.post(URL, json=_payload(imei="999000111222333"), headers=auth_headers).status_code == 201
    assert client.post(URL, json=_payload(imei="999000111222333"), headers=auth_headers).status_code == 409


def test_listado_paginado_con_filtros(client, db_session, setup_test_data, auth_headers):
    for i in range(3):
        client.post(URL, json=_payload(imei=f"70000000000000{i}", numerodenuncia=f"DEN-LST-{i}"), headers=auth_headers)
    client.post(URL, json=_payload(tipo="perdida", numeroserie="SERIE-PERDIDA-X"), headers=auth_headers)

    todos = client.get(URL, headers=auth_headers).json()
    assert todos["total"] == 4 and len(todos["items"]) == 4
    pagina = client.get(f"{URL}?limit=2&skip=0", headers=auth_headers).json()
    assert pagina["total"] == 4 and len(pagina["items"]) == 2
    assert client.get(f"{URL}?tipo=perdida", headers=auth_headers).json()["total"] == 1
    assert client.get(f"{URL}?q=DEN-LST-1", headers=auth_headers).json()["total"] == 1
    assert client.get(f"{URL}?q=perdida-x", headers=auth_headers).json()["total"] == 1
    assert client.get(f"{URL}?estado=recuperado", headers=auth_headers).json()["total"] == 0
    hoy = str(date.today())
    assert client.get(f"{URL}?desde={hoy}", headers=auth_headers).json()["total"] == 0


def test_resolver_y_no_resolver_dos_veces(client, setup_test_data, auth_headers):
    idreporte = client.post(URL, json=_payload(imei="800000000000001"), headers=auth_headers).json()["idreporte"]
    resp = client.patch(f"{URL}/{idreporte}/resolve",
                        json={"estado": "recuperado", "observacion": "Lo devolvió la policía"}, headers=auth_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["estado"] == "recuperado" and data["fecharesolucion"] and data["idusuarioresuelve"]
    again = client.patch(f"{URL}/{idreporte}/resolve",
                         json={"estado": "descartado", "observacion": "otra vez"}, headers=auth_headers)
    assert again.status_code == 409
    # estado invalido -> 422
    assert client.patch(f"{URL}/{idreporte}/resolve",
                        json={"estado": "activo", "observacion": "xxx"}, headers=auth_headers).status_code == 422


def test_detalle_y_check(client, db_session, setup_test_data, auth_headers):
    _var, _cli, unidades = _contexto(db_session, setup_test_data["tenant1"])
    creado = client.post(URL, json=_payload(idunidad=unidades[0].idunidad), headers=auth_headers).json()
    assert client.get(f"{URL}/{creado['idreporte']}", headers=auth_headers).status_code == 200
    ok = client.get(f"{URL}/check?idunidad={unidades[0].idunidad}", headers=auth_headers).json()
    assert ok["reportado"] is True and ok["tipo"] == "robo"
    assert client.get(f"{URL}/check?idunidad={unidades[1].idunidad}", headers=auth_headers).json()["reportado"] is False
    assert client.get(f"{URL}/check", headers=auth_headers).status_code == 400


def test_aislamiento_entre_empresas(client, db_session, setup_test_data, auth_headers):
    t2 = setup_test_data["tenant2"]
    headers2 = _headers_con_rol(client, db_session, t2, "empresa-test-2", "AdministradorEmpresa")
    ajeno = client.post(URL, json=_payload(imei="123123123123123"), headers=headers2).json()

    assert client.get(f"{URL}/{ajeno['idreporte']}", headers=auth_headers).status_code == 404
    assert client.patch(f"{URL}/{ajeno['idreporte']}/resolve",
                        json={"estado": "descartado", "observacion": "intento"}, headers=auth_headers).status_code == 404
    ids = [r["idreporte"] for r in client.get(URL, headers=auth_headers).json()["items"]]
    assert ajeno["idreporte"] not in ids
    # la empresa 1 si puede reportar el mismo IMEI para su propio inventario (no hay choque entre empresas)
    assert client.post(URL, json=_payload(imei="123123123123123"), headers=auth_headers).status_code == 201


def test_permisos_por_rol(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    creado = client.post(URL, json=_payload(imei="555000555000555"), headers=auth_headers).json()

    consumidor = _headers_con_rol(client, db_session, t1, "empresa-test-1", "Consumidor")
    assert client.get(URL, headers=consumidor).status_code == 403
    assert client.post(URL, json=_payload(imei="1"), headers=consumidor).status_code == 403

    auditor = _headers_con_rol(client, db_session, t1, "empresa-test-1", "Auditor")
    assert client.get(URL, headers=auditor).status_code == 200
    assert client.get(f"{URL}/{creado['idreporte']}", headers=auditor).status_code == 200
    assert client.post(URL, json=_payload(imei="2"), headers=auditor).status_code == 403
    assert client.patch(f"{URL}/{creado['idreporte']}/resolve",
                        json={"estado": "descartado", "observacion": "no debe"}, headers=auditor).status_code == 403

    ventas = _headers_con_rol(client, db_session, t1, "empresa-test-1", "GestorVentasPostventa")
    assert client.post(URL, json=_payload(imei="3"), headers=ventas).status_code == 201

    assert client.get(URL).status_code in (401, 403)


def test_notifica_a_administradores(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    admin_headers = _headers_con_rol(client, db_session, t1, "empresa-test-1", "AdministradorEmpresa")
    antes = db_session.execute(select(Notificacion)).scalars().all()
    resp = client.post(URL, json=_payload(imei="444000444000444"), headers=admin_headers)
    assert resp.status_code == 201
    despues = db_session.execute(select(Notificacion)).scalars().all()
    nuevas = [n for n in despues if n not in antes]
    assert nuevas and all("reportado" in n.titulo.lower() for n in nuevas)


def test_bloqueo_de_venta_409(client, db_session, setup_test_data, auth_headers):
    var, cliente, unidades = _contexto(db_session, setup_test_data["tenant1"])
    unidades[0].imei1 = "356938035643000"
    db_session.commit()
    # reportada por IMEI (aun sin idunidad en el reporte) tambien bloquea
    idreporte = client.post(URL, json=_payload(imei="356938035643000"), headers=auth_headers).json()["idreporte"]

    resp = client.post("/api/v1/sales", json=_venta_payload(var, cliente, [unidades[0]]), headers=auth_headers)
    assert resp.status_code == 409, resp.text
    assert "robada" in resp.json()["detail"].lower()

    # la otra unidad se vende con normalidad
    ok = client.post("/api/v1/sales", json=_venta_payload(var, cliente, [unidades[1]]), headers=auth_headers)
    assert ok.status_code == 201, ok.text

    # al recuperarse, la unidad vuelve a poder venderse
    client.patch(f"{URL}/{idreporte}/resolve", json={"estado": "recuperado", "observacion": "Recuperado"},
                 headers=auth_headers)
    again = client.post("/api/v1/sales", json=_venta_payload(var, cliente, [unidades[0]]), headers=auth_headers)
    assert again.status_code == 201, again.text


def test_alerta_robo_en_trazabilidad_publica(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    _var, _cli, unidades = _contexto(db_session, t1)
    unidad = unidades[0]
    db_session.add(CodigoQR(idunidad=unidad.idunidad, tokenpublico=uuid.uuid4().hex,
                            url=f"https://example.com/trace/{unidad.uuidpublico}", activo=True))
    db_session.commit()

    limpio = client.get(f"/api/v1/trace/{unidad.uuidpublico}")
    assert limpio.status_code == 200
    assert limpio.json().get("alerta_robo") is None

    idreporte = client.post(URL, json=_payload(idunidad=unidad.idunidad), headers=auth_headers).json()["idreporte"]
    alerta = client.get(f"/api/v1/trace/{unidad.uuidpublico}").json()["alerta_robo"]
    assert alerta == {"activo": True, "tipo": "robo", "fecha": str(date.today() - timedelta(days=1))}

    client.patch(f"{URL}/{idreporte}/resolve", json={"estado": "descartado", "observacion": "Falsa alarma"},
                 headers=auth_headers)
    assert client.get(f"/api/v1/trace/{unidad.uuidpublico}").json().get("alerta_robo") is None
