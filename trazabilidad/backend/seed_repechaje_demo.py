"""Datos de demo para CU-041 a CU-044 (portable, idempotente y reversible).

Uso:
    python seed_repechaje_demo.py                      # dry-run (por defecto): no deja nada escrito
    python seed_repechaje_demo.py --apply
    python seed_repechaje_demo.py --revert
    python seed_repechaje_demo.py --apply --tenants 7166,2,1

Contra un host que no sea localhost exige además la variable ALLOW_REMOTE_SEED=1 y, para
escribir, la bandera --confirm-remote. Ver docs/ai/RUNBOOK_DATOS_DEMO.md.

Reglas: no usa ids fijos (todo se elige con consultas), no fabrica hashes de blockchain
(txhash y payloadhash quedan nulos) y no genera fechas futuras (la única excepción es el
vencimiento del código de la transferencia pendiente). Lo creado y lo modificado queda en
seed_repechaje_manifest.json para poder revertirlo.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Optional

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.controllers.shared import get_bolivia_now
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models import (
    ActorCadena, Alerta, Compra, Envio, EnvioUnidad, EventoTrazabilidad, EventoUnidad,
    GarantiaUnidad, RecepcionCompra, RecepcionDetalle, Role, Tenant, Ubicacion, UnidadProducto,
    User, UsuarioTenant, UsuarioTenantRol, Venta, VentaDetalle, VentaUnidad,
)
from app.packages.p1_seguridad.controllers.cu004_autenticacion.auth_controller import AuthController
from app.packages.p4_trazabilidad.models.cu044_dispositivos_reportados.reporte_robo import ReporteRobo
from app.packages.p5_comercial.controllers.cu041_reparaciones.repair_controller import RepairController
from app.packages.p5_comercial.controllers.cu043_transferencias import transfer_service
from app.packages.p5_comercial.models.cu041_reparaciones.orden_servicio import (
    OrdenServicio, OrdenServicioRepuesto,
)
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import (
    PropietarioUnidad, TransferenciaPropiedad,
)
from app.packages.p7_reportes.controllers.cu042_scorecard import scorecard_service as scorecard
from seed import DEMO_PASSWORD  # misma convención de contraseña demo que seed.py

MANIFEST = Path(__file__).with_name("seed_repechaje_manifest.json")
TENANTS_DEFECTO = "7166,2,1"   # el primero es la empresa principal (recibe más volumen)
HOSTS_LOCALES = ("localhost", "127.0.0.1")
MARCA = "[DEMO]"
PREFIJO_DENUNCIA = "DEN-DEMO-"
PREFIJO_NIT = "DEMO-"

# Orden de borrado al revertir (hijos antes que padres)
MODELOS = {
    m.__tablename__: m for m in (
        Alerta, EventoUnidad, EventoTrazabilidad, ReporteRobo, PropietarioUnidad, TransferenciaPropiedad,
        OrdenServicioRepuesto, OrdenServicio, Compra, RecepcionCompra, RecepcionDetalle, Envio, Venta,
        UsuarioTenantRol, UsuarioTenant, User, ActorCadena,
    )
}
BORRABLES = (
    "alerta", "eventounidad", "eventotrazabilidad", "reporterobo", "propietariounidad",
    "transferenciapropiedad", "ordenserviciorepuesto", "ordenservicio",
)


class Registro:
    """Lo que el script crea y modifica en una empresa (va al manifiesto)."""

    def __init__(self) -> None:
        self.creados: dict[str, list[int]] = {}
        self.modificados: list[dict] = []
        self.avisos: list[str] = []

    def crear(self, db: Session, objeto):
        db.add(objeto)
        db.flush()
        tabla = objeto.__tablename__
        pk = list(objeto.__table__.primary_key)[0].name
        self.creados.setdefault(tabla, []).append(getattr(objeto, pk))
        return objeto

    def modificar(self, objeto, **cambios) -> None:
        """Cambia columnas guardando el valor original (solo la primera vez que difiere)."""
        originales = {}
        for columna, nuevo in cambios.items():
            actual = getattr(objeto, columna)
            if actual != nuevo:
                originales[columna] = _a_json(actual)
                setattr(objeto, columna, nuevo)
        if originales:
            pk = list(objeto.__table__.primary_key)[0].name
            self.modificados.append(
                {"tabla": objeto.__tablename__, "id": getattr(objeto, pk), "valores": originales}
            )

    def resumen(self) -> dict[str, int]:
        salida = {f"+{t}": len(ids) for t, ids in sorted(self.creados.items())}
        for m in self.modificados:
            clave = f"~{m['tabla']}"
            salida[clave] = salida.get(clave, 0) + 1
        return salida

    def a_dict(self) -> dict:
        return {"creados": self.creados, "modificados": self.modificados}


def _a_json(valor):
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    return valor


def _de_json(columna, valor):
    if valor is None:
        return None
    tipo = columna.type.__class__.__name__
    if tipo == "DateTime":
        return datetime.fromisoformat(valor)
    if tipo == "Date":
        return date.fromisoformat(valor)
    if tipo == "Numeric":
        return Decimal(valor)
    return valor


def _hay(db: Session, columna, *filtros) -> bool:
    return db.execute(select(columna).where(*filtros).limit(1)).first() is not None


# --------------------------------------------------------------------------- consumidores
def _dominio(tenant: Tenant) -> str:
    email = (tenant.email or "").strip()
    return email.split("@", 1)[1] if "@" in email else f"empresa{tenant.idtenant}.demo"


NOMBRES_CONSUMIDOR = ("Ana Rojas", "Luis Vargas", "María Suárez")


def consumidores_demo(db: Session, tenant: Tenant, reg: Registro) -> list[tuple[User, ActorCadena]]:
    """3 usuarios Consumidor ligados por correo a su actor cliente (ADR-020)."""
    rol = db.execute(select(Role).where(Role.nombrerol == "Consumidor")).scalar_one()
    salida = []
    for n, nombre in enumerate(NOMBRES_CONSUMIDOR, start=1):
        email = f"consumidor{n}@{_dominio(tenant)}"
        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user is None:
            user = reg.crear(db, User(
                nombrecompleto=nombre, email=email, contrasenahash=hash_password(DEMO_PASSWORD), activo=True,
            ))
        else:
            reg.modificar(user, activo=True)   # pudo quedar desactivado por un --revert anterior
        ut = db.execute(select(UsuarioTenant).where(
            UsuarioTenant.idusuario == user.idusuario, UsuarioTenant.idtenant == tenant.idtenant
        )).scalar_one_or_none()
        if ut is None:
            ut = reg.crear(db, UsuarioTenant(idusuario=user.idusuario, idtenant=tenant.idtenant))
        if not _hay(db, UsuarioTenantRol.idrol, UsuarioTenantRol.idusuariotenant == ut.idusuariotenant,
                    UsuarioTenantRol.idrol == rol.idrol):
            db.add(UsuarioTenantRol(idusuariotenant=ut.idusuariotenant, idrol=rol.idrol))
            db.flush()
        actor = db.execute(select(ActorCadena).where(
            ActorCadena.idtenant == tenant.idtenant, ActorCadena.email == email
        ).order_by(ActorCadena.idactor).limit(1)).scalar_one_or_none()
        if actor is None:
            actor = reg.crear(db, ActorCadena(
                idtenant=tenant.idtenant, nombre=nombre, razonsocial=nombre,
                nit=f"{PREFIJO_NIT}CLI-{n}", email=email, tipoactor="CONSUMIDOR",
            ))
        salida.append((user, actor))
    return salida


def _ventas_de_una_unidad(db: Session, idtenant: int) -> list[tuple[Venta, UnidadProducto]]:
    """Ventas vigentes con exactamente una unidad todavía en estado 'vendido', de la más antigua a la nueva."""
    de_una = (
        select(VentaDetalle.idventa)
        .join(VentaUnidad, VentaUnidad.idventadetalle == VentaDetalle.idventadetalle)
        .group_by(VentaDetalle.idventa).having(func.count() == 1)
    )
    filas = db.execute(
        select(Venta, UnidadProducto)
        .join(VentaDetalle, VentaDetalle.idventa == Venta.idventa)
        .join(VentaUnidad, VentaUnidad.idventadetalle == VentaDetalle.idventadetalle)
        .join(UnidadProducto, UnidadProducto.idunidad == VentaUnidad.idunidad)
        .where(Venta.idtenant == idtenant, UnidadProducto.idtenant == idtenant,
               UnidadProducto.estado == "vendido", Venta.estado != "cancelada",
               Venta.idventa.in_(de_una),
               Venta.fechaventa <= get_bolivia_now() - timedelta(days=15))
        .order_by(Venta.fechaventa, Venta.idventa)
    ).all()
    return [(v, u) for v, u in filas]


def _sin_actividad(db: Session, idunidad: int) -> bool:
    return not (
        _hay(db, PropietarioUnidad.idpropietario, PropietarioUnidad.idunidad == idunidad)
        or _hay(db, OrdenServicio.idorden, OrdenServicio.idunidad == idunidad)
        or _hay(db, ReporteRobo.idreporte, ReporteRobo.idunidad == idunidad)
        or transfer_service.unidad_tiene_devolucion_abierta(db, idunidad)
    )


def asignar_unidades(db: Session, tenant: Tenant, consumidores, reg: Registro, por_consumidor: int = 4):
    """Pasa ventas existentes a los clientes demo y abre su fila de propietario (origen 'venta')."""
    actores = [a for _, a in consumidores]
    ya = {a.idactor: [] for a in actores}
    for venta, unidad in _ventas_de_una_unidad(db, tenant.idtenant):
        if venta.idcliente in ya:
            ya[venta.idcliente].append((venta, unidad))
    pendientes = [a for a in actores if not ya[a.idactor]]
    if pendientes:
        libres = [(v, u) for v, u in _ventas_de_una_unidad(db, tenant.idtenant)
                  if v.idcliente not in ya and _sin_actividad(db, u.idunidad)]
        # Mitad antiguas (garantía vencida) y mitad recientes (garantía vigente)
        intercaladas = []
        for i in range(len(libres) // 2):
            intercaladas += [libres[i], libres[-1 - i]]
        for n, actor in enumerate(pendientes):
            lote = intercaladas[n * por_consumidor:(n + 1) * por_consumidor]
            if len(lote) < 3:
                reg.avisos.append(f"Pocas ventas libres para {actor.nombre}: {len(lote)} unidades.")
            for venta, unidad in lote:
                reg.modificar(venta, idcliente=actor.idactor)
                reg.crear(db, PropietarioUnidad(
                    idtenant=tenant.idtenant, idunidad=unidad.idunidad, idcliente=actor.idactor,
                    desde=venta.fechaventa, origen="venta", idventa=venta.idventa,
                ))
                ya[actor.idactor].append((venta, unidad))
    return [ya[a.idactor] for a in actores]


# --------------------------------------------------------------------------- CU-042
PROVEEDORES = (
    # clave, nombre, compras a reasignar, días compra→recepción, patrón de estados de recepción
    ("PRV-1", "Apple Distribution International", 8, 3, ("completa",)),
    ("PRV-2", "Ingram Micro Andina", 10, 12,
     ("completa", "parcial", "completa", "completa", "parcial", "completa", "completa", "parcial", "completa", "completa")),
    ("PRV-3", "Tech Data Cono Sur", 8, 18, ("parcial", "rechazada", "parcial", "rechazada")),
    ("PRV-4", "Pacific Wholesale Miami", 2, 5, ("completa",)),   # solo compras antiguas → sin datos en 12 meses
)
TRANSPORTISTAS = (
    # clave, nombre, de cada 10 envíos cuántos llegan tarde, días de retraso, incidentes
    ("TRN-1", "DHL Aviation Bolivia", 0, 0, 0),
    ("TRN-2", "LATAM Cargo", 5, 2, 0),
    ("TRN-3", "Trans Andes Terrestre", 8, 5, 6),
)


def _actor_demo(db: Session, tenant: Tenant, clave: str, nombre: str, tipo: str, reg: Registro):
    nit = f"{PREFIJO_NIT}{clave}"
    actor = db.execute(select(ActorCadena).where(
        ActorCadena.idtenant == tenant.idtenant, ActorCadena.nit == nit
    )).scalar_one_or_none()
    if actor is None:
        actor = reg.crear(db, ActorCadena(
            idtenant=tenant.idtenant, nombre=nombre, razonsocial=nombre, nit=nit, tipoactor=tipo,
        ))
    return actor


def _sin_unidades(db: Session, idrecepcion: int) -> bool:
    return not _hay(db, UnidadProducto.idunidad, UnidadProducto.idrecepciondetalle.in_(
        select(RecepcionDetalle.idrecepciondetalle).where(RecepcionDetalle.idrecepcion == idrecepcion)
    ))


def scorecard_proveedores(db: Session, tenant: Tenant, reg: Registro) -> None:
    """Reasigna compras históricas y ajusta la fecha de compra / estado de recepción.

    Para variar los días de entrega se mueve la FECHA DE COMPRA hacia atrás (o adelante hasta
    la recepción), nunca la recepción: así ninguna unidad queda ingresada o vendida antes.
    """
    actores = [_actor_demo(db, tenant, c, n, "PROVEEDOR_EEUU", reg) for c, n, *_ in PROVEEDORES]
    ids = [a.idactor for a in actores]
    if _hay(db, Compra.idcompra, Compra.idtenant == tenant.idtenant, Compra.idproveedor.in_(ids)):
        return
    hoy = get_bolivia_now().date()
    corte = hoy - timedelta(days=330)
    compras = db.execute(
        select(Compra).where(Compra.idtenant == tenant.idtenant, Compra.estado != "cancelada",
                             Compra.fechacompra <= hoy)
        .order_by(Compra.fechacompra.desc(), Compra.idcompra)
    ).scalars().all()
    recepciones: dict[int, list] = {}
    for r in db.execute(
        select(RecepcionCompra).join(Compra, Compra.idcompra == RecepcionCompra.idcompra)
        .where(Compra.idtenant == tenant.idtenant)
    ).scalars():
        recepciones.setdefault(r.idcompra, []).append(r)

    def con_recepcion_pasada(c):
        rs = recepciones.get(c.idcompra, [])
        return len(rs) == 1 and rs[0].fecharecepcion.date() <= hoy

    recientes = [c for c in compras if c.fechacompra >= corte and con_recepcion_pasada(c)]
    antiguas = [c for c in compras if c.fechacompra < hoy - timedelta(days=400) and con_recepcion_pasada(c)]
    grandes = PROVEEDORES[:3]
    # Reparto por turnos (1 al excelente, 1 al regular, 1 al malo...) para que los tres tengan todo el año
    turnos = [i for ronda in range(max(p[2] for p in grandes)) for i, p in enumerate(grandes) if ronda < p[2]]
    asignaciones = list(zip(turnos, recientes))
    if len(asignaciones) < 3 * len(grandes):
        reg.avisos.append(f"Solo {len(asignaciones)} compras recientes: el scorecard de proveedores queda pobre.")
    asignaciones += [(3, c) for c in antiguas[:PROVEEDORES[3][2]]]

    contador = {i: 0 for i in range(len(PROVEEDORES))}
    for indice, compra in asignaciones:
        _, _, _, dias, patron = PROVEEDORES[indice]
        estado = patron[contador[indice] % len(patron)]
        contador[indice] += 1
        recepcion = recepciones[compra.idcompra][0]
        if estado == "rechazada" and not _sin_unidades(db, recepcion.idrecepcion):
            estado = "parcial"   # si ya entraron unidades no puede figurar como rechazada
        reg.modificar(compra, idproveedor=actores[indice].idactor,
                      fechacompra=recepcion.fecharecepcion.date() - timedelta(days=dias))
        reg.modificar(recepcion, estado=estado)
        if estado == "parcial":
            reg.modificar(compra, estado="recibida_parcial")
        for detalle in db.execute(select(RecepcionDetalle).where(
            RecepcionDetalle.idrecepcion == recepcion.idrecepcion
        )).scalars():
            if estado == "parcial" and detalle.cantidadesperada <= detalle.cantidadrecibida:
                reg.modificar(detalle, cantidadesperada=detalle.cantidadrecibida + 2)
            elif estado == "rechazada":
                reg.modificar(detalle, cantidadrecibida=0)
    db.flush()


def scorecard_transportistas(db: Session, tenant: Tenant, idusuario: int, reg: Registro) -> None:
    """Reasigna envíos entregados: solo mueve la fecha ESTIMADA (la salida y la entrega son reales)."""
    actores = [_actor_demo(db, tenant, c, n, "TRANSPORTISTA_INTERNACIONAL", reg) for c, n, *_ in TRANSPORTISTAS]
    ids = [a.idactor for a in actores]
    if _hay(db, Envio.idenvio, Envio.idtenant == tenant.idtenant, Envio.idtransportista.in_(ids)):
        return
    ahora = get_bolivia_now()
    envios = db.execute(
        select(Envio).where(
            Envio.idtenant == tenant.idtenant, Envio.estado == "entregado",
            Envio.fechasalida.is_not(None), Envio.fechaentrega.is_not(None),
            Envio.fechaentrega >= Envio.fechasalida, Envio.fechaentrega <= ahora,
            Envio.fechasalida >= ahora - timedelta(days=330),
        ).order_by(Envio.fechasalida.desc(), Envio.idenvio)
    ).scalars().all()
    if len(envios) < 6:
        reg.avisos.append(f"Solo {len(envios)} envíos entregados recientes para los transportistas.")
    ubicacion = db.execute(select(Ubicacion.idubicacion).where(
        Ubicacion.idtenant == tenant.idtenant).order_by(Ubicacion.idubicacion).limit(1)).scalar_one_or_none()
    incidentes = TRANSPORTISTAS[2][4]
    contador = [0, 0, 0]
    for n, envio in enumerate(envios[:30]):
        indice = n % 3
        _, _, tarde_de_10, retraso, _ = TRANSPORTISTAS[indice]
        posicion = contador[indice]
        contador[indice] += 1
        if (posicion * tarde_de_10) % 10 < tarde_de_10:   # reparte los atrasos aunque haya pocos envíos
            estimada = max(envio.fechasalida, envio.fechaentrega - timedelta(days=retraso))
        else:
            estimada = envio.fechaentrega + timedelta(hours=2)
            estimada = min(estimada, ahora)
            estimada = max(estimada, envio.fechaentrega)
        reg.modificar(envio, idtransportista=actores[indice].idactor, fechaestimada=estimada)
        if indice == 2 and incidentes > 0 and ubicacion is not None:
            if _incidente(db, tenant, envio, ubicacion, idusuario, incidentes, reg):
                incidentes -= 1
    db.flush()


def _incidente(db, tenant, envio, idubicacion, idusuario, numero, reg: Registro) -> bool:
    """Evento + alerta de condición de transporte dentro de la ventana del envío (sin hashes)."""
    idunidad = db.execute(select(EnvioUnidad.idunidad).where(
        EnvioUnidad.idenvio == envio.idenvio).order_by(EnvioUnidad.idunidad).limit(1)).scalar_one_or_none()
    if idunidad is None:
        return False
    tipo, texto = (
        ("temperatura", "temperatura fuera de rango (42 °C) en la bodega del camión"),
        ("humedad", "humedad excesiva (88 %) detectada por el sensor"),
        ("vibracion", "vibración brusca durante el trayecto"),
    )[numero % 3]
    momento = envio.fechasalida + (envio.fechaentrega - envio.fechasalida) / 2
    evento = reg.crear(db, EventoTrazabilidad(
        idtenant=tenant.idtenant, tipoevento="transporte_terrestre", fechahora=momento,
        idubicacion=idubicacion, idusuarioresponsable=idusuario,
        descripcion=f"{MARCA} Lectura de sensor del envío {envio.codigoenvio}",
    ))
    reg.crear(db, EventoUnidad(idevento=evento.idevento, idunidad=idunidad))
    reg.crear(db, Alerta(
        idtenant=tenant.idtenant, idunidad=idunidad, idevento=evento.idevento, tipoalerta=tipo,
        descripcion=f"{MARCA} Envío {envio.codigoenvio}: {texto}", gravedad="media",
        fechadeteccion=momento, estado="resuelta", fecharesolucion=envio.fechaentrega,
        idusuarioresolutor=idusuario,
    ))
    return True


# --------------------------------------------------------------------------- CU-041
FALLAS = (
    ("La batería se descarga en pocas horas", "Batería degradada (salud 71 %)", "Batería original", 89),
    ("Pantalla con líneas verdes tras una caída", "Panel OLED dañado", "Módulo de pantalla", 229),
    ("No carga con ningún cable", "Puerto de carga sulfatado", "Conector de carga", 45),
    ("La cámara trasera no enfoca", "Estabilizador óptico averiado", "Módulo de cámara", 139),
    ("El altavoz se escucha distorsionado", "Altavoz inferior con residuos", "Altavoz inferior", 39),
    ("Face ID dejó de funcionar", "Flex del sensor TrueDepth dañado", "Flex TrueDepth", 99),
    ("Se reinicia solo varias veces al día", "Falla de software y batería inestable", "Batería original", 89),
    ("El botón lateral no responde", "Flex de botones roto", "Flex de botones", 35),
)
CICLO_ESTADOS = ("recibido", "en_diagnostico", "rechazado", "entregado", "listo", "entregado",
                 "en_reparacion", "entregado", "entregado", "entregado")
ABIERTOS = ("recibido", "en_diagnostico", "en_reparacion", "listo")


def _garantia_vigente(db: Session, idunidad: int, dia: date) -> Optional[GarantiaUnidad]:
    return RepairController._garantia_vigente(db, idunidad, dia)


def _orden(db, tenant, unidad, idcliente, fechaventa, estado, n, idusuario, reg: Registro) -> None:
    ahora = get_bolivia_now()
    ingreso = ahora - timedelta(days=9 + (n * 11) % 150, hours=n % 7)
    ingreso = max(ingreso, fechaventa + timedelta(days=1))
    if estado in ABIERTOS:
        ingreso = max(ahora - timedelta(days=7 + n % 5), fechaventa + timedelta(days=1))
    falla, diagnostico, repuesto, costo = FALLAS[n % len(FALLAS)]
    garantia = _garantia_vigente(db, unidad.idunidad, ingreso.date())
    orden = reg.crear(db, OrdenServicio(
        idtenant=tenant.idtenant, idunidad=unidad.idunidad, idcliente=idcliente,
        idgarantia=garantia.idgarantia if garantia else None, cubiertagarantia=garantia is not None,
        codigoorden=RepairController._siguiente_codigo(db, tenant.idtenant, ingreso.year),
        fechaingreso=ingreso, fechaestimada=min(ingreso + timedelta(days=5), ahora),
        fechaentrega=min(ingreso + timedelta(days=1 + n % 5), ahora) if estado == "entregado" else None,
        estado=estado, descripcionfalla=f"{MARCA} {falla}",
        diagnostico=None if estado in ("recibido", "en_diagnostico") else diagnostico,
        costousd=Decimal("0.00"), idusuario=idusuario, creadoen=ingreso,
    ))
    if estado in ("en_reparacion", "listo", "entregado"):
        piezas = [(repuesto, Decimal(costo))]
        if n % 9 == 1:
            piezas.append(("Adhesivo de sellado", Decimal("8.00")))
        for i, (nombre, precio) in enumerate(piezas):
            reg.crear(db, OrdenServicioRepuesto(
                idorden=orden.idorden, descripcion=nombre, cantidad=1, costounitariousd=precio,
                numeroserierepuesto=f"RP-{tenant.idtenant}-{n:03d}-{i + 1}" if n % 9 in (0, 1) else None,
            ))
        if garantia is None:
            orden.costousd = sum((p for _, p in piezas), Decimal("0.00"))
    db.flush()


def reparaciones(db, tenant, lotes, total: int, idusuario: int, reg: Registro) -> None:
    if _hay(db, OrdenServicio.idorden, OrdenServicio.idtenant == tenant.idtenant,
            OrdenServicio.descripcionfalla.like(f"{MARCA}%")):
        return
    plan = []   # (unidad, idcliente, fechaventa, estado)
    # Cada consumidor: 3 órdenes sobre sus equipos (entregada, en reparación y lista)
    for lote in lotes:
        for (venta, unidad), estado in zip(lote[:3], ("entregado", "en_reparacion", "listo")):
            plan.append((unidad, venta.idcliente, venta.fechaventa, estado))
    propios = {u.idunidad for lote in lotes for _, u in lote}
    otros = [(v, u) for v, u in _ventas_de_una_unidad(db, tenant.idtenant)
             if u.idunidad not in propios and _sin_actividad(db, u.idunidad)]
    antiguas, recientes = otros[:len(otros) // 2], list(reversed(otros[len(otros) // 2:]))
    resto = max(total - len(plan), 0)
    for i in range(resto):
        grupo = antiguas if i % 2 else recientes
        if i // 2 >= len(grupo):
            reg.avisos.append(f"Faltan unidades vendidas: {len(plan)} órdenes de {total}.")
            break
        venta, unidad = grupo[i // 2]
        plan.append((unidad, venta.idcliente, venta.fechaventa, CICLO_ESTADOS[i % len(CICLO_ESTADOS)]))
    ahora = get_bolivia_now()
    # En orden de fecha para que el correlativo OS- crezca con el tiempo
    plan = sorted(enumerate(plan), key=lambda p: (p[1][3] in ABIERTOS, -((p[0] * 11) % 150), p[0]))
    for n, (unidad, idcliente, fechaventa, estado) in plan:
        if fechaventa <= ahora - timedelta(days=1):
            _orden(db, tenant, unidad, idcliente, fechaventa, estado, n, idusuario, reg)


# --------------------------------------------------------------------------- CU-043
def transferencias(db, tenant, consumidores, lotes, idusuario: int, reg: Registro) -> None:
    """Una transferencia en cada estado entre los 3 consumidores demo (sin txhash)."""
    existentes = db.execute(select(TransferenciaPropiedad).where(
        TransferenciaPropiedad.idtenant == tenant.idtenant, TransferenciaPropiedad.nota.like(f"{MARCA}%")
    )).scalars().all()
    ahora = get_bolivia_now()
    if existentes:
        _renovar_pendiente(db, existentes, ahora, reg)
        return
    if any(len(lote) < 3 for lote in lotes):
        reg.avisos.append("No hay unidades suficientes por consumidor: no se crean transferencias.")
        return
    a, b, c = (actor for _, actor in consumidores)

    def nueva(unidad, cedente, estado, solicitud, receptor=None, respuesta=None, nota=""):
        return reg.crear(db, TransferenciaPropiedad(
            idtenant=tenant.idtenant, idunidad=unidad.idunidad, idcedente=cedente.idactor,
            idreceptor=receptor.idactor if receptor else None, codigo=transfer_service.generar_codigo(db),
            estado=estado, fechasolicitud=solicitud,
            fechavencimiento=transfer_service.vencimiento_desde(solicitud), fecharespuesta=respuesta,
            nota=f"{MARCA} {nota}", idusuario=idusuario, creadoen=solicitud,
        ))

    # El 4.º equipo (si existe) queda libre; las reparaciones usan los 3 primeros de cada lote
    unidad_pendiente = lotes[0][-1][1]
    nueva(unidad_pendiente, a, "pendiente", ahora - timedelta(hours=2), nota="Venta a un familiar")

    venta_ac, unidad_ac = lotes[0][0]   # su reparación ya está entregada
    solicitud = max(ahora - timedelta(days=4), venta_ac.fechaventa + timedelta(hours=1))
    respuesta = min(solicitud + timedelta(hours=5), ahora)
    aceptada = nueva(unidad_ac, a, "aceptada", solicitud, b, respuesta, "Venta de segunda mano")
    abierta = db.execute(select(PropietarioUnidad).where(
        PropietarioUnidad.idunidad == unidad_ac.idunidad, PropietarioUnidad.hasta.is_(None)
    )).scalar_one()
    abierta.hasta = respuesta
    db.flush()
    reg.crear(db, PropietarioUnidad(
        idtenant=tenant.idtenant, idunidad=unidad_ac.idunidad, idcliente=b.idactor, desde=respuesta,
        origen="transferencia", idtransferencia=aceptada.idtransferencia,
    ))
    for unidad, cedente, estado, receptor, dias, nota in (
        (lotes[1][-1][1], b, "rechazada", c, 6, "Oferta no aceptada"),
        (lotes[2][-1][1], c, "cancelada", None, 8, "Cancelada por el dueño"),
        (lotes[1][0][1], b, "vencida", None, 10, "Código sin usar"),
    ):
        solicitud = ahora - timedelta(days=dias)
        resp = solicitud + timedelta(hours=3) if estado != "vencida" else None
        nueva(unidad, cedente, estado, solicitud, receptor, resp, nota)


def _renovar_pendiente(db, existentes, ahora, reg: Registro) -> None:
    """El código pendiente vence a las 72 h: al re-ejecutar --apply se renueva (no se duplica)."""
    for t in existentes:
        if t.nota and "familiar" in t.nota and t.fecharespuesta is None and (
            t.estado == "vencida" or (t.estado == "pendiente" and t.fechavencimiento < ahora)
        ):
            reg.modificar(t, estado="pendiente", fechasolicitud=ahora,
                          fechavencimiento=transfer_service.vencimiento_desde(ahora))
    db.flush()


# --------------------------------------------------------------------------- CU-044
LUGARES = ("Av. San Martín, Equipetrol", "Mercado Los Pozos", "Terminal Bimodal", "Plaza 24 de Septiembre",
           "Aeropuerto Viru Viru", "Av. Cristo Redentor, 4.º anillo", "Ventura Mall", "Av. Busch, 2.º anillo")


def reportes_robo(db, tenant, lotes, total: int, idusuario: int, reg: Registro) -> None:
    if _hay(db, ReporteRobo.idreporte, ReporteRobo.idtenant == tenant.idtenant,
            ReporteRobo.numerodenuncia.like(f"{PREFIJO_DENUNCIA}%")):
        return
    ahora = get_bolivia_now()

    def sin_reporte(u):
        return not _hay(db, ReporteRobo.idreporte, ReporteRobo.idunidad == u.idunidad)

    def primera(estado):
        for u in db.execute(select(UnidadProducto).where(
            UnidadProducto.idtenant == tenant.idtenant, UnidadProducto.estado == estado,
            UnidadProducto.imei1.is_not(None),
        ).order_by(UnidadProducto.idunidad)).scalars():
            if sin_reporte(u):
                return u
        reg.avisos.append(f"No hay unidad '{estado}' con IMEI para reportar.")
        return None

    casos = []   # (unidad registrada, o None para un equipo que no está en el sistema; tipo; estado)

    def agregar(unidad, tipo):
        if unidad is not None:
            casos.append((unidad, tipo, "activo"))

    agregar(primera("disponible"), "robo")                      # demo de bloqueo de venta
    if len(lotes) > 2 and len(lotes[2]) > 3:
        # 4.º equipo del 3.er consumidor: sin reparaciones ni transferencia pendiente
        agregar(lotes[2][-1][1], "perdida")                     # demo de bloqueo de transferencia
    agregar(primera("en_transito"), "robo")
    casos.append((None, "robo", "activo"))                      # IMEI de un equipo no registrado

    usados = {u.idunidad for u, _, _ in casos if u is not None} | {u.idunidad for l in lotes for _, u in l}
    vendidas = [u for _, u in _ventas_de_una_unidad(db, tenant.idtenant)
                if u.idunidad not in usados and u.imei1 and _sin_actividad(db, u.idunidad)]
    mezcla = (("recuperado", "robo"), ("descartado", "perdida"), ("recuperado", "perdida"),
              ("descartado", "robo"), ("recuperado", "robo"), ("recuperado", "perdida"))
    for (estado, tipo), unidad in zip(mezcla[:max(total - len(casos), 0)], vendidas):
        casos.append((unidad, tipo, estado))

    for n, (unidad, tipo, estado) in enumerate(casos, start=1):
        hecho = (ahora - timedelta(days=3 + n * 6)).date()
        resuelto = estado != "activo"
        reg.crear(db, ReporteRobo(
            idtenant=tenant.idtenant, idunidad=unidad.idunidad if unidad else None,
            imei=unidad.imei1 if unidad else f"35{tenant.idtenant:05d}99887766"[:15],
            numeroserie=unidad.numeroserie if unidad else None, tipo=tipo, estado=estado, fechahecho=hecho,
            lugar=LUGARES[n % len(LUGARES)],
            descripcion=f"{MARCA} {'Sustracción' if tipo == 'robo' else 'Extravío'} reportado por el cliente",
            numerodenuncia=f"{PREFIJO_DENUNCIA}{tenant.idtenant}-{n:02d}", idusuarioreporta=idusuario,
            fechareporte=min(datetime.combine(hecho, datetime.min.time()) + timedelta(days=1, hours=10), ahora),
            fecharesolucion=min(datetime.combine(hecho, datetime.min.time()) + timedelta(days=3, hours=15), ahora)
            if resuelto else None,
            observacionresolucion=("Equipo devuelto a su dueño" if estado == "recuperado" else "Reporte hecho por error")
            if resuelto else None,
            idusuarioresuelve=idusuario if resuelto else None,
        ))


# --------------------------------------------------------------------------- orquestación
def _usuario_responsable(db: Session, tenant: Tenant) -> int:
    for rol in ("GestorVentasPostventa", "AdministradorEmpresa"):
        idusuario = db.execute(
            select(UsuarioTenant.idusuario)
            .join(UsuarioTenantRol, UsuarioTenantRol.idusuariotenant == UsuarioTenant.idusuariotenant)
            .join(Role, Role.idrol == UsuarioTenantRol.idrol)
            .where(UsuarioTenant.idtenant == tenant.idtenant, Role.nombrerol == rol)
            .order_by(UsuarioTenant.idusuario).limit(1)
        ).scalar_one_or_none()
        if idusuario:
            return idusuario
    raise RuntimeError(f"La empresa {tenant.nombre} no tiene un usuario gestor o administrador.")


def sembrar_empresa(db: Session, tenant: Tenant, principal: bool) -> Registro:
    """Crea los datos de demo de una empresa. No hace commit: lo decide quien llama."""
    reg = Registro()
    idusuario = _usuario_responsable(db, tenant)
    consumidores = consumidores_demo(db, tenant, reg)
    lotes = asignar_unidades(db, tenant, consumidores, reg)
    scorecard_proveedores(db, tenant, reg)
    scorecard_transportistas(db, tenant, idusuario, reg)
    reparaciones(db, tenant, lotes, 36 if principal else 12, idusuario, reg)
    transferencias(db, tenant, consumidores, lotes, idusuario, reg)
    reportes_robo(db, tenant, lotes, 10 if principal else 8, idusuario, reg)
    db.flush()
    return reg


def revertir_empresa(db: Session, datos: dict) -> None:
    """Borra lo creado y restaura lo modificado (incluye lo que se haya generado al probar la demo)."""
    creados = datos.get("creados", {})
    actores = creados.get("actorcadena", [])
    if actores:   # filas creadas al usar la demo (aceptar la pendiente, registrar otra orden...)
        db.execute(delete(PropietarioUnidad).where(PropietarioUnidad.idcliente.in_(actores)))
        db.execute(delete(TransferenciaPropiedad).where(or_(
            TransferenciaPropiedad.idcedente.in_(actores), TransferenciaPropiedad.idreceptor.in_(actores))))
        ordenes = select(OrdenServicio.idorden).where(OrdenServicio.idcliente.in_(actores))
        db.execute(delete(OrdenServicioRepuesto).where(OrdenServicioRepuesto.idorden.in_(ordenes)))
        db.execute(delete(OrdenServicio).where(OrdenServicio.idcliente.in_(actores)))
    for tabla in BORRABLES:
        modelo = MODELOS[tabla]
        pk = list(modelo.__table__.primary_key)[0]
        if creados.get(tabla):
            db.execute(delete(modelo).where(pk.in_(creados[tabla])))
    # Restaurar en orden inverso: el primer valor guardado es el original
    for cambio in reversed(datos.get("modificados", [])):
        modelo = MODELOS[cambio["tabla"]]
        objeto = db.get(modelo, cambio["id"])
        if objeto is None:
            continue
        for columna, valor in cambio["valores"].items():
            setattr(objeto, columna, _de_json(modelo.__table__.c[columna], valor))
    db.flush()
    for iduser in creados.get("usuario", []):
        _borrar_usuario(db, iduser)
    for idut in creados.get("usuariotenant", []):
        db.execute(delete(UsuarioTenantRol).where(UsuarioTenantRol.idusuariotenant == idut))
    if actores:
        db.execute(delete(ActorCadena).where(ActorCadena.idactor.in_(actores)))
    db.flush()


def _borrar_usuario(db: Session, idusuario: int) -> None:
    """Si el usuario demo ya dejó rastro (bitácora, notificaciones) se desactiva en vez de borrarlo."""
    try:
        with db.begin_nested():
            for ut in db.execute(select(UsuarioTenant).where(UsuarioTenant.idusuario == idusuario)).scalars():
                db.execute(delete(UsuarioTenantRol).where(UsuarioTenantRol.idusuariotenant == ut.idusuariotenant))
                db.execute(delete(UsuarioTenant).where(UsuarioTenant.idusuariotenant == ut.idusuariotenant))
            db.execute(delete(User).where(User.idusuario == idusuario))
    except Exception:
        usuario = db.get(User, idusuario)
        if usuario:
            usuario.activo = False
        print(f"  [aviso] usuario {idusuario} tiene actividad registrada: se desactivó sin borrarlo.")


def verificar(db: Session, tenant: Tenant) -> dict:
    """Conteos y reglas de coherencia de los datos de demo de una empresa."""
    t = tenant.idtenant
    ahora = get_bolivia_now()
    hoy = ahora.date()

    def agrupar(modelo):
        return dict(db.execute(
            select(modelo.estado, func.count()).where(modelo.idtenant == t).group_by(modelo.estado)).all())

    desde, hasta = scorecard.rango_por_defecto(None, None, hoy)
    semaforos = {}
    for tipo, metricas in (
        ("providers", scorecard.metricas_proveedores(db, t, desde, hasta, hoy)),
        ("carriers", scorecard.metricas_transportistas(db, t, desde, hasta, ahora)),
    ):
        semaforos[tipo] = {
            a.nombre: (i["puntaje"], i["semaforo"])
            for a in scorecard.listar_actores(db, t, tipo)
            for i in [scorecard.construir_item(tipo, a, metricas.get((a.idactor,)))]
        }

    def contar(consulta) -> int:
        return db.execute(select(func.count()).select_from(consulta.subquery())).scalar_one()

    futuras = sum(contar(select(modelo).where(modelo.idtenant == t, columna > limite)) for modelo, columna, limite in (
        (OrdenServicio, OrdenServicio.fechaingreso, ahora), (OrdenServicio, OrdenServicio.fechaestimada, ahora),
        (OrdenServicio, OrdenServicio.fechaentrega, ahora),
        (TransferenciaPropiedad, TransferenciaPropiedad.fechasolicitud, ahora),
        (TransferenciaPropiedad, TransferenciaPropiedad.fecharespuesta, ahora),
        (PropietarioUnidad, PropietarioUnidad.desde, ahora), (ReporteRobo, ReporteRobo.fechahecho, hoy),
        (ReporteRobo, ReporteRobo.fecharesolucion, ahora), (Compra, Compra.fechacompra, hoy),
    ))
    dos_duenos = contar(select(PropietarioUnidad.idunidad).where(
        PropietarioUnidad.idtenant == t, PropietarioUnidad.hasta.is_(None)
    ).group_by(PropietarioUnidad.idunidad).having(func.count() > 1))
    dos_activos = contar(select(ReporteRobo.idunidad).where(
        ReporteRobo.idtenant == t, ReporteRobo.estado == "activo", ReporteRobo.idunidad.is_not(None)
    ).group_by(ReporteRobo.idunidad).having(func.count() > 1))
    dos_abiertas = contar(select(OrdenServicio.idunidad).where(
        OrdenServicio.idtenant == t, OrdenServicio.estado.in_(ABIERTOS)
    ).group_by(OrdenServicio.idunidad).having(func.count() > 1))
    return {
        "ordenes": agrupar(OrdenServicio), "transferencias": agrupar(TransferenciaPropiedad),
        "reportes": agrupar(ReporteRobo), "semaforos": semaforos,
        "problemas": {"fechas_futuras": futuras, "dos_duenos_abiertos": dos_duenos,
                      "dos_reportes_activos": dos_activos, "dos_ordenes_abiertas": dos_abiertas},
    }


def _imprimir_verificacion(datos: dict) -> None:
    for clave in ("ordenes", "transferencias", "reportes"):
        print(f"  {clave}: {datos[clave]}")
    for tipo, actores in datos["semaforos"].items():
        print(f"  scorecard {tipo}:")
        for nombre, (puntaje, color) in sorted(actores.items(), key=lambda x: -(x[1][0] or -1)):
            print(f"      {color:<9} {'' if puntaje is None else puntaje:>3}  {nombre}")
    print(f"  coherencia (todo debe ser 0): {datos['problemas']}")


def _leer_manifiesto() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}


def _guardar_manifiesto(datos: dict) -> None:
    temporal = MANIFEST.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")
    temporal.replace(MANIFEST)


def _fusionar(anterior: Optional[dict], reg: Registro) -> dict:
    datos = anterior or {"creados": {}, "modificados": []}
    for tabla, ids in reg.creados.items():
        datos["creados"].setdefault(tabla, []).extend(ids)
    datos["modificados"].extend(reg.modificados)
    return datos


def permiso_para_ejecutar(host: Optional[str], escribe: bool, confirm_remote: bool, entorno: dict) -> Optional[str]:
    """None si se puede continuar; si no, el motivo del rechazo."""
    if (host or "").lower() in HOSTS_LOCALES:
        return None
    if entorno.get("ALLOW_REMOTE_SEED") != "1":
        return "Host remoto: defina ALLOW_REMOTE_SEED=1 para continuar."
    if escribe and not confirm_remote:
        return "Host remoto: para escribir agregue la bandera --confirm-remote."
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Datos de demo para CU-041 a CU-044")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--dry-run", action="store_true", help="Simula y descarta (por defecto)")
    modo.add_argument("--apply", action="store_true")
    modo.add_argument("--revert", action="store_true")
    parser.add_argument("--tenants", default=TENANTS_DEFECTO, help="id, NIT o slug separados por coma")
    parser.add_argument("--confirm-remote", action="store_true")
    args = parser.parse_args(argv)
    if sys.platform.startswith("win"):
        sys.stdout.reconfigure(encoding="utf-8")

    url = engine.url
    nombre_modo = "REVERT" if args.revert else "APPLY" if args.apply else "DRY-RUN"
    print(f"Base de datos: host={url.host} puerto={url.port} nombre={url.database} | modo {nombre_modo}")
    motivo = permiso_para_ejecutar(url.host, args.apply or args.revert, args.confirm_remote, os.environ)
    if motivo:
        print(f"[RECHAZADO] {motivo}")
        return 2

    clave_base = f"{url.host}/{url.database}"   # un manifiesto por base: local y nube no se mezclan
    manifiesto = _leer_manifiesto()
    de_esta_base = manifiesto.get(clave_base, {})
    tokens = [t.strip() for t in args.tenants.split(",") if t.strip()]
    errores = 0
    for posicion, token in enumerate(tokens):
        db = SessionLocal()
        try:
            tenant = AuthController._find_tenant(db, token)
            if tenant is None:
                print(f"\n[aviso] La empresa '{token}' no existe en esta base: se omite.")
                continue
            print(f"\n== {tenant.nombre} (id {tenant.idtenant})")
            if args.revert:
                datos = de_esta_base.get(str(tenant.idtenant))
                if not datos:
                    print("  No hay nada registrado en el manifiesto para esta empresa.")
                    continue
                revertir_empresa(db, datos)
                db.commit()
                del de_esta_base[str(tenant.idtenant)]
                manifiesto[clave_base] = de_esta_base
                _guardar_manifiesto(manifiesto)
                print("  Revertido.")
                continue
            reg = sembrar_empresa(db, tenant, principal=posicion == 0)
            for aviso in reg.avisos:
                print(f"  [aviso] {aviso}")
            print(f"  cambios (+ creados, ~ modificados): {reg.resumen() or 'ninguno'}")
            _imprimir_verificacion(verificar(db, tenant))
            if args.apply:
                clave = str(tenant.idtenant)
                de_esta_base[clave] = _fusionar(de_esta_base.get(clave), reg)
                manifiesto[clave_base] = de_esta_base
                _guardar_manifiesto(manifiesto)   # antes del commit: nunca queda un cambio sin registrar
                db.commit()
                print(f"  consumidores demo: consumidor1..3@{_dominio(tenant)}")
            else:
                db.rollback()
                print("  (dry-run: no se guardó nada)")
        except Exception as exc:
            db.rollback()
            errores += 1
            print(f"  [ERROR] {type(exc).__name__}: {exc}\n  Se revirtió la transacción de esta empresa.")
        finally:
            db.close()
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
