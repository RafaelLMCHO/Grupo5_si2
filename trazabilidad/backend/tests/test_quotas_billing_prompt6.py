"""Pruebas de Prompt 6: coherencia de facturación, cuotas, vencimientos y bloqueo en backend."""
from datetime import timedelta
from decimal import Decimal
import uuid

from sqlalchemy import select

from app.controllers.shared import get_bolivia_now
from app.models.cu001_tenants.tenant import Tenant
from app.packages.p8_suscripciones.models.cu036_planes.subscription_models import Plan, Suscripcion
from app.packages.p8_suscripciones.models.cu039_facturacion.factura import Cobro, Factura


def _crear_sub(db_session, tenant: Tenant, *, codigo="trial", dias=14, lim_u=3, lim_un=20, lim_r=50, precio="0.00"):
    suf = uuid.uuid4().hex[:6]
    plan = Plan(
        codigo=f"{codigo}-{suf}",
        nombre=f"Plan {codigo} {suf}",
        preciomensual=Decimal(precio),
        precioanual=Decimal(precio) * 10,
        moneda="USD",
        limiteusuarios=lim_u,
        limiteunidades=lim_un,
        limitereportesmes=lim_r,
        limitealmacenamientomb=100,
        diastrial=14 if dias > 0 else 0,
        activo=True,
    )
    db_session.add(plan)
    db_session.flush()
    ahora = get_bolivia_now()
    sub = Suscripcion(
        idtenant=tenant.idtenant,
        idplan=plan.idplan,
        estado="trial" if codigo == "trial" else "activa",
        fechainicio=ahora - timedelta(days=2),
        fechafin=ahora + timedelta(days=dias),
        renovacionautomatica=False,
    )
    db_session.add(sub)
    db_session.commit()
    return plan, sub


def test_cuota_trial_bloquea_cuarto_usuario(client, db_session, setup_test_data, auth_headers):
    """Crear el 4o usuario activo en Trial (cuota 3) falla con HTTP 429."""
    t1 = setup_test_data["tenant1"]
    _crear_sub(db_session, t1, codigo="trial", dias=14, lim_u=3, lim_un=20, lim_r=50, precio="0.00")

    # tenant1 ya tiene 1 usuario activo (user1); agregamos 2 mas hasta llegar a 3
    for i in range(2):
        r = client.post(
            "/api/v1/users",
            json={
                "nombrecompleto": f"Operador {i}",
                "email": f"op_quota_{i}_{uuid.uuid4().hex[:5]}@test.com",
                "contrasena": "ClaveFuerte@123",
                "activo": True,
            },
            headers=auth_headers,
        )
        assert r.status_code == 201, r.text

    # Cuotas reporta exactamente 3 usuarios activos / 3 permitidos (excedido=True)
    q = client.get("/api/v1/quotas", headers=auth_headers)
    assert q.status_code == 200, q.text
    lim = q.json()["limites"]["usuariosactivos"]
    assert lim["usado"] == 3
    assert lim["permitido"] == 3
    assert lim["excedido"] is True

    # El 4o usuario activo debe bloquearse con 429
    cuarto = client.post(
        "/api/v1/users",
        json={
            "nombrecompleto": "Cuarto Usuario",
            "email": f"cuarto_{uuid.uuid4().hex[:5]}@test.com",
            "contrasena": "ClaveFuerte@123",
            "activo": True,
        },
        headers=auth_headers,
    )
    assert cuarto.status_code == 429, cuarto.text
    assert "Cuota excedida" in cuarto.json()["detail"]


def test_suscripcion_expirada_pasa_a_vencida_al_leer(client, db_session, setup_test_data, auth_headers):
    """Ninguna suscripcion con fechafin pasada sigue figura como activa al leerse."""
    t2 = setup_test_data["tenant2"]
    # Eliminar subs previas del tenant2 dentro de la transaccion de test
    for old in db_session.execute(select(Suscripcion).where(Suscripcion.idtenant == t2.idtenant)).scalars().all():
        db_session.delete(old)
    db_session.flush()

    _, sub = _crear_sub(db_session, t2, codigo="basico", dias=-3, lim_u=5, lim_un=100, lim_r=200, precio="49.00")

    res_list = client.get(f"/api/v1/suscripciones?idtenant={t2.idtenant}", headers=auth_headers)
    assert res_list.status_code == 200, res_list.text
    items = [s for s in res_list.json()["items"] if s["idsuscripcion"] == sub.idsuscripcion]
    assert len(items) == 1
    assert items[0]["estado"] == "vencida"
    assert items[0]["diasrestantes"] == 0

    res_actual = client.get(f"/api/v1/suscripciones/tenant/{t2.idtenant}/actual", headers=auth_headers)
    assert res_actual.status_code == 200, res_actual.text
    assert res_actual.json()["idsuscripcion"] == sub.idsuscripcion
    assert res_actual.json()["estado"] == "vencida"


def test_facturacion_y_analitica_misma_fuente(client, db_session, setup_test_data, auth_headers):
    """Facturas pagadas en /invoices, /billing/history y /reports/analytics coinciden exactamente."""
    t1 = setup_test_data["tenant1"]
    _, sub = _crear_sub(db_session, t1, codigo="pro", dias=30, lim_u=20, lim_un=1000, lim_r=1000, precio="149.00")

    ahora = get_bolivia_now()
    for idx in range(3):
        fac = Factura(
            idtenant=t1.idtenant,
            idsuscripcion=sub.idsuscripcion,
            numero=f"FAC-P6-{idx}-{uuid.uuid4().hex[:5]}",
            fechaemision=ahora - timedelta(days=idx + 1),
            fechavencimiento=ahora + timedelta(days=25),
            monto=Decimal("149.00"),
            moneda="USD",
            estado="pagada",
        )
        db_session.add(fac)
        db_session.flush()
        db_session.add(
            Cobro(
                idfactura=fac.idfactura,
                fechacobro=ahora,
                monto=Decimal("149.00"),
                metodopago="transferencia",
                referencia=f"TRX-P6-{idx}",
                estado="completado",
            )
        )
    db_session.commit()

    inv = client.get(f"/api/v1/invoices?idtenant={t1.idtenant}", headers=auth_headers)
    hist = client.get(f"/api/v1/billing/history?idtenant={t1.idtenant}", headers=auth_headers)
    ana = client.get(f"/api/v1/reports/analytics?meses=12&idtenant={t1.idtenant}", headers=auth_headers)

    assert inv.status_code == 200
    assert hist.status_code == 200
    assert ana.status_code == 200

    assert inv.json()["total"] == 3
    assert hist.json()["facturas"] == 3
    assert ana.json()["facturacion"]["facturas"] == 3
    assert Decimal(str(hist.json()["totalfacturado"])) == Decimal("447.00")
    assert Decimal(str(ana.json()["facturacion"]["facturado"])) == Decimal("447.00")


def test_enterprise_ilimitado(client, db_session, setup_test_data, auth_headers):
    """Plan Enterprise devuelve limites nulos (ilimitado) sin exceder."""
    t1 = setup_test_data["tenant1"]
    _crear_sub(db_session, t1, codigo="enterprise", dias=365, lim_u=None, lim_un=None, lim_r=None, precio="399.00")

    q = client.get("/api/v1/quotas", headers=auth_headers)
    assert q.status_code == 200
    limites = q.json()["limites"]
    for key in ("usuariosactivos", "unidadesregistradas", "reportesgenerados"):
        assert limites[key]["permitido"] is None
        assert limites[key]["disponible"] is None
        assert limites[key]["excedido"] is False
