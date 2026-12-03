"""Pobla 6 meses de datos historicos por empresa (tenant) en la BD local.

Diseno:
  * Fechas relativas a ``get_bolivia_now()`` (nunca fechas hardcodeadas).
  * Claves naturales deterministas por (tenant, periodo) -> re-ejecutar es no-op.
  * Un ``manifest`` con los IDs insertados permite ``--reset-history`` sin
    tocar datos operacionales del seed canonico.
  * Un bloque suplementario ``HSALE`` da senal comercial a hasta 10
    productos activos distintos por tenant (claves propias, no colisionan
    con ``HIST``) para que el ``top 10`` por periodo se llene siempre.
  * ``--dry-run`` ejecuta toda la logica (incluye flush para resolver FKs)
    pero hace rollback al final: no escribe nada en la BD.

Uso:
    python seed_historical_6m.py --dry-run
    python seed_historical_6m.py
    python seed_historical_6m.py --reset-history
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import traceback
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from sqlalchemy import bindparam, func, inspect as sa_inspect, select, text

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from seed_date_utils import clamp_no_futuro, generar_par_imei, plan_etapas

# P1 (shims historicos)
from app.models.cu001_tenants.tenant import Tenant
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu005_bitacora.bitacora import Bitacora
from app.models.cu005_bitacora.notification import Notificacion
# P2
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.packages.p2_catalogo.models.cu008_catalogo_empresa.tenant_catalog import CatalogoTenant
from app.packages.p2_catalogo.models.cu010_ordenes_compra.purchase import Compra, CompraDetalle
from app.packages.p2_catalogo.models.cu012_recepciones.reception import RecepcionCompra, RecepcionDetalle
# P3
from app.packages.p3_actores.models.cu013_actores_cadena.actor import ActorCadena
from app.packages.p3_actores.models.cu014_ubicaciones.location import Ubicacion
# P4
from app.packages.p4_trazabilidad.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p4_trazabilidad.models.cu016_codigos_qr.qr_code import CodigoQR
from app.packages.p4_trazabilidad.models.cu018_trazabilidad.consulta_trazabilidad import ConsultaTrazabilidad
from app.packages.p4_trazabilidad.models.cu019_envios_logisticos.shipment import Envio
from app.packages.p4_trazabilidad.models.cu020_asignacion_unidades_envio.shipment_unit import EnvioUnidad
from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import (
    Alerta, CondicionTransporte, EventoUnidad, EventoTrazabilidad,
)
from app.packages.p4_trazabilidad.models.cu023_reporte_sospecha.suspicion_report import (
    ReporteSospecha, ReporteSospechaEvidencia,
)
# P5
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from app.packages.p5_comercial.models.cu027_pagos.pago import Pago
from app.packages.p5_comercial.models.cu029_devoluciones.devolucion import Devolucion
from app.packages.p5_comercial.models.cu030_asignacion_devolucion.devolucion_unidad import DevolucionUnidad
from app.packages.p5_comercial.models.cu031_garantias.garantia import GarantiaUnidad
from app.packages.p5_comercial.models.cu032_documentos_unidad.documento_unidad import DocumentoUnidad
# P6
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import RegistroBlockchain
# P8
from app.packages.p8_suscripciones.models.cu036_planes.subscription_models import Plan, Suscripcion
from app.packages.p8_suscripciones.models.cu038_cuotas.uso_plan import UsoPlan
from app.packages.p8_suscripciones.models.cu039_facturacion.factura import Cobro, Factura, FacturaDetalle

MANIFEST = Path(__file__).with_name("seed_historical_6m.manifest.json")
PREFIJO = "HIST"
# Bloque suplementario de señal comercial. Claves propias para no colisionar
# con el historial HIST ya sembrado (las claves naturales son inmutables).
PREFIJO_EXTRA = "HSALE"
PRODUCTOS_EXTRA_POR_TENANT = 10
MESES = 6
UNIDADES_POR_MES = 12
VENTAS_POR_MES = 4
EVENTOS_POR_MES = 4
ALERTAS_POR_MES = 3
DOCUMENTOS_POR_MES = 3

TIPOS_EVENTO = [
    "fabricacion", "control_calidad_apple", "exportacion", "transporte_maritimo",
    "transporte_aereo", "llegada_puerto", "despacho_aduanero", "transporte_terrestre",
    "recepcion_almacen", "venta", "devolucion", "retiro",
]
TIPOS_ALERTA = [
    "temperatura", "humedad", "vibracion", "retraso_aduanero",
    "vencimiento_garantia", "fraude_autenticidad", "inconsistencia_cadena",
]
GRAVEDADES = ["baja", "media", "alta", "critica"]
TIPOS_DOCUMENTO = [
    "factura_compra", "certificado_importacion", "comprobante_garantia",
    "certificado_autenticidad", "informe_tecnico",
]
TIPOS_ANOMALIA = ["fraude_autenticidad", "empaque_vulnerado", "discrepancia_serial"]
ESTADOS_REPORTE = ["pendiente", "en_revision", "resuelta", "rechazada"]
METODOS_PAGO = ["transferencia", "tarjeta_credito", "efectivo"]

MODELOS: Dict[str, Any] = {
    "actorcadena": ActorCadena, "compra": Compra, "compradetalle": CompraDetalle,
    "recepcioncompra": RecepcionCompra, "recepciondetalle": RecepcionDetalle,
    "unidadproducto": UnidadProducto, "codigoqr": CodigoQR, "envio": Envio,
    "enviounidad": EnvioUnidad, "eventotrazabilidad": EventoTrazabilidad,
    "eventounidad": EventoUnidad, "condiciontransporte": CondicionTransporte,
    "registroblockchain": RegistroBlockchain, "venta": Venta,
    "ventadetalle": VentaDetalle, "ventaunidad": VentaUnidad, "pago": Pago,
    "devolucion": Devolucion, "devolucionunidad": DevolucionUnidad,
    "garantiaunidad": GarantiaUnidad, "documentounidad": DocumentoUnidad,
    "alerta": Alerta, "reportesospecha": ReporteSospecha,
    "reportesospechaevidencia": ReporteSospechaEvidencia,
    "bitacora": Bitacora, "notificacion": Notificacion,
    "consultatrazabilidad": ConsultaTrazabilidad, "usoplan": UsoPlan,
    "factura": Factura, "facturadetalle": FacturaDetalle, "cobro": Cobro,
}

# Orden de insercion; su reverso es el orden de borrado (hijos antes que padres).
ORDEN_INSERCION: List[str] = [
    "actorcadena",
    "compra", "compradetalle", "recepcioncompra", "recepciondetalle",
    "unidadproducto", "codigoqr", "envio", "enviounidad",
    "eventotrazabilidad", "eventounidad", "condiciontransporte", "registroblockchain",
    "venta", "ventadetalle", "ventaunidad", "pago",
    "devolucion", "devolucionunidad", "garantiaunidad", "documentounidad",
    "alerta", "reportesospecha", "reportesospechaevidencia",
    "bitacora", "notificacion", "consultatrazabilidad",
    "usoplan", "factura", "facturadetalle", "cobro",
]


def semilla(*partes: Any) -> int:
    """Entero determinista a partir de cualquier combinacion de valores."""
    crudo = "|".join(str(p) for p in partes).encode("utf-8")
    return int(hashlib.sha256(crudo).hexdigest()[:12], 16)


def anio_mes(dt: datetime, delta: int) -> Tuple[int, int]:
    total = dt.year * 12 + (dt.month - 1) + delta
    return total // 12, total % 12 + 1


def dia_en_mes(anio: int, mes: int, sem: int, *, min_dia: int = 1, max_dia: int = 26) -> datetime:
    dia = min_dia + sem % (max_dia - min_dia + 1)
    hora = 7 + (sem // 32) % 12
    return datetime(anio, mes, dia, hora, 0)


def sha(*partes: Any) -> str:
    return hashlib.sha256("|".join(str(p) for p in partes).encode("utf-8")).hexdigest()


def venta_existente_por_unidad(db: Any, idunidad: int) -> Optional[Venta]:
    """Resuelve la venta de una unidad por su asignacion estable.

    ``Venta`` no tiene clave natural propia; la fecha puede variar entre
    corridas (para no quedar en el futuro). ``VentaUnidad`` si es estable
    porque depende de la serie de la unidad, de modo que re-ejecutar el seed
    no duplica la venta.
    """
    idventa = db.execute(
        select(VentaDetalle.idventa)
        .join(VentaUnidad, VentaUnidad.idventadetalle == VentaDetalle.idventadetalle)
        .where(VentaUnidad.idunidad == idunidad)
        .limit(1)
    ).scalar()
    return db.get(Venta, idventa) if idventa else None


class Cargador:
    """Inserta o reutiliza entidades por clave natural y registra sus IDs."""

    def __init__(self, db: Any, dry_run: bool):
        self.db = db
        self.dry_run = dry_run
        self.creados: Counter = Counter()
        self.omitidos: Counter = Counter()
        self.ids: Dict[str, List[int]] = {t: [] for t in ORDEN_INSERCION}

    def get(self, model: Any, **filtros: Any) -> Any:
        return self.db.execute(select(model).filter_by(**filtros)).scalars().first()

    def add(self, model: Any, filtros: Dict[str, Any], factory: Callable[[], Any]) -> Any:
        existente = self.get(model, **filtros)
        if existente is not None:
            self.omitidos[model.__tablename__] += 1
            return existente
        return self.add_si_falta(model, None, factory)

    def add_si_falta(self, model: Any, existente: Any, factory: Callable[[], Any]) -> Any:
        """Inserta ``factory()`` salvo que ``existente`` ya este en la BD.

        Se usa para entidades sin clave natural estable (p. ej. ``Venta``),
        resolviendo la existencia por una relacion estable como ``VentaUnidad``.
        """
        if existente is not None:
            self.omitidos[model.__tablename__] += 1
            return existente
        obj = factory()
        self.db.add(obj)
        self.db.flush()
        tabla = model.__tablename__
        pk = sa_inspect(model).primary_key[0].name
        self.ids.setdefault(tabla, []).append(getattr(obj, pk))
        self.creados[tabla] += 1
        return obj

    def resumen(self) -> str:
        lineas = [
            f"  {t}: +{self.creados.get(t, 0)} (ya existian {self.omitidos.get(t, 0)})"
            for t in ORDEN_INSERCION
            if self.creados.get(t, 0) or self.omitidos.get(t, 0)
        ]
        return f"Total nuevos: {sum(self.creados.values())}\n" + "\n".join(lineas)


def cargar_manifest() -> Dict[str, List[int]]:
    if not MANIFEST.exists():
        return {}
    try:
        datos = json.loads(MANIFEST.read_text(encoding="utf-8"))
        return {k: list(v) for k, v in datos.get("ids", {}).items()}
    except (OSError, ValueError) as exc:
        print(f"[AVISO] No se pudo leer {MANIFEST.name}: {exc}")
        return {}


def guardar_manifest(ids: Dict[str, List[int]]) -> None:
    previos = cargar_manifest()
    for tabla, valores in ids.items():
        previos.setdefault(tabla, [])
        for valor in valores:
            if valor not in previos[tabla]:
                previos[tabla].append(valor)
    MANIFEST.write_text(json.dumps({"ids": previos}, indent=2), encoding="utf-8")
    print(f"  Manifest actualizado: {MANIFEST.name}")


def reset_historial(db: Any) -> None:
    ids = cargar_manifest()
    if not ids:
        print("[AVISO] No hay manifest; nada que borrar.")
        return
    total = 0
    for tabla in reversed(ORDEN_INSERCION):
        valores = ids.get(tabla) or []
        if not valores:
            continue
        model = MODELOS[tabla]
        pk = sa_inspect(model).primary_key[0].name
        stmt = (
            text(f"DELETE FROM {tabla} WHERE {pk} IN :ids")
            .bindparams(bindparam("ids", expanding=True))
        )
        borrados = db.execute(stmt, {"ids": valores}).rowcount
        total += borrados
        if borrados:
            print(f"  - {tabla}: {borrados}")
    db.commit()
    MANIFEST.unlink(missing_ok=True)
    print(f"Historial eliminado: {total} filas.")


def sincronizar_secuencias(db: Any) -> None:
    for tabla in ORDEN_INSERCION:
        model = MODELOS[tabla]
        pk = sa_inspect(model).primary_key[0].name
        try:
            db.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{tabla}', '{pk}'), "
                f"coalesce((SELECT max({pk}) FROM {tabla}), 1))"
            ))
        except Exception as exc:  # pragma: no cover - secuencia inexistente
            print(f"  [AVISO] secuencia {tabla}.{pk}: {exc}")


def poblar_tenant(db: Any, cargador: Cargador, tenant: Tenant, ahora: datetime) -> None:
    tt = tenant.idtenant
    usuarios_ut = db.execute(
        select(UsuarioTenant).where(UsuarioTenant.idtenant == tt)
    ).scalars().all()
    if not usuarios_ut:
        print(f"  [OMITIR] tenant {tt}: sin usuarios vinculados")
        return
    ut = usuarios_ut[0]
    idusuario = ut.idusuario

    actores = db.execute(
        select(ActorCadena).where(ActorCadena.idtenant == tt)
    ).scalars().all()
    por_tipo: Dict[str, List[ActorCadena]] = {}
    for actor in actores:
        por_tipo.setdefault(actor.tipoactor, []).append(actor)

    proveedores = (
        por_tipo.get("PROVEEDOR_EEUU") or por_tipo.get("DISTRIBUIDOR")
        or por_tipo.get("IMPORTADOR") or actores
    )
    tiendas = por_tipo.get("TIENDA") or por_tipo.get("DISTRIBUIDOR") or actores
    transportistas = por_tipo.get("TRANSPORTISTA_INTERNACIONAL") or proveedores
    if not (proveedores and tiendas and transportistas):
        print(f"  [OMITIR] tenant {tt}: faltan actores de cadena")
        return

    ubicaciones = db.execute(
        select(Ubicacion).where(Ubicacion.idtenant == tt)
    ).scalars().all()
    if not ubicaciones:
        print(f"  [OMITIR] tenant {tt}: sin ubicaciones")
        return
    ubicacion = ubicaciones[0]

    catalogo = db.execute(
        select(CatalogoTenant).where(
            CatalogoTenant.idtenant == tt, CatalogoTenant.activo.is_(True)
        )
    ).scalars().all()[:3]
    if not catalogo:
        print(f"  [OMITIR] tenant {tt}: sin catalogo activo")
        return
    variantes = [c.idvariante for c in catalogo]
    precio_base = max((c.precioventa for c in catalogo), default=Decimal("1200.00"))
    if not precio_base or precio_base <= 0:
        precio_base = Decimal("1200.00")

    suscripcion = db.execute(
        select(Suscripcion).where(
            Suscripcion.idtenant == tt, Suscripcion.estado.in_(["activa", "trial"])
        ).order_by(Suscripcion.idsuscripcion)
    ).scalars().first()
    fila_plan = None
    if suscripcion is not None:
        fila_plan = db.get(Plan, suscripcion.idplan)
    monto_factura = (
        Decimal(str(fila_plan.preciomensual))
        if fila_plan and fila_plan.preciomensual is not None
        else Decimal("0.00")
    )

    consumidor = cargador.add(
        ActorCadena,
        {"idtenant": tt, "nombre": f"CONSUMIDOR HISTORICO {tenant.nombre}"},
        lambda: ActorCadena(
            idtenant=tt,
            nombre=f"CONSUMIDOR HISTORICO {tenant.nombre}",
            nit=f"HIST-{tt}",
            email=f"historico{tt}@demo.local",
            tipoactor="CONSUMIDOR",
        ),
    )

    for desplazamiento in range(-(MESES - 1), 1):
        anio, mes = anio_mes(ahora, desplazamiento)
        periodo = f"{anio:04d}-{mes:02d}"
        # Plan canonico del periodo: seis etapas crecientes y nunca futuras.
        plan = plan_etapas(anio, mes, ahora=ahora, jitter=f"{tt}-{periodo}")
        es_periodo_actual = desplazamiento == 0
        unidades: List[UnidadProducto] = []
        eventos: List[EventoTrazabilidad] = []
        alerta_id: Optional[int] = None
        fecha_ultima_venta = plan["venta"]
        ultima_venta: Optional[Venta] = None

        # --- 1. Compra y recepcion -------------------------------------
        s = semilla(tt, periodo, "compra")
        compra = cargador.add(
            Compra,
            {"numeroorden": f"OC-{PREFIJO}-{tt:02d}-{periodo}"},
            lambda: Compra(
                idtenant=tt,
                idproveedor=proveedores[0].idactor,
                numeroorden=f"OC-{PREFIJO}-{tt:02d}-{periodo}",
                fechacompra=plan["compra"].date(),
                totalusd=(precio_base * UNIDADES_POR_MES).quantize(Decimal("0.01")),
                estado="recibida_parcial" if es_periodo_actual else "recibida_total",
            ),
        )
        cantidades = [4, 4, 4]
        for idx_detalle, (idvariante, cantidad) in enumerate(zip(variantes, cantidades)):
            # El periodo en curso deja una recepcion parcial (recibido < esperado)
            # para que el estado operativo sea coherente con el detalle.
            recibida = cantidad - (1 if es_periodo_actual and idx_detalle == 0 else 0)
            cargador.add(
                CompraDetalle,
                {"idcompra": compra.idcompra, "idvariante": idvariante},
                lambda v=idvariante, c=cantidad: CompraDetalle(
                    idcompra=compra.idcompra, idvariante=v, cantidad=c,
                    costounitariousd=(precio_base * Decimal("0.6")).quantize(Decimal("0.01")),
                    subtotalusd=(precio_base * Decimal("0.6") * c).quantize(Decimal("0.01")),
                ),
            )

        recepcion = cargador.add(
            RecepcionCompra,
            {"numerodocumento": f"REC-{PREFIJO}-{tt:02d}-{periodo}"},
            lambda: RecepcionCompra(
                idcompra=compra.idcompra,
                idubicacion=ubicacion.idubicacion,
                numerodocumento=f"REC-{PREFIJO}-{tt:02d}-{periodo}",
                fecharecepcion=plan["recepcion"],
                estado="parcial" if es_periodo_actual else "completa",
            ),
        )
        for idx_detalle, (idvariante, cantidad) in enumerate(zip(variantes, cantidades)):
            recibida = cantidad - (1 if es_periodo_actual and idx_detalle == 0 else 0)
            cargador.add(
                RecepcionDetalle,
                {"idrecepcion": recepcion.idrecepcion, "idvariante": idvariante},
                lambda r=recepcion, v=idvariante, n=cantidad, rec=recibida: RecepcionDetalle(
                    idrecepcion=r.idrecepcion, idvariante=v,
                    cantidadesperada=n, cantidadrecibida=rec,
                ),
            )

        # --- 2. Unidades y QR -------------------------------------------
        estado_extra = "devuelto" if mes % 3 == 0 else "disponible"
        estados = (
            ["vendido"] * 6 + ["disponible"] * 2 + ["en_transito"] * 2
            + [estado_extra, "disponible"]
        )
        for idx, estado in enumerate(estados):
            serie = f"{PREFIJO}-{tt:02d}-{periodo.replace('-', '')}-{idx:03d}"
            uuid_publico = sha("uuid", tt, periodo, idx)
            fecha_ingreso = plan["ingreso"] + timedelta(minutes=idx)
            if fecha_ingreso >= plan["qr"]:
                fecha_ingreso = plan["qr"] - timedelta(minutes=1)
            fecha_venta = (
                min(plan["venta"] + timedelta(minutes=idx), ahora - timedelta(minutes=1))
                if estado == "vendido" else None
            )
            fecha_qr = min(
                plan["qr"] + timedelta(minutes=idx),
                plan["envio"] - timedelta(minutes=1),
            )
            imei1, imei2 = generar_par_imei(serie)
            unidad = cargador.add(
                UnidadProducto,
                {"numeroserie": serie},
                lambda sr=serie, u=uuid_publico, fi=fecha_ingreso, fv=fecha_venta, e=estado, i=idx, im1=imei1, im2=imei2: UnidadProducto(
                    idtenant=tt,
                    idvariante=variantes[i % len(variantes)],
                    numeroserie=sr,
                    imei1=im1,
                    imei2=im2,
                    uuidpublico=u,
                    idcustodioactual=tiendas[0].idactor,
                    idubicacionactual=ubicacion.idubicacion,
                    estado=e,
                    fechaingreso=fi,
                    fechaventa=fv,
                ),
            )
            unidades.append(unidad)
            token = f"hist-{tt}-{periodo}-{idx}-{uuid_publico[:16]}"
            qr = cargador.add(
                CodigoQR,
                {"tokenpublico": token},
                lambda tkn=token, fq=fecha_qr: CodigoQR(
                    idunidad=unidad.idunidad,
                    tokenpublico=tkn,
                    url=f"https://blockchain-production-8de2.up.railway.app/trace/{unidad.uuidpublico}",
                    fechageneracion=fq,
                    activo=True,
                ),
            )
            fecha_consulta = min(fecha_qr + timedelta(hours=1), ahora)
            cargador.add(
                ConsultaTrazabilidad,
                {"idcodigoqr": qr.idcodigoqr},
                lambda c=qr, f=fecha_consulta: ConsultaTrazabilidad(
                    idcodigoqr=c.idcodigoqr, fechahora=f,
                    ip="190.2.10.10", paisaproximado="BO",
                    useragent="DemoApp/1.0 (historico)",
                ),
            )

        # Unidades en tránsito por variante activa (cada 6 meses). Esto evita
        # que la ficha detallada de cualquier producto muestre 0 en logística.
        if mes % 6 == 0:
            variantes_detalle = [
                c.idvariante
                for c in db.execute(
                    select(CatalogoTenant).where(
                        CatalogoTenant.idtenant == tt,
                        CatalogoTenant.activo.is_(True),
                    )
                ).scalars().all()
            ]
            for idx_tr, id_variante in enumerate(variantes_detalle):
                serie_tr = f"{PREFIJO}-{tt:02d}-{periodo.replace('-', '')}-TR{idx_tr:03d}"
                fecha_tr = plan["ingreso"] + timedelta(minutes=idx_tr)
                imei1_tr, imei2_tr = generar_par_imei(serie_tr)
                cargador.add(
                    UnidadProducto,
                    {"numeroserie": serie_tr},
                    lambda s=serie_tr, v=id_variante, f=fecha_tr, im1=imei1_tr, im2=imei2_tr: UnidadProducto(
                        idtenant=tt, idvariante=v, numeroserie=s,
                        imei1=im1, imei2=im2,
                        uuidpublico=sha("uuid", s),
                        idcustodioactual=tiendas[0].idactor,
                        idubicacionactual=ubicacion.idubicacion,
                        estado="en_transito", fechaingreso=f,
                    ),
                )

        # --- 3. Envio ----------------------------------------------------
        envio = cargador.add(
            Envio,
            {"codigoenvio": f"ENV-{PREFIJO}-{tt:02d}-{periodo}"},
            lambda: Envio(
                idtenant=tt,
                idactororigen=proveedores[0].idactor,
                idactordestino=tiendas[0].idactor,
                idtransportista=transportistas[0].idactor,
                codigoenvio=f"ENV-{PREFIJO}-{tt:02d}-{periodo}",
                fechasalida=plan["envio"],
                fechaestimada=min(plan["envio"] + timedelta(hours=2), ahora),
                fechaentrega=min(plan["venta"], ahora),
                estado="entregado",
                trackingexterno=f"TRK-{PREFIJO}-{tt}-{periodo}",
            ),
        )
        for unidad in unidades[:3]:
            cargador.add(
                EnvioUnidad,
                {"idenvio": envio.idenvio, "idunidad": unidad.idunidad},
                lambda e=envio, u=unidad: EnvioUnidad(idenvio=e.idenvio, idunidad=u.idunidad),
            )

        # --- 4. Eventos, condiciones y anclaje blockchain -----------------
        for idx in range(EVENTOS_POR_MES):
            tipo = TIPOS_EVENTO[((mes - 1) * EVENTOS_POR_MES + idx) % len(TIPOS_EVENTO)]
            descripcion = f"{PREFIJO} {tenant.nombre} · {periodo} · {tipo}"
            inicio_evt = plan["compra"]
            fin_evt = plan["venta"]
            fraccion_evt = 0.20 + 0.15 * idx
            fecha_evento = clamp_no_futuro(
                inicio_evt + (fin_evt - inicio_evt) * fraccion_evt, ahora
            )
            evento = cargador.add(
                EventoTrazabilidad,
                {"descripcion": descripcion},
                lambda d=descripcion, f=fecha_evento, t=tipo: EventoTrazabilidad(
                    idtenant=tt, tipoevento=t, fechahora=f,
                    idactororigen=proveedores[0].idactor,
                    idactordestino=tiendas[0].idactor,
                    idubicacion=ubicacion.idubicacion,
                    idusuarioresponsable=idusuario,
                    descripcion=d,
                    payloadhash=sha("evento", d)[:64],
                    estadoverificacion="verificado",
                ),
            )
            eventos.append(evento)
            unidad_evento = unidades[idx % len(unidades)]
            cargador.add(
                EventoUnidad,
                {"idevento": evento.idevento, "idunidad": unidad_evento.idunidad},
                lambda e=evento, u=unidad_evento: EventoUnidad(
                    idevento=e.idevento, idunidad=u.idunidad
                ),
            )
            cargador.add(
                CondicionTransporte,
                {"idevento": evento.idevento},
                lambda e=evento, f=fecha_evento: CondicionTransporte(
                    idevento=e.idevento, temperatura=Decimal("18.50"),
                    humedad=Decimal("55.00"), presion=Decimal("1013.25"),
                    nivelvibracion=Decimal("0.30"), timestampregistro=f,
                    fuentedatos=f"SENSOR-{PREFIJO}",
                ),
            )
            payload = sha("blockchain", tt, periodo, idx)
            cargador.add(
                RegistroBlockchain,
                {"payloadhash": payload},
                lambda e=evento, p=payload, f=fecha_evento: RegistroBlockchain(
                    idevento=e.idevento, payloadhash=p, txhash="0x" + sha("tx", p),
                    blocknumber=1000000 + semilla(p) % 100000,
                    network="sepolia", chainid="11155111",
                    contractaddress="0x" + sha("contract", p)[:40],
                    fechaenvio=f, fechaconfirmacion=min(f + timedelta(minutes=2), ahora),
                    estado="confirmado", numeroconfirmaciones=12,
                ),
            )

        # --- 5. Alertas ---------------------------------------------------
        for idx in range(ALERTAS_POR_MES):
            descripcion = f"{PREFIJO} alerta {tenant.nombre} {periodo} #{idx}"
            fecha_alerta = clamp_no_futuro(
                plan["ingreso"]
                + (plan["venta"] - plan["ingreso"]) * (0.30 + 0.20 * idx),
                ahora,
            )
            resuelta = idx == 0
            alerta = cargador.add(
                Alerta,
                {"descripcion": descripcion},
                lambda d=descripcion, f=fecha_alerta, r=resuelta, i=idx: Alerta(
                    idtenant=tt,
                    idunidad=unidades[i % len(unidades)].idunidad,
                    idevento=eventos[i % len(eventos)].idevento,
                    tipoalerta=TIPOS_ALERTA[(i + mes) % len(TIPOS_ALERTA)],
                    descripcion=d, gravedad=GRAVEDADES[i % len(GRAVEDADES)],
                    fechadeteccion=f,
                    fecharesolucion=min(f + timedelta(hours=3), ahora) if r else None,
                    estado="resuelta" if r else "en_proceso",
                    idusuarioresolutor=idusuario if r else None,
                ),
            )
            if alerta_id is None:
                alerta_id = alerta.idalerta

        # --- 6. Ventas, pagos, garantias y devoluciones -------------------
        unidades_vendidas = [u for u in unidades if u.estado == "vendido"]
        cursor = 0
        for idx in range(VENTAS_POR_MES):
            cantidad = 2 if idx < 2 else 1
            asignadas = unidades_vendidas[cursor:cursor + cantidad]
            cursor += cantidad
            if not asignadas:
                break
            total = (precio_base * cantidad).quantize(Decimal("0.01"))
            fecha_venta = min(
                plan["venta"] + timedelta(minutes=idx),
                ahora - timedelta(minutes=1),
            )
            fecha_ultima_venta = fecha_venta
            venta_existente = venta_existente_por_unidad(db, asignadas[0].idunidad)
            venta = cargador.add_si_falta(
                Venta,
                venta_existente,
                lambda f=fecha_venta, t=total: Venta(
                    idtenant=tt, idcliente=consumidor.idactor,
                    fechaventa=f, total=t, estado="entregada",
                ),
            )
            ultima_venta = venta
            detalle = cargador.add(
                VentaDetalle,
                {"idventa": venta.idventa, "idvariante": asignadas[0].idvariante},
                lambda v=venta, u=asignadas[0], c=cantidad, t=total: VentaDetalle(
                    idventa=v.idventa, idvariante=u.idvariante,
                    cantidad=c, preciounitario=precio_base, subtotal=t,
                ),
            )
            for unidad in asignadas:
                cargador.add(
                    VentaUnidad,
                    {"idunidad": unidad.idunidad},
                    lambda d=detalle, u=unidad: VentaUnidad(
                        idventadetalle=d.idventadetalle, idunidad=u.idunidad
                    ),
                )
            fecha_pago = min(
                fecha_venta + timedelta(hours=2 + semilla(tt, periodo, "pgo", idx) % 3),
                ahora,
            )
            fecha_pago = max(fecha_pago, fecha_venta)
            cargador.add(
                Pago,
                {"idventa": venta.idventa},
                lambda v=venta, t=total, f=fecha_pago, i=idx: Pago(
                    idventa=v.idventa, metodopago=METODOS_PAGO[i % len(METODOS_PAGO)],
                    monto=t, fechapago=f, estado="completado",
                ),
            )

        # Una garantía por unidad vendida: así cada producto del catálogo
        # conserva métricas reales en la ficha detallada de 36 meses.
        for idx_gar, u_garantia in enumerate(unidades_vendidas):
            ini = min(plan["venta"], ahora).date()
            cargador.add(
                GarantiaUnidad,
                {"idunidad": u_garantia.idunidad},
                lambda u=u_garantia, f=ini: GarantiaUnidad(
                    idunidad=u.idunidad, fechainicio=f, fechafin=f + timedelta(days=365),
                    proveedor="Apple Inc.",
                    condiciones=f"Garantia historica {PREFIJO} {periodo}",
                ),
            )

        if estado_extra == "devuelto" and ultima_venta is not None:
            u_devuelta = next((u for u in unidades if u.estado == "devuelto"), None)
            if u_devuelta is not None:
                fecha_dev = min(fecha_ultima_venta + timedelta(days=6), ahora)
                dev = cargador.add(
                    Devolucion,
                    {"idventa": ultima_venta.idventa},
                    lambda v=ultima_venta, f=fecha_dev: Devolucion(
                        idventa=v.idventa, fechadevolucion=f,
                        motivo=("daño_transporte", "defecto_fabrica", "insatisfaccion_cliente")[tt % 3],
                        descripcion=f"{PREFIJO} devolucion {periodo}",
                        estado="procesada",
                    ),
                )
                cargador.add(
                    DevolucionUnidad,
                    {"idunidad": u_devuelta.idunidad},
                    lambda d=dev, u=u_devuelta: DevolucionUnidad(
                        iddevolucion=d.iddevolucion, idunidad=u.idunidad
                    ),
                )

        # --- 7. Documentos, bitacora y notificaciones ---------------------
        for idx in range(DOCUMENTOS_POR_MES):
            nombre = f"{PREFIJO}-DOC-{tt}-{periodo}-{idx}"
            fecha_emision = min(plan["ingreso"], ahora).date()
            unidad_doc = unidades[idx % len(unidades)]
            cargador.add(
                DocumentoUnidad,
                {"idunidad": unidad_doc.idunidad, "nombre": nombre},
                lambda u=unidad_doc, n=nombre, f=fecha_emision, i=idx: DocumentoUnidad(
                    idunidad=u.idunidad, nombre=n,
                    urlarchivo=f"https://docs.demo.local/{PREFIJO}/{n}.pdf",
                    hasharchivo=sha("doc", n), fechaemision=f,
                    fechavencimiento=f + timedelta(days=365),
                    tipodocumento=TIPOS_DOCUMENTO[i % len(TIPOS_DOCUMENTO)],
                ),
            )

        fecha_aud = clamp_no_futuro(plan["venta"], ahora)
        id_venta_aud = ultima_venta.idventa if ultima_venta is not None else None
        entidad_aud = f"{PREFIJO}-VENTA-{periodo}"
        cargador.add(
            Bitacora,
            {"idusuariotenant": ut.idusuariotenant, "accion": "POST",
             "entidad": entidad_aud},
            lambda u=ut, f=fecha_aud, iv=id_venta_aud, e=entidad_aud: Bitacora(
                idusuariotenant=u.idusuariotenant, accion="POST",
                entidad=e, identidad=iv,
                ip="127.0.0.1", fechahora=f,
            ),
        )
        fecha_not = min(fecha_aud + timedelta(hours=1), ahora)
        titulo_not = f"{PREFIJO} Resumen mensual {periodo}"
        cargador.add(
            Notificacion,
            {"idusuariotenant": ut.idusuariotenant, "titulo": titulo_not},
            lambda u=ut, t=titulo_not, f=fecha_not: Notificacion(
                idusuariotenant=u.idusuariotenant, titulo=t,
                contenido=(
                    f"Se registraron {VENTAS_POR_MES} ventas y "
                    f"{UNIDADES_POR_MES} unidades en {periodo}."
                ),
                leida=True, fechaenvio=f,
                fechalectura=min(f + timedelta(hours=2), ahora),
                enlaceaccion="/reports",
            ),
        )

        # --- 8. Sospechas (cada 3 meses) ----------------------------------
        # Se genera un reporte por unidad para que cada producto tenga
        # incidentes reales en su ficha detallada, sin romper el ticket
        # histórico ya sembrado en corridas anteriores.
        if mes % 3 == 0:
            ticket_base = f"{PREFIJO}-{tt}-{periodo}"
            for idx_rep, unidad_rep in enumerate(unidades):
                ticket = f"{ticket_base}-U{idx_rep:02d}"
                fecha_rep = clamp_no_futuro(
                    plan["venta"] + timedelta(hours=idx_rep), ahora
                )
                reporte = cargador.add(
                    ReporteSospecha,
                    {"codigoticket": ticket},
                    lambda tk=ticket, f=fecha_rep, u=unidad_rep: ReporteSospecha(
                        codigoticket=tk, idtenant=tt,
                        idunidad=u.idunidad, idusuario=idusuario,
                        tipoanomalia=TIPOS_ANOMALIA[(mes + idx_rep) % len(TIPOS_ANOMALIA)],
                        descripcion=f"{PREFIJO} reporte de sospecha {periodo} u{idx_rep}",
                        latitud=Decimal("-16.489700"), longitud=Decimal("-68.119300"),
                        estado=ESTADOS_REPORTE[(mes + idx_rep) % len(ESTADOS_REPORTE)],
                        gravedad=GRAVEDADES[(mes + idx_rep) % len(GRAVEDADES)],
                        idalerta=alerta_id, score_ml=Decimal("0.7500"),
                        sugerencia_ml="verificar", creadoen=f, actualizadoen=f,
                    ),
                )
                hash_ev = sha("evidencia", ticket)
                cargador.add(
                    ReporteSospechaEvidencia,
                    {"hashsha256": hash_ev},
                    lambda r=reporte, h=hash_ev, f=fecha_rep: ReporteSospechaEvidencia(
                        idreporte=r.idreporte,
                        nombrearchivo=f"{PREFIJO}-{ticket}.jpg",
                        tipomime="image/jpeg", tamanobytes=102400,
                        urlalmacenamiento=f"https://storage.demo.local/{PREFIJO}/{ticket}.jpg",
                        hashsha256=h, creadoen=f,
                    ),
                )

        # --- 9. Cuotas y facturacion --------------------------------------
        fecha_uso = min(fecha_aud, ahora)
        inicio_periodo = datetime(anio, mes, 1)
        fin_periodo = datetime(anio + mes // 12, mes % 12 + 1, 1)
        reportes_periodo = int(
            db.execute(
                select(func.count(Bitacora.idbitacora))
                .join(UsuarioTenant, UsuarioTenant.idusuariotenant == Bitacora.idusuariotenant)
                .where(
                    UsuarioTenant.idtenant == tt,
                    Bitacora.entidad.in_(["Reports", "Ai"]),
                    Bitacora.fechahora >= inicio_periodo,
                    Bitacora.fechahora < fin_periodo,
                )
            ).scalar()
            or 0
        )
        uso_usuarios = (
            db.execute(
                select(func.count(func.distinct(User.idusuario)))
                .join(UsuarioTenant, UsuarioTenant.idusuario == User.idusuario)
                .where(UsuarioTenant.idtenant == tt, User.activo.is_(True))
            ).scalar()
            or len(usuarios_ut)
        )
        uso_unidades = (
            db.execute(
                select(func.count(UnidadProducto.idunidad)).where(
                    UnidadProducto.idtenant == tt,
                    UnidadProducto.fechaingreso >= inicio_periodo,
                    UnidadProducto.fechaingreso < fin_periodo,
                )
            ).scalar()
            or 0
        )
        cargador.add(
            UsoPlan,
            {"idtenant": tt, "periodo": periodo},
            lambda t_=tt, p=periodo, f=fecha_uso, uu=uso_unidades, uac=uso_usuarios, rp=reportes_periodo: UsoPlan(
                idtenant=t_, periodo=p, reportesgenerados=rp,
                unidadesregistradas=uu, usuariosactivos=uac,
                actualizadoen=f,
            ),
        )
        if monto_factura > 0:
            numero_factura = f"FAC-{PREFIJO}-{tt:02d}-{periodo.replace('-', '')}"
            emision = min(dia_en_mes(anio, mes, semilla(tt, periodo, "fac"), min_dia=15), ahora)
            factura = cargador.add(
                Factura,
                {"idtenant": tt, "numero": numero_factura},
                lambda n=numero_factura, e=emision, m=monto_factura: Factura(
                    idtenant=tt,
                    idsuscripcion=suscripcion.idsuscripcion if suscripcion else None,
                    numero=n, fechaemision=e, fechavencimiento=e + timedelta(days=30),
                    monto=m, moneda="USD", estado="pagada",
                ),
            )
            cargador.add(
                FacturaDetalle,
                {"idfactura": factura.idfactura, "concepto": "Suscripcion mensual"},
                lambda f_=factura, m=monto_factura: FacturaDetalle(
                    idfactura=f_.idfactura, concepto="Suscripcion mensual",
                    cantidad=1, preciounitario=m, subtotal=m,
                ),
            )
            cargador.add(
                Cobro,
                {"idfactura": factura.idfactura, "fechacobro": min(emision + timedelta(days=5), ahora)},
                lambda f_=factura, e=emision, m=monto_factura: Cobro(
                    idfactura=f_.idfactura, fechacobro=min(e + timedelta(days=5), ahora),
                    monto=m, metodopago="transferencia",
                    referencia=f"TRX-{PREFIJO}-{tt}-{periodo}",
                    estado="completado",
                ),
            )

    _crear_compras_pendientes(
        db, cargador, tenant, ahora, variantes, proveedores, precio_base
    )
    poblar_senal_comercial_top10(
        db, cargador, tenant, ahora, variantes,
        ubicacion, tiendas, proveedores, transportistas, idusuario,
    )


def _crear_compras_pendientes(
    db: Any,
    cargador: Cargador,
    tenant: Tenant,
    ahora: datetime,
    variantes: List[int],
    proveedores: List[ActorCadena],
    precio_base: Decimal,
    cantidad: int = 2,
) -> None:
    """Deja 2 compras en estado ``pendiente`` por empresa (CU-011).

    Se usan claves naturales propias (``OC-PEND-*``) para que la re-ejecucion
    sea idempotente y no colisione con las ordenes mensuales ``OC-HIST-*``.
    """
    tt = tenant.idtenant
    if not variantes:
        return
    for idx in range(cantidad):
        numero = f"OC-PEND-{PREFIJO}-{tt:02d}-{idx + 1:02d}"
        fecha_compra = (ahora - timedelta(days=idx + 1, hours=idx)).date()
        compra = cargador.add(
            Compra,
            {"numeroorden": numero},
            lambda n=numero, f=fecha_compra: Compra(
                idtenant=tt,
                idproveedor=proveedores[0].idactor,
                numeroorden=n,
                fechacompra=f,
                totalusd=(precio_base * Decimal("4.00")).quantize(Decimal("0.01")),
                estado="pendiente",
            ),
        )
        for idvariante in variantes[:2]:
            costo = (precio_base * Decimal("0.6")).quantize(Decimal("0.01"))
            cargador.add(
                CompraDetalle,
                {"idcompra": compra.idcompra, "idvariante": idvariante},
                lambda c=compra, v=idvariante, co=costo: CompraDetalle(
                    idcompra=c.idcompra,
                    idvariante=v,
                    cantidad=2,
                    costounitariousd=co,
                    subtotalusd=(co * 2).quantize(Decimal("0.01")),
                ),
            )


def seleccionar_variantes_top10(
    db: Any,
    idtenant: int,
    variantes_base: List[int],
    limite: int = PRODUCTOS_EXTRA_POR_TENANT,
) -> List[Tuple[int, int, Decimal]]:
    """Devuelve una variante activa por producto distinto del tenant.

    Se excluyen los productos ya sembrados por el bloque HIST (las tres
    primeras variantes), de modo que el bloque suplementario añade señal
    comercial a productos nuevos y el ``top 10`` del asistente se llene
    aunque el catálogo del tenant tenga exactamente 10 productos.
    """
    ids_base: set = set()
    if variantes_base:
        ids_base = set(
            db.execute(
                select(VarianteProducto.idproducto).where(
                    VarianteProducto.idvariante.in_(variantes_base)
                )
            ).scalars().all()
        )

    filas = db.execute(
        select(
            VarianteProducto.idvariante,
            VarianteProducto.idproducto,
            CatalogoTenant.precioventa,
        )
        .join(CatalogoTenant, CatalogoTenant.idvariante == VarianteProducto.idvariante)
        .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
        .where(
            CatalogoTenant.idtenant == idtenant,
            CatalogoTenant.activo.is_(True),
            # Los productos genericos del seed canonico no tienen ficha
            # recognizable; se priorizan los nombres reales del catalogo.
            Producto.nombre.notilike("Producto Tenant %"),
        )
        .order_by(Producto.nombre, VarianteProducto.idvariante)
    ).all()

    elegidas: List[Tuple[int, int, Decimal]] = []
    vistos = set(ids_base)
    for idvariante, idproducto, precio in filas:
        if idproducto in vistos:
            continue
        vistos.add(idproducto)
        precio_final = Decimal(str(precio)) if precio else Decimal("1200.00")
        elegidas.append((idvariante, idproducto, precio_final))
        if len(elegidas) >= limite:
            break
    return elegidas


def poblar_senal_comercial_top10(
    db: Any,
    cargador: Cargador,
    tenant: Tenant,
    ahora: datetime,
    variantes_base: List[int],
    ubicacion: Ubicacion,
    tiendas: List[ActorCadena],
    proveedores: List[ActorCadena],
    transportistas: List[ActorCadena],
    idusuario: int,
) -> None:
    """Señal comercial suplementaria con claves ``HSALE`` (idempotente).

    El bloque HIST original sólo vendía sobre 3 variantes, por lo que un
    ``top 10`` por período devolvía 6 filas. Aquí se generan ventas físicas
    y registradas para hasta 10 productos adicionales por tenant en cada
    mes del rango, con QR, eventos anclados, alertas, garantías e
    incidentes para que la ficha de cualquiera de ellos tenga métricas
    reales y no aparezcan ceros.
    """
    tt = tenant.idtenant
    elegidas = seleccionar_variantes_top10(db, tt, variantes_base)
    if not elegidas:
        print(f"  [OMITIR] tenant {tt}: sin productos adicionales para el top 10")
        return

    # Un cliente por producto: ``Venta`` no tiene numero propio y su clave
    # natural es (idcliente, fechaventa). Así cada línea tiene su propia
    # cabecera y el ``total`` coincide con su detalle.
    consumidores_extra = [
        cargador.add(
            ActorCadena,
            {"idtenant": tt, "nombre": f"CONSUMIDOR TOP10 {tenant.nombre} P{idx:02d}"},
            lambda i=idx: ActorCadena(
                idtenant=tt,
                nombre=f"CONSUMIDOR TOP10 {tenant.nombre} P{i:02d}",
                nit=f"{PREFIJO_EXTRA}-{tt}-{i:02d}",
                email=f"top10{tt}p{i:02d}@demo.local",
                tipoactor="CONSUMIDOR",
            ),
        )
        for idx in range(len(elegidas))
    ]

    for desplazamiento in range(-(MESES - 1), 1):
        anio, mes = anio_mes(ahora, desplazamiento)
        periodo = f"{anio:04d}-{mes:02d}"
        plan = plan_etapas(anio, mes, ahora=ahora, jitter=f"{PREFIJO_EXTRA}-{tt}-{periodo}")

        for idx, (idvariante, _idproducto, precio) in enumerate(elegidas):
            clave = f"{PREFIJO_EXTRA}-{tt:02d}-{periodo.replace('-', '')}-P{idx:02d}"
            serie = f"{clave}-V"
            uuid_publico = sha("uuid", serie)
            token = f"{PREFIJO_EXTRA.lower()}-{tt}-{periodo}-{idx:02d}"
            fecha_ingreso = plan["ingreso"] + timedelta(minutes=idx)
            fecha_venta = min(
                plan["venta"] + timedelta(minutes=idx), ahora - timedelta(minutes=1)
            )
            fecha_pago = max(
                fecha_venta,
                min(fecha_venta + timedelta(hours=2), ahora),
            )
            fecha_evento = fecha_venta
            fecha_alerta = clamp_no_futuro(
                plan["ingreso"]
                + (plan["venta"] - plan["ingreso"]) * 0.40,
                ahora,
            )
            fecha_qr = min(
                plan["qr"] + timedelta(minutes=idx),
                plan["envio"] - timedelta(minutes=1),
            )
            if fecha_ingreso >= fecha_qr:
                fecha_ingreso = fecha_qr - timedelta(minutes=1)
            total_precio = precio.quantize(Decimal("0.01"))

            # --- Unidad vendida (inventario) y, a veces, stock disponible ---
            imei1_v, imei2_v = generar_par_imei(serie)
            unidad = cargador.add(
                UnidadProducto,
                {"numeroserie": serie},
                lambda s=serie, v=idvariante, u=uuid_publico, fi=fecha_ingreso, fv=fecha_venta, im1=imei1_v, im2=imei2_v: UnidadProducto(
                    idtenant=tt, idvariante=v, numeroserie=s,
                    imei1=im1, imei2=im2, uuidpublico=u,
                    idcustodioactual=tiendas[0].idactor,
                    idubicacionactual=ubicacion.idubicacion,
                    estado="vendido", fechaingreso=fi, fechaventa=fv,
                ),
            )
            if mes % 3 == 0:
                serie_disponible = f"{clave}-D"
                imei1_d, imei2_d = generar_par_imei(serie_disponible)
                cargador.add(
                    UnidadProducto,
                    {"numeroserie": serie_disponible},
                    lambda s=serie_disponible, v=idvariante, fi=fecha_ingreso, im1=imei1_d, im2=imei2_d: UnidadProducto(
                        idtenant=tt, idvariante=v, numeroserie=s,
                        imei1=im1, imei2=im2, uuidpublico=sha("uuid", s),
                        idcustodioactual=tiendas[0].idactor,
                        idubicacionactual=ubicacion.idubicacion,
                        estado="disponible", fechaingreso=fi,
                    ),
                )

            # --- QR y consulta pública ------------------------------------
            qr = cargador.add(
                CodigoQR,
                {"tokenpublico": token},
                lambda tkn=token, fq=fecha_qr, u=unidad: CodigoQR(
                    idunidad=u.idunidad, tokenpublico=tkn,
                    url=f"https://blockchain-production-8de2.up.railway.app/trace/{u.uuidpublico}",
                    fechageneracion=fq, activo=True,
                ),
            )
            fecha_consulta = min(fecha_qr + timedelta(hours=1), ahora)
            cargador.add(
                ConsultaTrazabilidad,
                {"idcodigoqr": qr.idcodigoqr},
                lambda c=qr, f=fecha_consulta: ConsultaTrazabilidad(
                    idcodigoqr=c.idcodigoqr, fechahora=f,
                    ip="190.2.11.11", paisaproximado="BO",
                    useragent="DemoApp/1.0 (top10 historico)",
                ),
            )

            # --- Venta registrada, detalle, asignación y pago --------------
            consumidor = consumidores_extra[idx]
            venta_existente = venta_existente_por_unidad(db, unidad.idunidad)
            venta = cargador.add_si_falta(
                Venta,
                venta_existente,
                lambda f=fecha_venta, t=total_precio, c=consumidor: Venta(
                    idtenant=tt, idcliente=c.idactor, fechaventa=f,
                    total=t, estado="entregada",
                ),
            )
            detalle = cargador.add(
                VentaDetalle,
                {"idventa": venta.idventa, "idvariante": idvariante},
                lambda v=venta, iv=idvariante, t=total_precio: VentaDetalle(
                    idventa=v.idventa, idvariante=iv,
                    cantidad=1, preciounitario=t, subtotal=t,
                ),
            )
            cargador.add(
                VentaUnidad,
                {"idunidad": unidad.idunidad},
                lambda d=detalle, u=unidad: VentaUnidad(
                    idventadetalle=d.idventadetalle, idunidad=u.idunidad
                ),
            )
            cargador.add(
                Pago,
                {"idventa": venta.idventa},
                lambda v=venta, t=total_precio, f=fecha_pago, i=idx: Pago(
                    idventa=v.idventa, metodopago=METODOS_PAGO[i % len(METODOS_PAGO)],
                    monto=t, fechapago=f, estado="completado",
                ),
            )

            # --- Evento de venta, condición y anclaje blockchain -----------
            descripcion_evento = f"{PREFIJO_EXTRA} venta tenant {tt} {periodo} p{idx:02d}"
            evento = cargador.add(
                EventoTrazabilidad,
                {"descripcion": descripcion_evento},
                lambda d=descripcion_evento, f=fecha_evento, iv=idusuario: EventoTrazabilidad(
                    idtenant=tt, tipoevento="venta", fechahora=f,
                    idactororigen=proveedores[0].idactor,
                    idactordestino=tiendas[0].idactor,
                    idubicacion=ubicacion.idubicacion,
                    idusuarioresponsable=iv, descripcion=d,
                    payloadhash=sha("evento", d)[:64],
                    estadoverificacion="verificado",
                ),
            )
            cargador.add(
                EventoUnidad,
                {"idevento": evento.idevento, "idunidad": unidad.idunidad},
                lambda e=evento, u=unidad: EventoUnidad(
                    idevento=e.idevento, idunidad=u.idunidad
                ),
            )
            cargador.add(
                CondicionTransporte,
                {"idevento": evento.idevento},
                lambda e=evento, f=fecha_evento: CondicionTransporte(
                    idevento=e.idevento, temperatura=Decimal("19.20"),
                    humedad=Decimal("53.00"), presion=Decimal("1012.80"),
                    nivelvibracion=Decimal("0.25"), timestampregistro=f,
                    fuentedatos=f"SENSOR-{PREFIJO_EXTRA}",
                ),
            )
            payload = sha("blockchain", PREFIJO_EXTRA, tt, periodo, idx)
            cargador.add(
                RegistroBlockchain,
                {"payloadhash": payload},
                lambda e=evento, p=payload, f=fecha_evento: RegistroBlockchain(
                    idevento=e.idevento, payloadhash=p, txhash="0x" + sha("tx", p),
                    blocknumber=2000000 + semilla(p) % 100000,
                    network="sepolia", chainid="11155111",
                    contractaddress="0x" + sha("contract", p)[:40],
                    fechaenvio=f, fechaconfirmacion=min(f + timedelta(minutes=2), ahora),
                    estado="confirmado", numeroconfirmaciones=12,
                ),
            )

            # --- Alerta y garantía por unidad ------------------------------
            descripcion_alerta = f"{PREFIJO_EXTRA} alerta tenant {tt} {periodo} p{idx:02d}"
            alerta = cargador.add(
                Alerta,
                {"descripcion": descripcion_alerta},
                lambda d=descripcion_alerta, f=fecha_alerta, u=unidad, e=evento, i=idx: Alerta(
                    idtenant=tt, idunidad=u.idunidad, idevento=e.idevento,
                    tipoalerta=TIPOS_ALERTA[(i + mes) % len(TIPOS_ALERTA)],
                    descripcion=d, gravedad=GRAVEDADES[i % len(GRAVEDADES)],
                    fechadeteccion=f,
                    fecharesolucion=f + timedelta(hours=2) if i % 2 == 0 else None,
                    estado="resuelta" if i % 2 == 0 else "en_proceso",
                    idusuarioresolutor=idusuario if i % 2 == 0 else None,
                ),
            )
            cargador.add(
                GarantiaUnidad,
                {"idunidad": unidad.idunidad},
                lambda u=unidad, f=fecha_venta: GarantiaUnidad(
                    idunidad=u.idunidad, fechainicio=f.date(),
                    fechafin=f.date() + timedelta(days=365),
                    proveedor="Apple Inc.",
                    condiciones=f"Garantia historica {PREFIJO_EXTRA} {periodo}",
                ),
            )

            # --- Devolución y documento (cadencia bimensual) ---------------
            if mes % 6 == 0:
                fecha_dev = min(fecha_venta + timedelta(days=6), ahora)
                devolucion = cargador.add(
                    Devolucion,
                    {"idventa": venta.idventa},
                    lambda v=venta, f=fecha_dev, p=periodo: Devolucion(
                        idventa=v.idventa, fechadevolucion=f,
                        motivo=("daño_transporte", "defecto_fabrica", "producto_incorrecto")[idx % 3],
                        descripcion=f"{PREFIJO_EXTRA} devolucion {p}",
                        estado="procesada",
                    ),
                )
                cargador.add(
                    DevolucionUnidad,
                    {"idunidad": unidad.idunidad},
                    lambda d=devolucion, u=unidad: DevolucionUnidad(
                        iddevolucion=d.iddevolucion, idunidad=u.idunidad
                    ),
                )
                nombre_doc = f"{PREFIJO_EXTRA}-DOC-{tt}-{periodo}-P{idx:02d}"
                fecha_doc = min(plan["ingreso"], ahora).date()
                cargador.add(
                    DocumentoUnidad,
                    {"idunidad": unidad.idunidad, "nombre": nombre_doc},
                    lambda u=unidad, n=nombre_doc, f=fecha_doc, i=idx: DocumentoUnidad(
                        idunidad=u.idunidad, nombre=n,
                        urlarchivo=f"https://docs.demo.local/{PREFIJO_EXTRA}/{n}.pdf",
                        hasharchivo=sha("doc", n), fechaemision=f,
                        fechavencimiento=f + timedelta(days=365),
                        tipodocumento=TIPOS_DOCUMENTO[i % len(TIPOS_DOCUMENTO)],
                    ),
                )

            # --- Reporte de sospecha con evidencia (cada 3 meses) ----------
            if mes % 3 == 0:
                ticket = f"{PREFIJO_EXTRA}-{tt}-{periodo}-P{idx:02d}"
                fecha_reporte = clamp_no_futuro(
                    fecha_venta + timedelta(hours=1 + idx), ahora
                )
                reporte = cargador.add(
                    ReporteSospecha,
                    {"codigoticket": ticket},
                    lambda tk=ticket, f=fecha_reporte, u=unidad, a=alerta, i=idx: ReporteSospecha(
                        codigoticket=tk, idtenant=tt, idunidad=u.idunidad,
                        idusuario=idusuario,
                        tipoanomalia=TIPOS_ANOMALIA[(mes + i) % len(TIPOS_ANOMALIA)],
                        descripcion=f"{PREFIJO_EXTRA} reporte {periodo} p{i:02d}",
                        latitud=Decimal("-16.489700"), longitud=Decimal("-68.119300"),
                        estado=ESTADOS_REPORTE[(mes + i) % len(ESTADOS_REPORTE)],
                        gravedad=GRAVEDADES[(mes + i) % len(GRAVEDADES)],
                        idalerta=a.idalerta, score_ml=Decimal("0.6800"),
                        sugerencia_ml="verificar", creadoen=f, actualizadoen=f,
                    ),
                )
                hash_evidencia = sha("evidencia", PREFIJO_EXTRA, ticket)
                cargador.add(
                    ReporteSospechaEvidencia,
                    {"hashsha256": hash_evidencia},
                    lambda r=reporte, h=hash_evidencia, f=fecha_reporte, tk=ticket: ReporteSospechaEvidencia(
                        idreporte=r.idreporte, nombrearchivo=f"{tk}.jpg",
                        tipomime="image/jpeg", tamanobytes=98304,
                        urlalmacenamiento=f"https://storage.demo.local/{PREFIJO_EXTRA}/{tk}.jpg",
                        hashsha256=h, creadoen=f,
                    ),
                )

        # Devoluciones para los 3 productos del bloque HIST. Sin esto, las
        # fichas de esos productos mostraban 0 devoluciones aunque tuvieran
        # ventas reales en el mismo periodo.
        if mes % 6 == 0 and variantes_base:
            inicio_mes = datetime(anio, mes, 1)
            fin_mes = datetime(anio + mes // 12, mes % 12 + 1, 1)
            unidades_base = db.execute(
                select(UnidadProducto).where(
                    UnidadProducto.idtenant == tt,
                    UnidadProducto.idvariante.in_(variantes_base),
                    UnidadProducto.estado == "vendido",
                    UnidadProducto.fechaventa >= inicio_mes,
                    UnidadProducto.fechaventa < fin_mes,
                )
            ).scalars().all()
            for unidad_base in unidades_base:
                venta_base = db.execute(
                    select(Venta)
                    .join(VentaDetalle, VentaDetalle.idventa == Venta.idventa)
                    .where(
                        Venta.idtenant == tt,
                        VentaDetalle.idvariante == unidad_base.idvariante,
                        Venta.fechaventa >= inicio_mes,
                        Venta.fechaventa < fin_mes,
                    )
                ).scalars().first()
                if venta_base is None:
                    continue
                fecha_devolucion = min(
                    venta_base.fechaventa + timedelta(hours=2), ahora
                )
                devolucion_base = cargador.add(
                    Devolucion,
                    {"idventa": venta_base.idventa},
                    lambda v=venta_base, f=fecha_devolucion, p=periodo: Devolucion(
                        idventa=v.idventa, fechadevolucion=f,
                        motivo="daño_transporte",
                        descripcion=f"{PREFIJO_EXTRA} devolucion base {p}",
                        estado="procesada",
                    ),
                )
                cargador.add(
                    DevolucionUnidad,
                    {"idunidad": unidad_base.idunidad},
                    lambda d=devolucion_base, u=unidad_base: DevolucionUnidad(
                        iddevolucion=d.iddevolucion, idunidad=u.idunidad
                    ),
                )


def main(argv=None, *, meses: Optional[int] = None, manifest: Optional[str] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Simula sin escribir en la BD")
    parser.add_argument(
        "--reset-history", action="store_true",
        help="Borra solo el historial generado por este script",
    )
    parser.add_argument("--meses", type=int, default=None, help="Cantidad de meses a poblar")
    parser.add_argument("--manifest", default=None, help="Ruta del manifest a utilizar")
    args = parser.parse_args(argv)

    global MESES, MANIFEST
    if args.meses is not None:
        MESES = args.meses
    elif meses is not None:
        MESES = meses
    if args.manifest:
        MANIFEST = Path(args.manifest)
    elif manifest:
        MANIFEST = Path(manifest)

    db = SessionLocal()
    try:
        if args.reset_history:
            print("== RESET HISTORICO ==")
            reset_historial(db)
            return 0

        print(f"== POBLADO HISTORICO {MESES} MESES ==")
        print(f"Modo: {'DRY-RUN (sin escritura)' if args.dry_run else 'ESCRITURA'}")
        ahora = get_bolivia_now()
        periodos = [anio_mes(ahora, d) for d in range(-(MESES - 1), 1)]
        print("Periodos: " + ", ".join(f"{a:04d}-{m:02d}" for a, m in periodos))

        tenants = db.execute(
            select(Tenant).where(Tenant.nit != "000000000").order_by(Tenant.idtenant)
        ).scalars().all()
        cargador = Cargador(db, args.dry_run)
        for tenant in tenants:
            print(f"\n-> tenant {tenant.idtenant}: {tenant.nombre}")
            poblar_tenant(db, cargador, tenant, ahora)

        print("\n== RESUMEN ==")
        print(cargador.resumen())

        if args.dry_run:
            db.rollback()
            print("\nDRY-RUN finalizado: rollback ejecutado, la BD no cambio.")
            return 0

        sincronizar_secuencias(db)
        db.commit()
        guardar_manifest(cargador.ids)
        print("\nPoblado historico completado y confirmado.")
        return 0
    except Exception as exc:
        db.rollback()
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        traceback.print_exc()
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
