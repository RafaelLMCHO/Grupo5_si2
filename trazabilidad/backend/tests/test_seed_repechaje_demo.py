"""Seed de demo CU-041 a CU-044: idempotencia, coherencia, --revert y candado de host remoto.

Todo ocurre dentro de la transacción de prueba, que se revierte al terminar.
"""
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

import seed_repechaje_demo as seed_demo
from app.controllers.shared import get_bolivia_now
from app.models import (
    ActorCadena, Alerta, Compra, Envio, EnvioUnidad, GarantiaUnidad, RecepcionCompra, RecepcionDetalle,
    Role, Tenant, Ubicacion, UnidadProducto, User, UsuarioTenant, UsuarioTenantRol, VarianteProducto,
    Venta, VentaDetalle, VentaUnidad,
)
from app.packages.p4_trazabilidad.models.cu044_dispositivos_reportados.reporte_robo import ReporteRobo
from app.packages.p5_comercial.models.cu041_reparaciones.orden_servicio import OrdenServicio
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import (
    PropietarioUnidad, TransferenciaPropiedad,
)


def _empresa_con_historia(db) -> Tenant:
    ahora = get_bolivia_now()
    marca = uuid.uuid4().hex[:6]
    tenant = Tenant(nombre=f"Demo Seed {marca}", razonsocial="Demo Seed", nit=f"S{marca}",
                    email=f"contacto@seed{marca}.com", activo=True)
    db.add(tenant)
    db.flush()
    t = tenant.idtenant

    admin = User(nombrecompleto="Admin Seed", email=f"admin@seed{marca}.com", contrasenahash="x", activo=True)
    db.add(admin)
    db.flush()
    ut = UsuarioTenant(idusuario=admin.idusuario, idtenant=t)
    db.add(ut)
    db.flush()
    rol = db.execute(select(Role).where(Role.nombrerol == "AdministradorEmpresa")).scalar_one()
    db.add(UsuarioTenantRol(idusuariotenant=ut.idusuariotenant, idrol=rol.idrol))

    def actor(nombre, tipo):
        a = ActorCadena(idtenant=t, nombre=nombre, tipoactor=tipo)
        db.add(a)
        db.flush()
        return a

    proveedor = actor("Proveedor Original", "PROVEEDOR_EEUU")
    transportista = actor("Transportista Original", "TRANSPORTISTA_INTERNACIONAL")
    cliente = actor("Cliente Original", "CONSUMIDOR")
    ubicacion = Ubicacion(idtenant=t, idactor=proveedor.idactor, nombre="Almacén", direccion="Av. 1",
                          ciudad="Santa Cruz", pais="Bolivia", tipo="almacen")
    db.add(ubicacion)
    db.flush()
    variante = db.execute(select(VarianteProducto.idvariante).limit(1)).scalar_one()

    # Compras con recepción: 32 recientes y 2 de hace más de un año
    for i, dias in enumerate([20 + n * 9 for n in range(32)] + [450, 470]):
        compra = Compra(idtenant=t, idproveedor=proveedor.idactor, numeroorden=f"OC-{marca}-{i}",
                        fechacompra=(ahora - timedelta(days=dias)).date(), totalusd=Decimal("1000"),
                        estado="recibida_total")
        db.add(compra)
        db.flush()
        rec = RecepcionCompra(idcompra=compra.idcompra, idubicacion=ubicacion.idubicacion,
                              fecharecepcion=ahora - timedelta(days=dias - 5), numerodocumento=f"R-{i}",
                              estado="completa")
        db.add(rec)
        db.flush()
        db.add(RecepcionDetalle(idrecepcion=rec.idrecepcion, idvariante=variante,
                                cantidadesperada=5, cantidadrecibida=5))

    def unidad(i, estado, fecha):
        u = UnidadProducto(idtenant=t, idvariante=variante, idrecepciondetalle=None, estado=estado,
                           numeroserie=f"SN{marca}{i:03d}", imei1=f"35{int(marca, 16) % 10**8:08d}{i:05d}",
                           fechaingreso=fecha - timedelta(days=5), fechaventa=fecha if estado == "vendido" else None)
        db.add(u)
        db.flush()
        return u

    # 70 ventas de una unidad, desde hace 30 días hasta hace ~2 años
    vendidas = []
    for i in range(70):
        fecha = ahora - timedelta(days=30 + i * 10)
        u = unidad(i, "vendido", fecha)
        venta = Venta(idtenant=t, idcliente=cliente.idactor, fechaventa=fecha, total=Decimal("900"),
                      estado="entregada")
        db.add(venta)
        db.flush()
        det = VentaDetalle(idventa=venta.idventa, idvariante=variante, cantidad=1,
                           preciounitario=Decimal("900"), subtotal=Decimal("900"))
        db.add(det)
        db.flush()
        db.add(VentaUnidad(idventadetalle=det.idventadetalle, idunidad=u.idunidad))
        db.add(GarantiaUnidad(idunidad=u.idunidad, fechainicio=fecha.date(),
                              fechafin=(fecha + timedelta(days=365)).date()))
        vendidas.append(u)
    unidad(100, "disponible", ahora - timedelta(days=10))
    unidad(101, "en_transito", ahora - timedelta(days=10))

    for i in range(30):
        salida = ahora - timedelta(days=15 + i * 10)
        envio = Envio(idtenant=t, idactororigen=proveedor.idactor, idactordestino=cliente.idactor,
                      idtransportista=transportista.idactor, codigoenvio=f"EN-{marca}-{i}", fechasalida=salida,
                      fechaestimada=salida + timedelta(days=8), fechaentrega=salida + timedelta(days=7),
                      estado="entregado")
        db.add(envio)
        db.flush()
        db.add(EnvioUnidad(idenvio=envio.idenvio, idunidad=vendidas[i].idunidad))
    db.flush()
    return tenant


def _foto(db, t):
    """Estado de todo lo que el seed puede tocar en la empresa."""
    def filas(*columnas, modelo, filtro):
        return sorted(tuple(r) for r in db.execute(select(*columnas).select_from(modelo).where(filtro)).all())

    conteos = {m.__tablename__: db.execute(select(func.count()).select_from(m).where(m.idtenant == t)).scalar_one()
               for m in (ActorCadena, OrdenServicio, TransferenciaPropiedad, PropietarioUnidad, ReporteRobo, Alerta,
                         UsuarioTenant)}
    return {
        "conteos": conteos,
        "compras": filas(Compra.idcompra, Compra.idproveedor, Compra.fechacompra, Compra.estado,
                         modelo=Compra, filtro=Compra.idtenant == t),
        "envios": filas(Envio.idenvio, Envio.idtransportista, Envio.fechaestimada,
                        modelo=Envio, filtro=Envio.idtenant == t),
        "ventas": filas(Venta.idventa, Venta.idcliente, modelo=Venta, filtro=Venta.idtenant == t),
    }


def test_apply_es_coherente_idempotente_y_reversible(db_session):
    db = db_session
    tenant = _empresa_con_historia(db)
    antes = _foto(db, tenant.idtenant)

    reg = seed_demo.sembrar_empresa(db, tenant, principal=True)
    datos = seed_demo.verificar(db, tenant)

    assert sum(datos["ordenes"].values()) == 36
    assert set(datos["ordenes"]) == {"recibido", "en_diagnostico", "en_reparacion", "listo", "entregado", "rechazado"}
    assert datos["transferencias"] == {"pendiente": 1, "aceptada": 1, "rechazada": 1, "cancelada": 1, "vencida": 1}
    assert sum(datos["reportes"].values()) == 10
    assert datos["problemas"] == {"fechas_futuras": 0, "dos_duenos_abiertos": 0,
                                  "dos_reportes_activos": 0, "dos_ordenes_abiertas": 0}
    for tipo in ("providers", "carriers"):
        colores = {color for _, color in datos["semaforos"][tipo].values()}
        assert {"verde", "amarillo", "rojo"} <= colores, (tipo, datos["semaforos"][tipo])
    assert datos["semaforos"]["providers"]["Pacific Wholesale Miami"][1] == "sin_datos"
    # Sin evidencia blockchain inventada
    for modelo in (OrdenServicio, TransferenciaPropiedad):
        assert not db.execute(select(modelo).where(
            modelo.idtenant == tenant.idtenant, (modelo.txhash.is_not(None)) | (modelo.payloadhash.is_not(None))
        )).first()

    aplicado = _foto(db, tenant.idtenant)
    segunda = seed_demo.sembrar_empresa(db, tenant, principal=True)
    assert segunda.resumen() == {}
    assert _foto(db, tenant.idtenant) == aplicado

    # El código pendiente vence a las 72 h: re-aplicar lo renueva sin crear otra transferencia
    pendiente = db.execute(select(TransferenciaPropiedad).where(
        TransferenciaPropiedad.idtenant == tenant.idtenant, TransferenciaPropiedad.estado == "pendiente"
    )).scalar_one()
    pendiente.fechavencimiento = get_bolivia_now() - timedelta(minutes=1)
    pendiente.estado = "vencida"
    db.flush()
    tercera = seed_demo.sembrar_empresa(db, tenant, principal=True)
    assert tercera.resumen() == {"~transferenciapropiedad": 1}
    assert pendiente.estado == "pendiente" and pendiente.fechavencimiento > get_bolivia_now()

    seed_demo.revertir_empresa(db, reg.a_dict())
    assert _foto(db, tenant.idtenant) == antes


@pytest.mark.parametrize("host,escribe,confirmar,entorno,permitido", [
    ("localhost", True, False, {}, True),
    ("127.0.0.1", True, False, {}, True),
    ("db.ejemplo.supabase.co", False, False, {}, False),
    ("db.ejemplo.supabase.co", True, True, {}, False),
    ("db.ejemplo.supabase.co", True, False, {"ALLOW_REMOTE_SEED": "1"}, False),
    ("db.ejemplo.supabase.co", False, False, {"ALLOW_REMOTE_SEED": "1"}, True),
    ("db.ejemplo.supabase.co", True, True, {"ALLOW_REMOTE_SEED": "1"}, True),
])
def test_candado_de_host_remoto(host, escribe, confirmar, entorno, permitido):
    assert (seed_demo.permiso_para_ejecutar(host, escribe, confirmar, entorno) is None) is permitido
