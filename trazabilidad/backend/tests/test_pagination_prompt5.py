"""Pruebas de paginación real (Prompt 5) y compatibilidad retroactiva."""

import time
import uuid as uuid_lib
from datetime import date
from decimal import Decimal

from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu009_categorias.category import Categoria
from app.models.cu010_ordenes_compra.purchase import Compra
from app.models.cu012_recepciones.reception import RecepcionCompra
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu014_ubicaciones.location import Ubicacion
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu019_envios_logisticos.shipment import Envio
from app.models.cu032_documentos_unidad.documento_unidad import DocumentoUnidad


def test_prompt5_paginacion_y_compatibilidad(client, db_session, auth_headers, setup_test_data):
    t1 = setup_test_data["tenant1"]
    suffix = int(time.time() * 1000)

    cat = Categoria(nombrecategoria=f"Cat Pag {suffix}")
    db_session.add(cat)
    db_session.flush()

    prod = Producto(idcategoria=cat.idcategoria, nombre=f"iPhone Pag {suffix}", modelo="16", paisorigen="EEUU")
    db_session.add(prod)
    db_session.flush()

    var = VarianteProducto(idproducto=prod.idproducto, sku=f"SKU-PAG-{suffix}", color="Negro", capacidad="256GB")
    db_session.add(var)
    db_session.flush()

    actor1 = ActorCadena(idtenant=t1.idtenant, nombre=f"Prov {suffix}", tipoactor="PROVEEDOR_EEUU")
    actor2 = ActorCadena(idtenant=t1.idtenant, nombre=f"Dest {suffix}", tipoactor="TIENDA")
    ub = Ubicacion(idtenant=t1.idtenant, nombre=f"Alm {suffix}", tipo="almacen")
    db_session.add_all([actor1, actor2, ub])
    db_session.flush()

    u1 = UnidadProducto(
        idtenant=t1.idtenant, idvariante=var.idvariante, numeroserie=f"SN-PAG-1-{suffix}",
        uuidpublico=str(uuid_lib.uuid4()), estado="disponible",
    )
    u2 = UnidadProducto(
        idtenant=t1.idtenant, idvariante=var.idvariante, numeroserie=f"SN-PAG-2-{suffix}",
        uuidpublico=str(uuid_lib.uuid4()), estado="disponible",
    )
    db_session.add_all([u1, u2])
    db_session.flush()

    doc1 = DocumentoUnidad(
        idunidad=u1.idunidad, nombre="Doc 1", urlarchivo="https://example.com/1.pdf",
        hasharchivo="a" * 64, fechaemision=date(2026, 11, 1), tipodocumento="factura_compra",
    )
    doc2 = DocumentoUnidad(
        idunidad=u2.idunidad, nombre="Doc 2", urlarchivo="https://example.com/2.pdf",
        hasharchivo="b" * 64, fechaemision=date(2026, 11, 2), tipodocumento="factura_compra",
    )
    db_session.add_all([doc1, doc2])

    compra = Compra(
        idtenant=t1.idtenant, idproveedor=actor1.idactor, numeroorden=f"OC-PAG-{suffix}",
        fechacompra=date(2026, 11, 1), totalusd=Decimal("1000.00"), estado="enviada",
    )
    db_session.add(compra)
    db_session.flush()

    rec1 = RecepcionCompra(idcompra=compra.idcompra, idubicacion=ub.idubicacion, numerodocumento=f"REC1-{suffix}", estado="completa")
    rec2 = RecepcionCompra(idcompra=compra.idcompra, idubicacion=ub.idubicacion, numerodocumento=f"REC2-{suffix}", estado="parcial")
    db_session.add_all([rec1, rec2])

    env1 = Envio(
        idtenant=t1.idtenant, idactororigen=actor1.idactor, idactordestino=actor2.idactor,
        codigoenvio=f"ENV1-{suffix}", estado="preparacion",
    )
    env2 = Envio(
        idtenant=t1.idtenant, idactororigen=actor1.idactor, idactordestino=actor2.idactor,
        codigoenvio=f"ENV2-{suffix}", estado="en_transito",
    )
    db_session.add_all([env1, env2])
    db_session.commit()

    # 1. /units con paginacion y filtro puntual por idunidad
    r_units = client.get("/api/v1/units?skip=0&limit=1", headers=auth_headers)
    assert r_units.status_code == 200
    assert r_units.json()["total"] == 2
    assert len(r_units.json()["items"]) == 1

    r_unit_id = client.get(f"/api/v1/units?idunidad={u2.idunidad}", headers=auth_headers)
    assert r_unit_id.status_code == 200
    assert r_unit_id.json()["total"] == 1
    assert r_unit_id.json()["items"][0]["numeroserie"] == u2.numeroserie

    # 2. /documents con total real y numeroserie poblado
    r_docs = client.get("/api/v1/documents?skip=0&limit=1", headers=auth_headers)
    assert r_docs.status_code == 200
    assert r_docs.json()["total"] == 2
    assert len(r_docs.json()["items"]) == 1
    assert r_docs.json()["items"][0]["numeroserie"] is not None

    # 3. /qr/units: compatibilidad movil (lista + X-Total-Count) y modo paginated=true
    r_qr_mob = client.get("/api/v1/qr/units?skip=0&limit=1", headers=auth_headers)
    assert r_qr_mob.status_code == 200
    assert isinstance(r_qr_mob.json(), list)
    assert len(r_qr_mob.json()) == 1
    assert r_qr_mob.headers.get("X-Total-Count") == "2"

    r_qr_web = client.get("/api/v1/qr/units?skip=0&limit=1&paginated=true", headers=auth_headers)
    assert r_qr_web.status_code == 200
    assert r_qr_web.json()["total"] == 2
    assert len(r_qr_web.json()["items"]) == 1

    # 4. /receptions: compatibilidad movil (lista + X-Total-Count) y modo paginated=true
    r_rec_mob = client.get("/api/v1/receptions?skip=0&limit=1", headers=auth_headers)
    assert r_rec_mob.status_code == 200
    assert isinstance(r_rec_mob.json(), list)
    assert len(r_rec_mob.json()) == 1
    assert r_rec_mob.headers.get("X-Total-Count") == "2"

    r_rec_web = client.get("/api/v1/receptions?skip=0&limit=1&paginated=true", headers=auth_headers)
    assert r_rec_web.status_code == 200
    assert r_rec_web.json()["total"] == 2
    assert len(r_rec_web.json()["items"]) == 1

    # 5. /shipments: compatibilidad movil (lista + X-Total-Count) y modo paginated=true
    r_shp_mob = client.get("/api/v1/shipments?skip=0&limit=1", headers=auth_headers)
    assert r_shp_mob.status_code == 200
    assert isinstance(r_shp_mob.json(), list)
    assert len(r_shp_mob.json()) == 1
    assert r_shp_mob.headers.get("X-Total-Count") == "2"

    r_shp_web = client.get("/api/v1/shipments?skip=0&limit=1&paginated=true", headers=auth_headers)
    assert r_shp_web.status_code == 200
    assert r_shp_web.json()["total"] == 2
    assert len(r_shp_web.json()["items"]) == 1
