"""Pruebas del Prompt 8: limpieza de datos test y coherencia operativa."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
import uuid

from sqlalchemy import func, select

from app.controllers.shared import get_bolivia_now
from app.models.cu001_tenants.tenant import Tenant
from app.models.cu002_usuarios.user import User
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu007_certificaciones.certification import Certificacion, ProductoCertificacion
from app.models.cu008_catalogo_empresa.tenant_catalog import CatalogoTenant
from app.models.cu009_categorias.category import Categoria
from app.models.cu010_ordenes_compra.purchase import Compra, CompraDetalle
from app.models.cu012_recepciones.reception import RecepcionCompra, RecepcionDetalle
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu014_ubicaciones.location import Ubicacion
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import (
    EventoTrazabilidad,
)
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu027_pagos.pago import Pago
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import (
    RegistroBlockchain,
)
from seed_cleanup_prompt8 import (
    _asegurar_anclajes,
    _asegurar_compras_pendientes,
    _asegurar_recepcion_parcial,
    _limpiar_categorias,
    _limpiar_certificaciones,
    _limpiar_productos_test,
    _sincronizar_recepciones,
    _sincronizar_ventas_y_pagos,
)


def _sufijo() -> str:
    return uuid.uuid4().hex[:10]


def _crear_tenant(db) -> Tenant:
    sufijo = _sufijo()
    tenant = Tenant(
        nombre=f"Empresa Prompt8 {sufijo}",
        razonsocial=f"Empresa Prompt8 {sufijo} S.A.",
        nit=f"P8-{sufijo}",
        email=f"prompt8-{sufijo}@test.com",
        activo=True,
    )
    db.add(tenant)
    db.flush()
    return tenant


def _crear_catalogo(db, tenant: Tenant, nombre: str = "iPhone Prompt8"):
    categoria = Categoria(nombrecategoria=f"Smartphones {_sufijo()}")
    db.add(categoria)
    db.flush()
    producto = Producto(
        idcategoria=categoria.idcategoria,
        nombre=nombre,
        modelo="P8",
        paisorigen="Estados Unidos",
        activo=True,
    )
    db.add(producto)
    db.flush()
    variante = VarianteProducto(
        idproducto=producto.idproducto,
        capacidad="128 GB",
        color="Negro",
        sku=f"SKU-P8-{_sufijo()}",
        preciousd=Decimal("900.00"),
    )
    db.add(variante)
    db.flush()
    return categoria, producto, variante


def _crear_ubicacion(db, tenant: Tenant, nombre: str = "Almacén P8") -> Ubicacion:
    ubicacion = Ubicacion(
        idtenant=tenant.idtenant,
        nombre=f"{nombre} {_sufijo()}",
        ciudad="Santa Cruz",
        pais="Bolivia",
        tipo="almacen",
    )
    db.add(ubicacion)
    db.flush()
    return ubicacion


def test_limpieza_unifica_categorias_y_borra_datos_test(db_session):
    resumen = defaultdict(int)
    base = Categoria(nombrecategoria="Accesorios")
    duplicada = Categoria(nombrecategoria="Accesorios Oficiales")
    categoria_test = Categoria(nombrecategoria=f"Categoría Test {_sufijo()}")
    db_session.add_all([base, duplicada, categoria_test])
    db_session.flush()

    producto_dup = Producto(
        idcategoria=duplicada.idcategoria,
        nombre="Funda Oficial",
        activo=True,
    )
    producto_test = Producto(
        idcategoria=categoria_test.idcategoria,
        nombre=f"Producto Tenant {_sufijo()}",
        activo=True,
    )
    db_session.add_all([producto_dup, producto_test])
    db_session.flush()
    variante_test = VarianteProducto(
        idproducto=producto_test.idproducto,
        sku=f"SKU-TEST-{_sufijo()}",
        preciousd=Decimal("10.00"),
    )
    db_session.add(variante_test)
    db_session.flush()

    _limpiar_categorias(db_session, resumen, [base, duplicada, categoria_test])
    _limpiar_productos_test(db_session, resumen, [producto_test])

    assert db_session.get(Producto, producto_dup.idproducto).idcategoria == base.idcategoria
    assert db_session.get(Producto, producto_test.idproducto) is None
    assert db_session.get(Categoria, duplicada.idcategoria) is None
    assert db_session.get(Categoria, categoria_test.idcategoria) is None
    assert resumen["categorias_duplicadas_eliminadas"] == 1
    assert resumen["categorias_test_eliminadas"] == 1


def test_producto_test_con_compra_se_archiva(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    proveedor = ActorCadena(
        idtenant=tenant.idtenant,
        nombre="Proveedor P8",
        tipoactor="PROVEEDOR_EEUU",
    )
    db_session.add(proveedor)
    _categoria, producto, variante = _crear_catalogo(db_session, tenant)
    producto.nombre = f"Producto Tenant {_sufijo()}"
    db_session.flush()
    compra = Compra(
        idtenant=tenant.idtenant,
        idproveedor=proveedor.idactor,
        numeroorden=f"OC-P8-{_sufijo()}",
        fechacompra=date.today() - timedelta(days=5),
        totalusd=Decimal("900.00"),
        estado="recibida_total",
    )
    db_session.add(compra)
    db_session.flush()
    db_session.add(CompraDetalle(
        idcompra=compra.idcompra,
        idvariante=variante.idvariante,
        cantidad=1,
        costounitariousd=Decimal("540.00"),
        subtotalusd=Decimal("540.00"),
    ))
    db_session.flush()

    _limpiar_productos_test(db_session, resumen, [producto])

    assert db_session.get(Producto, producto.idproducto).activo is False
    assert resumen["productos_test_archivados"] == 1
    assert db_session.get(VarianteProducto, variante.idvariante) is not None


def test_certificacion_test_se_elimina(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    _categoria, producto, _variante = _crear_catalogo(db_session, tenant)
    certificacion = Certificacion(
        nombre=f"ISO-{_sufijo()}",
        entidademisora="Test",
    )
    db_session.add(certificacion)
    db_session.flush()
    db_session.add(ProductoCertificacion(
        idproducto=producto.idproducto,
        idcertificacion=certificacion.idcertificacion,
        fechaobtencion=date.today(),
    ))
    db_session.flush()

    _limpiar_certificaciones(db_session, resumen, [certificacion])

    assert db_session.get(Certificacion, certificacion.idcertificacion) is None
    assert db_session.execute(
        select(func.count()).select_from(ProductoCertificacion).where(
            ProductoCertificacion.idcertificacion == certificacion.idcertificacion
        )
    ).scalar() == 0


def test_recepcion_parcial_sincroniza_compra(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    proveedor = ActorCadena(idtenant=tenant.idtenant, nombre="Prov", tipoactor="PROVEEDOR_EEUU")
    db_session.add(proveedor)
    _categoria, _producto, variante = _crear_catalogo(db_session, tenant)
    ubicacion = _crear_ubicacion(db_session, tenant)
    db_session.flush()

    compra = Compra(
        idtenant=tenant.idtenant,
        idproveedor=proveedor.idactor,
        numeroorden=f"OC-REC-{_sufijo()}",
        fechacompra=date.today() - timedelta(days=10),
        totalusd=Decimal("900.00"),
        estado="recibida_total",
    )
    db_session.add(compra)
    db_session.flush()
    db_session.add(CompraDetalle(
        idcompra=compra.idcompra,
        idvariante=variante.idvariante,
        cantidad=4,
        costounitariousd=Decimal("540.00"),
        subtotalusd=Decimal("2160.00"),
    ))
    recepcion = RecepcionCompra(
        idcompra=compra.idcompra,
        idubicacion=ubicacion.idubicacion,
        fecharecepcion=get_bolivia_now() - timedelta(days=8),
        numerodocumento=f"REC-P8-{_sufijo()}",
        estado="completa",
    )
    db_session.add(recepcion)
    db_session.flush()
    db_session.add(RecepcionDetalle(
        idrecepcion=recepcion.idrecepcion,
        idvariante=variante.idvariante,
        cantidadesperada=4,
        cantidadrecibida=3,
    ))
    db_session.flush()

    _sincronizar_recepciones(db_session, resumen, [recepcion])

    assert db_session.get(RecepcionCompra, recepcion.idrecepcion).estado == "parcial"
    assert db_session.get(Compra, compra.idcompra).estado == "recibida_parcial"
    assert resumen["recepciones_estado_corregido"] == 1


def test_asegurar_recepcion_parcial_reduce_una_unidad(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    proveedor = ActorCadena(idtenant=tenant.idtenant, nombre="Prov 2", tipoactor="PROVEEDOR_EEUU")
    ubicacion = _crear_ubicacion(db_session, tenant)
    _categoria, _producto, variante = _crear_catalogo(db_session, tenant)
    db_session.add(proveedor)
    db_session.flush()

    compra = Compra(
        idtenant=tenant.idtenant,
        idproveedor=proveedor.idactor,
        numeroorden=f"OC-PARC-{_sufijo()}",
        fechacompra=date.today() - timedelta(days=10),
        totalusd=Decimal("900.00"),
        estado="recibida_total",
    )
    db_session.add(compra)
    db_session.flush()
    recepcion = RecepcionCompra(
        idcompra=compra.idcompra,
        idubicacion=ubicacion.idubicacion,
        fecharecepcion=get_bolivia_now() - timedelta(days=8),
        numerodocumento=f"REC-PARC-{_sufijo()}",
        estado="completa",
    )
    db_session.add(recepcion)
    db_session.flush()
    detalle = RecepcionDetalle(
        idrecepcion=recepcion.idrecepcion,
        idvariante=variante.idvariante,
        cantidadesperada=4,
        cantidadrecibida=4,
    )
    db_session.add(detalle)
    db_session.flush()

    _asegurar_recepcion_parcial(db_session, resumen, [tenant])

    assert db_session.get(RecepcionCompra, recepcion.idrecepcion).estado == "parcial"
    assert db_session.get(Compra, compra.idcompra).estado == "recibida_parcial"
    assert db_session.get(RecepcionDetalle, detalle.idrecepciondetalle).cantidadrecibida == 3
    assert resumen["recepciones_parciales_creadas"] == 1


def test_venta_y_pago_quedan_coherentes(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    cliente = ActorCadena(idtenant=tenant.idtenant, nombre="Cliente", tipoactor="CONSUMIDOR")
    db_session.add(cliente)
    _categoria, _producto, variante = _crear_catalogo(db_session, tenant)
    db_session.flush()
    ahora = get_bolivia_now()

    venta = Venta(
        idtenant=tenant.idtenant,
        idcliente=cliente.idactor,
        fechaventa=ahora - timedelta(days=1),
        total=Decimal("100.00"),
        estado="entregada",
    )
    db_session.add(venta)
    db_session.flush()
    db_session.add(VentaDetalle(
        idventa=venta.idventa,
        idvariante=variante.idvariante,
        cantidad=2,
        preciounitario=Decimal("40.00"),
        subtotal=Decimal("80.00"),
    ))
    db_session.add(Pago(
        idventa=venta.idventa,
        metodopago="efectivo",
        monto=Decimal("100.00"),
        fechapago=ahora,
        estado="completado",
    ))
    db_session.add(Pago(
        idventa=venta.idventa,
        metodopago="transferencia",
        monto=Decimal("100.00"),
        fechapago=ahora,
        estado="completado",
    ))
    db_session.flush()

    _sincronizar_ventas_y_pagos(db_session, ahora, resumen, [venta])

    venta = db_session.get(Venta, venta.idventa)
    assert venta.total == Decimal("80.00")
    detalle = db_session.execute(
        select(VentaDetalle).where(VentaDetalle.idventa == venta.idventa)
    ).scalar_one()
    assert detalle.subtotal == Decimal("80.00")
    pagos = db_session.execute(
        select(Pago).where(Pago.idventa == venta.idventa)
    ).scalars().all()
    assert len(pagos) == 1
    assert pagos[0].monto == Decimal("80.00")
    assert resumen["pagos_duplicados_eliminados"] == 1


def test_eventos_sin_anclaje_se_anclan(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    sufijo = _sufijo()
    usuario = User(
        nombrecompleto="Usuario P8",
        email=f"p8-{sufijo}@test.com",
        contrasenahash="hash",
        activo=True,
    )
    db_session.add(usuario)
    ubicacion = _crear_ubicacion(db_session, tenant)
    db_session.flush()
    ahora = get_bolivia_now()
    evento = EventoTrazabilidad(
        idtenant=tenant.idtenant,
        tipoevento="recepcion_almacen",
        fechahora=ahora - timedelta(hours=1),
        idubicacion=ubicacion.idubicacion,
        idusuarioresponsable=usuario.idusuario,
        descripcion="Evento sin anclaje",
        payloadhash="a" * 64,
        estadoverificacion="verificado",
    )
    db_session.add(evento)
    db_session.flush()

    _asegurar_anclajes(db_session, ahora, resumen, [evento])

    registro = db_session.execute(
        select(RegistroBlockchain).where(RegistroBlockchain.idevento == evento.idevento)
    ).scalar_one()
    assert registro.estado == "confirmado"
    assert registro.fechaenvio <= ahora
    assert registro.fechaconfirmacion <= ahora
    assert resumen["eventos_anclados"] == 1


def test_compras_pendientes_por_empresa(db_session):
    resumen = defaultdict(int)
    tenant = _crear_tenant(db_session)
    proveedor = ActorCadena(idtenant=tenant.idtenant, nombre="Prov P8", tipoactor="PROVEEDOR_EEUU")
    db_session.add(proveedor)
    _categoria, _producto, variante = _crear_catalogo(db_session, tenant)
    db_session.add(CatalogoTenant(
        idtenant=tenant.idtenant,
        idvariante=variante.idvariante,
        precioventa=Decimal("900.00"),
        activo=True,
    ))
    db_session.flush()

    _asegurar_compras_pendientes(db_session, get_bolivia_now(), resumen, [tenant])

    pendientes = db_session.execute(
        select(Compra).where(
            Compra.idtenant == tenant.idtenant,
            Compra.estado == "pendiente",
        )
    ).scalars().all()
    assert len(pendientes) == 2
    assert all(c.numeroorden.startswith("OC-PEND-CLEAN") for c in pendientes)
