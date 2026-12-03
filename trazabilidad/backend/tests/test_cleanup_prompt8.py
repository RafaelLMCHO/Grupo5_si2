"""Pruebas de Prompt 8: recepciones parciales automaticas e IMEIs Luhn validos."""
from datetime import date
from decimal import Decimal
import uuid

from app.models import ActorCadena, Categoria, Compra, CompraDetalle, Producto, Ubicacion, VarianteProducto
from seed_date_utils import generar_par_imei, imei_valido


def test_imei_luhn_valido_y_distintos():
    for s in ("HSALE-02-202611-P06-V", "DNP7166001", "UNIT-99"):
        imei1, imei2 = generar_par_imei(s)
        assert imei1 != imei2
        assert imei_valido(imei1)
        assert imei_valido(imei2)


def test_recepcion_incompleta_se_marca_parcial(client, db_session, setup_test_data, auth_headers):
    """Si recibido < esperado y el cliente envia estado='completa', el backend guarda 'parcial'."""
    t1 = setup_test_data["tenant1"]
    suf = uuid.uuid4().hex[:6]

    cat = Categoria(nombrecategoria=f"Cat-{suf}", descripcion="test")
    db_session.add(cat)
    db_session.flush()
    prod = Producto(idcategoria=cat.idcategoria, nombre=f"iPhone Test {suf}", modelo="A3296")
    db_session.add(prod)
    db_session.flush()
    var = VarianteProducto(idproducto=prod.idproducto, sku=f"SKU-{suf}", preciousd=Decimal("999.00"))
    db_session.add(var)
    prov = ActorCadena(idtenant=t1.idtenant, nombre=f"Prov {suf}", nit=f"NIT-{suf}", tipoactor="DISTRIBUIDOR")
    ubic = Ubicacion(idtenant=t1.idtenant, nombre=f"Almacen {suf}", tipo="almacen", ciudad="SCZ", pais="Bolivia")
    db_session.add_all([prov, ubic])
    db_session.flush()

    compra = Compra(
        idtenant=t1.idtenant,
        idproveedor=prov.idactor,
        numeroorden=f"OC-P8-{suf}",
        fechacompra=date.today(),
        totalusd=Decimal("5000.00"),
        estado="enviada",
    )
    db_session.add(compra)
    db_session.flush()
    db_session.add(CompraDetalle(
        idcompra=compra.idcompra,
        idvariante=var.idvariante,
        cantidad=5,
        costounitariousd=Decimal("1000.00"),
        subtotalusd=Decimal("5000.00"),
    ))
    db_session.commit()

    resp = client.post(
        "/api/v1/receptions",
        json={
            "idcompra": compra.idcompra,
            "idubicacion": ubic.idubicacion,
            "numerodocumento": f"REC-P8-{suf}",
            "estado": "completa",
            "detalles": [{"idvariante": var.idvariante, "cantidadesperada": 5, "cantidadrecibida": 3}],
        },
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["recepcion"]["estado"] == "parcial"
    db_session.refresh(compra)
    assert compra.estado == "recibida_parcial"
