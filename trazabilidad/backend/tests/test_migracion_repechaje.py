"""Pruebas de las tablas de repechaje (CU-041, CU-043, CU-044)."""
from datetime import date, datetime, timedelta
from decimal import Decimal
import uuid

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    ActorCadena, Categoria, OrdenServicio, OrdenServicioRepuesto, Producto, PropietarioUnidad,
    ReporteRobo, TransferenciaPropiedad, UnidadProducto, VarianteProducto,
)

TABLAS = ("ordenservicio", "ordenserviciorepuesto", "transferenciapropiedad", "propietariounidad", "reporterobo")


def _sufijo() -> str:
    return uuid.uuid4().hex[:8]


def _crear_unidad_y_cliente(db, tenant):
    s = _sufijo()
    cat = Categoria(nombrecategoria=f"Cat-{s}")
    db.add(cat)
    db.flush()
    prod = Producto(idcategoria=cat.idcategoria, nombre=f"iPhone {s}", modelo="X")
    db.add(prod)
    db.flush()
    var = VarianteProducto(idproducto=prod.idproducto, sku=f"SKU-{s}", preciousd=Decimal("900"))
    cliente = ActorCadena(idtenant=tenant.idtenant, nombre=f"Cliente {s}", tipoactor="CONSUMIDOR")
    db.add_all([var, cliente])
    db.flush()
    unidad = UnidadProducto(
        idtenant=tenant.idtenant, idvariante=var.idvariante, numeroserie=f"SN-{s}",
        uuidpublico=str(uuid.uuid4()), estado="vendido",
    )
    db.add(unidad)
    db.flush()
    return unidad, cliente


def _agregar_debe_fallar(db, objeto):
    """Inserta el objeto y comprueba que la BD lo rechaza (savepoint: no ensucia la sesion)."""
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(objeto)
            db.flush()


def test_las_cinco_tablas_existen(db_session):
    existentes = set(inspect(db_session.get_bind()).get_table_names())
    assert set(TABLAS) <= existentes


def test_estado_invalido_de_orden_servicio_se_rechaza(db_session, setup_test_data):
    t1, u1 = setup_test_data["tenant1"], setup_test_data["user1"]
    unidad, cliente = _crear_unidad_y_cliente(db_session, t1)
    _agregar_debe_fallar(db_session, OrdenServicio(
        idtenant=t1.idtenant, idunidad=unidad.idunidad, idcliente=cliente.idactor,
        codigoorden=f"OS-2026-{_sufijo()}", estado="inventado", descripcionfalla="x", idusuario=u1.idusuario,
    ))


def test_repuesto_con_cantidad_cero_se_rechaza(db_session, setup_test_data):
    t1, u1 = setup_test_data["tenant1"], setup_test_data["user1"]
    unidad, _ = _crear_unidad_y_cliente(db_session, t1)
    orden = OrdenServicio(
        idtenant=t1.idtenant, idunidad=unidad.idunidad, codigoorden=f"OS-2026-{_sufijo()}",
        estado="recibido", descripcionfalla="x", idusuario=u1.idusuario,
    )
    db_session.add(orden)
    db_session.flush()
    _agregar_debe_fallar(db_session, OrdenServicioRepuesto(
        idorden=orden.idorden, descripcion="Pantalla", cantidad=0, costounitariousd=Decimal("10"),
    ))


def test_estado_invalido_de_transferencia_se_rechaza(db_session, setup_test_data):
    t1, u1 = setup_test_data["tenant1"], setup_test_data["user1"]
    unidad, cliente = _crear_unidad_y_cliente(db_session, t1)
    _agregar_debe_fallar(db_session, TransferenciaPropiedad(
        idtenant=t1.idtenant, idunidad=unidad.idunidad, idcedente=cliente.idactor,
        codigo=_sufijo(), estado="roto", fechavencimiento=datetime.utcnow() + timedelta(hours=72),
        idusuario=u1.idusuario,
    ))


def test_no_puede_haber_dos_propietarios_abiertos(db_session, setup_test_data):
    t1 = setup_test_data["tenant1"]
    unidad, cliente = _crear_unidad_y_cliente(db_session, t1)
    otro = ActorCadena(idtenant=t1.idtenant, nombre=f"Otro {_sufijo()}", tipoactor="CONSUMIDOR")
    db_session.add(otro)
    db_session.flush()
    db_session.add(PropietarioUnidad(
        idtenant=t1.idtenant, idunidad=unidad.idunidad, idcliente=cliente.idactor, origen="venta",
        desde=datetime.utcnow(),
    ))
    db_session.flush()
    _agregar_debe_fallar(db_session, PropietarioUnidad(
        idtenant=t1.idtenant, idunidad=unidad.idunidad, idcliente=otro.idactor, origen="transferencia",
        desde=datetime.utcnow(),
    ))


def test_propietario_cerrado_permite_uno_nuevo_abierto(db_session, setup_test_data):
    t1 = setup_test_data["tenant1"]
    unidad, cliente = _crear_unidad_y_cliente(db_session, t1)
    otro = ActorCadena(idtenant=t1.idtenant, nombre=f"Otro {_sufijo()}", tipoactor="CONSUMIDOR")
    db_session.add(otro)
    db_session.flush()
    ahora = datetime.utcnow()
    db_session.add_all([
        PropietarioUnidad(idtenant=t1.idtenant, idunidad=unidad.idunidad, idcliente=cliente.idactor,
                          origen="venta", desde=ahora - timedelta(days=5), hasta=ahora),
        PropietarioUnidad(idtenant=t1.idtenant, idunidad=unidad.idunidad, idcliente=otro.idactor,
                          origen="transferencia", desde=ahora),
    ])
    db_session.flush()
    abiertos = db_session.execute(
        select(PropietarioUnidad).where(
            PropietarioUnidad.idunidad == unidad.idunidad, PropietarioUnidad.hasta.is_(None)
        )
    ).scalars().all()
    assert len(abiertos) == 1


def test_reporte_robo_exige_un_identificador_y_valida_estado(db_session, setup_test_data):
    t1, u1 = setup_test_data["tenant1"], setup_test_data["user1"]
    _agregar_debe_fallar(db_session, ReporteRobo(
        idtenant=t1.idtenant, tipo="robo", estado="activo", fechahecho=date.today(),
        idusuarioreporta=u1.idusuario,
    ))

    _agregar_debe_fallar(db_session, ReporteRobo(
        idtenant=t1.idtenant, imei="123456789012345", tipo="hurto", estado="activo",
        fechahecho=date.today(), idusuarioreporta=u1.idusuario,
    ))

    ok = ReporteRobo(
        idtenant=t1.idtenant, imei="123456789012345", tipo="robo", estado="activo",
        fechahecho=date.today(), idusuarioreporta=u1.idusuario,
    )
    db_session.add(ok)
    db_session.flush()
    assert ok.idreporte is not None
