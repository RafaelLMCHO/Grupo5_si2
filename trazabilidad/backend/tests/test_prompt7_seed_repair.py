"""Pruebas del saneamiento del Prompt 7 (fechas, orden e IMEI)."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
import uuid

from sqlalchemy import select

from app.controllers.shared import get_bolivia_now
from app.models.cu001_tenants.tenant import Tenant
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu009_categorias.category import Categoria
from app.models.cu010_ordenes_compra.purchase import Compra
from app.models.cu012_recepciones.reception import RecepcionCompra
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu014_ubicaciones.location import Ubicacion
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu016_codigos_qr.qr_code import CodigoQR
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from seed_date_utils import generar_par_imei, imei_valido
from seed_fix_prompt7 import (
    _sanear_imeis,
    _sanear_recepciones,
    _sanear_unidad_generica,
)


def _sufijo() -> str:
    return uuid.uuid4().hex[:10]


def _crear_contexto(db):
    sufijo = _sufijo()
    tenant = Tenant(
        nombre=f"Empresa P7 {sufijo}",
        razonsocial=f"Empresa P7 {sufijo} S.A.",
        nit=f"P7-{sufijo}",
        email=f"p7-{sufijo}@test.com",
        activo=True,
    )
    categoria = Categoria(nombrecategoria=f"Smartphones {sufijo}")
    db.add_all([tenant, categoria])
    db.flush()
    producto = Producto(
        idcategoria=categoria.idcategoria,
        nombre=f"iPhone {sufijo}",
        modelo="P7",
        paisorigen="Estados Unidos",
        activo=True,
    )
    db.add(producto)
    db.flush()
    variante = VarianteProducto(
        idproducto=producto.idproducto,
        capacidad="128 GB",
        color="Negro",
        sku=f"SKU-P7-{sufijo}",
        preciousd=Decimal("900.00"),
    )
    db.add(variante)
    db.flush()
    return tenant, variante


def _crear_unidad(db, tenant: Tenant, variante: VarianteProducto, ingreso) -> UnidadProducto:
    imei1, imei2 = generar_par_imei(_sufijo())
    unidad = UnidadProducto(
        idtenant=tenant.idtenant,
        idvariante=variante.idvariante,
        numeroserie=f"GEN-{_sufijo()}",
        imei1=imei1,
        imei2=imei2,
        estado="disponible",
        fechaingreso=ingreso,
    )
    db.add(unidad)
    db.flush()
    return unidad


def test_sanear_unidad_ubica_qr_despues_del_ingreso(db_session):
    tenant, variante = _crear_contexto(db_session)
    ahora = get_bolivia_now()
    ingreso = ahora - timedelta(days=3)
    unidad = _crear_unidad(db_session, tenant, variante, ingreso)
    qr = CodigoQR(
        idunidad=unidad.idunidad,
        tokenpublico=f"token-{_sufijo()}",
        fechageneracion=ingreso - timedelta(days=1),
        activo=True,
    )
    db_session.add(qr)
    db_session.flush()

    resumen = defaultdict(int)
    _sanear_unidad_generica(db_session, unidad, ahora, resumen)

    assert db_session.get(CodigoQR, qr.idcodigoqr).fechageneracion > unidad.fechaingreso
    assert db_session.get(CodigoQR, qr.idcodigoqr).fechageneracion <= ahora
    assert resumen["qrs_reubicados"] == 1


def test_sanear_unidad_mueve_venta_despues_del_ingreso(db_session):
    tenant, variante = _crear_contexto(db_session)
    ahora = get_bolivia_now()
    ingreso = ahora - timedelta(hours=2)
    unidad = _crear_unidad(db_session, tenant, variante, ingreso)
    cliente = ActorCadena(
        idtenant=tenant.idtenant, nombre="Cliente P7", tipoactor="CONSUMIDOR"
    )
    db_session.add(cliente)
    db_session.flush()
    venta = Venta(
        idtenant=tenant.idtenant,
        idcliente=cliente.idactor,
        fechaventa=ingreso - timedelta(days=1),
        total=Decimal("900.00"),
        estado="entregada",
    )
    db_session.add(venta)
    db_session.flush()
    detalle = VentaDetalle(
        idventa=venta.idventa,
        idvariante=variante.idvariante,
        cantidad=1,
        preciounitario=Decimal("900.00"),
        subtotal=Decimal("900.00"),
    )
    db_session.add(detalle)
    db_session.flush()
    db_session.add(VentaUnidad(idventadetalle=detalle.idventadetalle, idunidad=unidad.idunidad))
    db_session.flush()

    resumen = defaultdict(int)
    _sanear_unidad_generica(db_session, unidad, ahora, resumen)

    venta = db_session.get(Venta, venta.idventa)
    unidad = db_session.get(UnidadProducto, unidad.idunidad)
    assert venta.fechaventa > unidad.fechaingreso
    assert venta.fechaventa <= ahora
    assert unidad.fechaventa == venta.fechaventa


def test_sanear_recepciones_deja_recepcion_despues_de_compra(db_session):
    tenant, variante = _crear_contexto(db_session)
    sufijo = _sufijo()
    proveedor = ActorCadena(
        idtenant=tenant.idtenant, nombre="Proveedor P7", tipoactor="PROVEEDOR_EEUU"
    )
    ubicacion = Ubicacion(
        idtenant=tenant.idtenant,
        nombre=f"Almacén P7 {sufijo}",
        ciudad="Santa Cruz",
        pais="Bolivia",
        tipo="almacen",
    )
    db_session.add_all([proveedor, ubicacion])
    db_session.flush()
    ahora = get_bolivia_now()
    compra = Compra(
        idtenant=tenant.idtenant,
        idproveedor=proveedor.idactor,
        numeroorden=f"OC-P7-{sufijo}",
        fechacompra=ahora.date(),
        totalusd=Decimal("900.00"),
        estado="recibida_total",
    )
    db_session.add(compra)
    db_session.flush()
    recepcion = RecepcionCompra(
        idcompra=compra.idcompra,
        idubicacion=ubicacion.idubicacion,
        fecharecepcion=ahora.replace(hour=0, minute=0, second=0, microsecond=0),
        numerodocumento=f"REC-P7-{sufijo}",
        estado="completa",
    )
    db_session.add(recepcion)
    db_session.flush()

    resumen = defaultdict(int)
    _sanear_recepciones(db_session, ahora, resumen)

    assert db_session.get(RecepcionCompra, recepcion.idrecepcion).fecharecepcion > ahora.replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    assert resumen["recepciones_reubicadas"] == 1


def test_sanear_imeis_corrige_luhn_y_duplicados(db_session):
    tenant, variante = _crear_contexto(db_session)
    ahora = get_bolivia_now()
    imei1, imei2 = generar_par_imei("duplicado-p7")
    primera = _crear_unidad(db_session, tenant, variante, ahora - timedelta(days=2))
    segunda = _crear_unidad(db_session, tenant, variante, ahora - timedelta(days=2))
    primera.imei1, primera.imei2 = imei1, imei2
    segunda.imei1, segunda.imei2 = imei1, imei2
    db_session.flush()

    resumen = defaultdict(int)
    _sanear_imeis(db_session, [primera, segunda], resumen)

    assert imei_valido(primera.imei1) and imei_valido(primera.imei2)
    assert imei_valido(segunda.imei1) and imei_valido(segunda.imei2)
    assert primera.imei1 != primera.imei2
    assert segunda.imei1 != segunda.imei2
    assert {primera.imei1, primera.imei2}.isdisjoint({segunda.imei1, segunda.imei2})
    assert resumen["imeis_corregidos"] == 1
