"""CU-042 - Scorecard de proveedores y transportistas (cálculo, ranking, tendencia, permisos)."""
from datetime import date, datetime, timedelta
from decimal import Decimal
import uuid

import pytest
from sqlalchemy import event

from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p2_catalogo.models.cu010_ordenes_compra.purchase import Compra
from app.packages.p2_catalogo.models.cu012_recepciones.reception import RecepcionCompra
from app.packages.p3_actores.models.cu014_ubicaciones.location import Ubicacion
from app.packages.p4_trazabilidad.models.cu019_envios_logisticos.shipment import Envio
from app.packages.p4_trazabilidad.models.cu020_asignacion_unidades_envio.shipment_unit import EnvioUnidad
from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import (
    Alerta, EventoTrazabilidad, EventoUnidad,
)
from app.packages.p7_reportes.controllers.cu042_scorecard import scorecard_service as svc
from tests.conftest import engine
from tests.test_cu044_dispositivos_reportados import _headers_con_rol
from tests.test_sprint4_comercial_cu025_a_cu031 import _contexto

URL = "/api/v1/reports/scorecard"
HOY = date.today()


def _dias(n):
    return HOY - timedelta(days=n)


def _dt(n, hora=12):
    return datetime.combine(_dias(n), datetime.min.time()) + timedelta(hours=hora)


def _actor(db, tenant, tipo, nombre=None):
    a = ActorCadena(idtenant=tenant.idtenant, nombre=nombre or f"{tipo}-{uuid.uuid4().hex[:6]}", tipoactor=tipo)
    db.add(a)
    db.flush()
    return a


def _ubicacion(db, tenant):
    u = Ubicacion(idtenant=tenant.idtenant, nombre=f"Alm-{uuid.uuid4().hex[:6]}", tipo="almacen")
    db.add(u)
    db.flush()
    return u


def _compra(db, tenant, prov, dias_atras, estado="recibida_total", recepciones=(), ubic=None):
    """recepciones: iterable de (dias_despues_de_la_compra, estado)."""
    c = Compra(idtenant=tenant.idtenant, idproveedor=prov.idactor, numeroorden=f"OC-{uuid.uuid4().hex[:8]}",
               fechacompra=_dias(dias_atras) if dias_atras >= 0 else HOY + timedelta(days=-dias_atras),
               totalusd=Decimal("100.00"), estado=estado)
    db.add(c)
    db.flush()
    for despues, est in recepciones:
        db.add(RecepcionCompra(idcompra=c.idcompra, idubicacion=ubic.idubicacion,
                               fecharecepcion=datetime.combine(c.fechacompra, datetime.min.time())
                               + timedelta(days=despues, hours=10),
                               numerodocumento=f"REC-{uuid.uuid4().hex[:8]}", estado=est))
    db.flush()
    return c


def _envio(db, tenant, trans, salida, estimada, entrega, estado="entregado", origen=None, destino=None):
    e = Envio(idtenant=tenant.idtenant, idactororigen=origen.idactor, idactordestino=destino.idactor,
              idtransportista=trans.idactor, codigoenvio=f"ENV-{uuid.uuid4().hex[:8]}",
              fechasalida=salida, fechaestimada=estimada, fechaentrega=entrega, estado=estado)
    db.add(e)
    db.flush()
    return e


@pytest.fixture
def escenario(db_session, setup_test_data):
    """Proveedores y transportistas con comportamientos conocidos en la empresa 1."""
    t = setup_test_data["tenant1"]
    u = setup_test_data["user1"]
    db = db_session
    ub = _ubicacion(db, t)
    p = {}
    p["puntual"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Puntual")
    for d in (30, 25):
        _compra(db, t, p["puntual"], d, recepciones=[(3, "completa")], ubic=ub)
    p["limite_verde"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Limite Verde")  # 100-40*0.5 = 80
    _compra(db, t, p["limite_verde"], 30, recepciones=[(7, "parcial")], ubic=ub)
    _compra(db, t, p["limite_verde"], 28, recepciones=[(7, "completa")], ubic=ub)
    p["limite_amarillo"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Limite Amarillo")  # 100-40 = 60
    _compra(db, t, p["limite_amarillo"], 30, recepciones=[(7, "parcial")], ubic=ub)
    p["rojo"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Rojo")  # 100-40-30 = 30
    _compra(db, t, p["rojo"], 40, recepciones=[(17, "parcial")], ubic=ub)
    p["rechazos"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Rechazos")  # 100-30 = 70
    _compra(db, t, p["rechazos"], 30, recepciones=[(7, "rechazada")], ubic=ub)
    p["sin_datos"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Sin Movimiento")
    p["fechas"] = _actor(db, t, "PROVEEDOR_EEUU", "Prov Fechas Raras")
    _compra(db, t, p["fechas"], 20, recepciones=[(4, "completa"), (-3, "completa")], ubic=ub)
    _compra(db, t, p["fechas"], -5, ubic=ub)  # compra con fecha futura

    c = {}
    org, dst = _actor(db, t, "IMPORTADOR"), _actor(db, t, "TIENDA")
    mk = lambda n, *a, **k: _envio(db, t, c[n], *a, origen=org, destino=dst, **k)
    c["puntual"] = _actor(db, t, "TRANSPORTISTA_INTERNACIONAL", "Trans Puntual")
    mk("puntual", _dt(30), _dt(25), _dt(26))
    mk("puntual", _dt(20), _dt(15), _dt(15))
    c["mixto"] = _actor(db, t, "TRANSPORTISTA_INTERNACIONAL", "Trans Mixto")  # 100-25-10 = 65
    mk("mixto", _dt(30), _dt(25), _dt(25))
    mk("mixto", _dt(20), _dt(15), _dt(13))
    c["rojo"] = _actor(db, t, "TRANSPORTISTA_INTERNACIONAL", "Trans Rojo")  # 100-50-30 = 20
    mk("rojo", _dt(40), _dt(30), _dt(20))
    c["incidente"] = _actor(db, t, "TRANSPORTISTA_INTERNACIONAL", "Trans Incidente")  # 100-20 = 80
    env = mk("incidente", _dt(30), _dt(25), _dt(26))
    var, cli, unidades = _contexto(db, t, cantidad_unidades=1)
    db.add(EnvioUnidad(idenvio=env.idenvio, idunidad=unidades[0].idunidad))
    ev = EventoTrazabilidad(idtenant=t.idtenant, tipoevento="transporte_maritimo", fechahora=_dt(28),
                            idubicacion=ub.idubicacion, idusuarioresponsable=u.idusuario)
    db.add(ev)
    db.flush()
    db.add(EventoUnidad(idevento=ev.idevento, idunidad=unidades[0].idunidad))
    db.add(Alerta(idtenant=t.idtenant, idunidad=unidades[0].idunidad, idevento=ev.idevento, tipoalerta="temperatura",
                  descripcion="Temperatura fuera de rango", gravedad="alta", fechadeteccion=_dt(28)))
    c["fechas"] = _actor(db, t, "TRANSPORTISTA_INTERNACIONAL", "Trans Fechas Raras")
    mk("fechas", _dt(30), _dt(25), _dt(26))
    mk("fechas", _dt(20), _dt(15), _dt(22))  # entrega antes de la salida -> excluido
    c["sin_datos"] = _actor(db, t, "TRANSPORTISTA_INTERNACIONAL", "Trans Sin Movimiento")
    db.commit()
    return {"tenant": t, "prov": p, "carr": c, "ubic": ub, "org": org, "dst": dst}


def _items(resp):
    assert resp.status_code == 200, resp.text
    return {i["nombre"]: i for i in resp.json()["items"]}


# ------------------------------- proveedores -------------------------------
def test_proveedores_puntajes_exactos_y_semaforos(client, escenario, auth_headers):
    items = _items(client.get(f"{URL}/providers", headers=auth_headers))
    esperado = {
        "Prov Puntual": (100, "verde"), "Prov Limite Verde": (80, "verde"),
        "Prov Limite Amarillo": (60, "amarillo"), "Prov Rojo": (30, "rojo"),
        "Prov Rechazos": (70, "amarillo"), "Prov Sin Movimiento": (None, "sin_datos"),
    }
    for nombre, (puntaje, sem) in esperado.items():
        assert items[nombre]["puntaje"] == puntaje, nombre
        assert items[nombre]["semaforo"] == sem, nombre
    m = items["Prov Limite Verde"]["metricas"]
    assert m["pct_recepciones_parciales"] == 0.5 and m["dias_promedio_recepcion"] == 7.0
    assert items["Prov Rechazos"]["metricas"]["pct_compras_rechazadas"] == 1.0
    assert items["Prov Rojo"]["metricas"]["dias_promedio_recepcion"] == 17.0


def test_ranking_ordenado_por_puntaje_y_sin_datos_al_final(client, escenario, auth_headers):
    items = client.get(f"{URL}/providers", headers=auth_headers).json()["items"]
    puntajes = [i["puntaje"] for i in items]
    con_datos = [p for p in puntajes if p is not None]
    assert con_datos == sorted(con_datos, reverse=True)
    assert puntajes[len(con_datos):] == [None] * (len(puntajes) - len(con_datos))
    assert items[-1]["semaforo"] == "sin_datos"


def test_proveedor_excluye_fechas_invalidas(client, escenario, auth_headers):
    hasta = str(HOY + timedelta(days=30))
    items = _items(client.get(f"{URL}/providers", params={"hasta": hasta}, headers=auth_headers))
    p = items["Prov Fechas Raras"]
    assert p["base_calculo"] == 1               # la compra futura no cuenta como válida
    assert p["registros_excluidos"] == 2        # compra futura + recepción anterior a la compra
    assert p["puntaje"] == 100                  # solo la recepción válida (4 días) cuenta


def test_busqueda_q_y_rango(client, escenario, auth_headers):
    items = _items(client.get(f"{URL}/providers", params={"q": "rojo"}, headers=auth_headers))
    assert list(items) == ["Prov Rojo"]
    # Rango sin movimiento: todos sin_datos
    r = client.get(f"{URL}/providers", params={"desde": str(_dias(5)), "hasta": str(_dias(1))}, headers=auth_headers)
    assert all(i["semaforo"] == "sin_datos" for i in r.json()["items"])
    assert client.get(f"{URL}/providers", params={"desde": str(_dias(1)), "hasta": str(_dias(5))},
                      headers=auth_headers).status_code == 400


# ------------------------------ transportistas -----------------------------
def test_transportistas_puntajes_exactos(client, escenario, auth_headers):
    items = _items(client.get(f"{URL}/carriers", headers=auth_headers))
    esperado = {
        "Trans Puntual": (100, "verde"), "Trans Mixto": (65, "amarillo"), "Trans Rojo": (20, "rojo"),
        "Trans Incidente": (80, "verde"), "Trans Sin Movimiento": (None, "sin_datos"),
    }
    for nombre, (puntaje, sem) in esperado.items():
        assert items[nombre]["puntaje"] == puntaje, nombre
        assert items[nombre]["semaforo"] == sem, nombre
    assert items["Trans Mixto"]["metricas"]["retraso_promedio_dias"] == 2.0
    assert items["Trans Mixto"]["metricas"]["pct_entregas_a_tiempo"] == 0.5
    assert items["Trans Incidente"]["metricas"]["incidentes"] == 1


def test_transportista_excluye_entrega_anterior_a_salida(client, escenario, auth_headers):
    t = _items(client.get(f"{URL}/carriers", headers=auth_headers))["Trans Fechas Raras"]
    assert t["registros_excluidos"] == 1 and t["base_calculo"] == 1 and t["puntaje"] == 100


# ---------------------------- detalle y tendencia --------------------------
def test_detalle_con_tendencia_rellena_meses_vacios(client, escenario, auth_headers):
    prov = escenario["prov"]["puntual"]
    r = client.get(f"{URL}/providers/{prov.idactor}", headers=auth_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    meses = svc.meses_del_rango(date.fromisoformat(data["desde"]), date.fromisoformat(data["hasta"]))
    assert [p["mes"] for p in data["tendencia"]] == meses            # un punto por mes, ninguno omitido
    con_datos = {_dias(30).strftime("%Y-%m"), _dias(25).strftime("%Y-%m")}
    for p in data["tendencia"]:
        if p["mes"] in con_datos:
            assert p["puntaje"] == 100 and p["base_calculo"] >= 1
        else:
            assert p["puntaje"] is None and p["semaforo"] == "sin_datos"
    assert any(p["puntaje"] is None for p in data["tendencia"])
    assert data["puntaje"] == 100


def test_detalle_transportista_y_validaciones(client, escenario, auth_headers):
    c = escenario["carr"]["mixto"]
    r = client.get(f"{URL}/carriers/{c.idactor}", headers=auth_headers)
    assert r.status_code == 200 and r.json()["puntaje"] == 65 and r.json()["tendencia"]
    # tipo equivocado para el actor, o tipo inválido
    assert client.get(f"{URL}/providers/{c.idactor}", headers=auth_headers).status_code == 404
    assert client.get(f"{URL}/otros/{c.idactor}", headers=auth_headers).status_code == 422
    assert client.get(f"{URL}/carriers/{c.idactor}", params={"desde": "2020-01-01"},
                      headers=auth_headers).status_code == 400  # más de 36 meses


# ----------------------------- empresa y permisos --------------------------
def test_aislamiento_entre_empresas(client, db_session, setup_test_data, escenario, auth_headers):
    t2 = setup_test_data["tenant2"]
    ajeno = _actor(db_session, t2, "PROVEEDOR_EEUU", "Prov Otra Empresa")
    _compra(db_session, t2, ajeno, 10, recepciones=[(1, "completa")], ubic=_ubicacion(db_session, t2))
    db_session.commit()
    assert "Prov Otra Empresa" not in _items(client.get(f"{URL}/providers", headers=auth_headers))
    assert client.get(f"{URL}/providers/{ajeno.idactor}", headers=auth_headers).status_code == 404


@pytest.mark.parametrize("rol,esperado", [
    ("AdministradorEmpresa", 200), ("GestorOperaciones", 200), ("Auditor", 200),
    ("GestorVentasPostventa", 403), ("Consumidor", 403),
])
def test_permisos_por_rol(client, db_session, setup_test_data, rol, esperado):
    h = _headers_con_rol(client, db_session, setup_test_data["tenant1"], "empresa-test-1", rol)
    assert client.get(f"{URL}/providers", headers=h).status_code == esperado
    assert client.get(f"{URL}/carriers", headers=h).status_code == esperado


def test_requiere_autenticacion(client):
    assert client.get(f"{URL}/providers").status_code in (401, 403)


# ------------------------------- rendimiento -------------------------------
def _contar_consultas(client, headers):
    n = {"v": 0}

    def contar(*_a, **_k):
        n["v"] += 1

    event.listen(engine, "before_cursor_execute", contar)
    try:
        assert client.get(f"{URL}/providers", headers=headers).status_code == 200
        assert client.get(f"{URL}/carriers", headers=headers).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", contar)
    return n["v"]


def test_lista_sin_n_mas_1(client, db_session, setup_test_data, escenario, auth_headers):
    antes = _contar_consultas(client, auth_headers)
    t = setup_test_data["tenant1"]
    ub = _ubicacion(db_session, t)
    for i in range(8):
        p = _actor(db_session, t, "PROVEEDOR_EEUU")
        _compra(db_session, t, p, 10 + i, recepciones=[(2, "completa")], ubic=ub)
        _actor(db_session, t, "TRANSPORTISTA_INTERNACIONAL")
    db_session.commit()
    despues = _contar_consultas(client, auth_headers)
    assert despues == antes, f"consultas dependen de la cantidad de actores ({antes} -> {despues})"


# ------------------------------ funciones puras ----------------------------
def test_formulas_puras_acotan_0_100():
    peor = {"compras": 1, "pct_recepciones_parciales": 1, "pct_compras_rechazadas": 1, "dias_promedio_recepcion": 99}
    assert svc.puntaje_proveedor(peor) == 0
    assert svc.puntaje_proveedor({**peor, "compras": 0}) is None
    assert svc.puntaje_transportista({"envios": 1, "pct_entregas_a_tiempo": 0, "retraso_promedio_dias": 99,
                                      "incidentes_por_envio": 9}) == 0
    assert svc.semaforo(79) == "amarillo" and svc.semaforo(59) == "rojo" and svc.semaforo(None) == "sin_datos"
