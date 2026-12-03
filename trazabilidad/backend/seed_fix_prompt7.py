"""Saneamiento de fechas futuras y orden logico en datos sembrados (Prompt 7).

Objetivos:
  * Ninguna fecha operativa (eventos, ventas, pagos, recepciones, QR, envios,
    alertas, bitacora) queda despues de ``get_bolivia_now()``.
  * Las cadenas de los seeds ``HIST``, ``HSALE`` y ``DEMO`` respetan el orden
    compra < recepcion < ingreso < QR < envio < venta.
  * Los IMEI de las unidades sembradas son Luhn-validos y ``imei2`` difiere de
    ``imei1`` compartiendo TAC/serie (corrige los seeds antiguos sin Luhn).

Es idempotente: re-ejecutarlo recalcula las mismas fechas canonicas.

Uso:
    python seed_fix_prompt7.py --dry-run
    python seed_fix_prompt7.py --apply
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import or_, select

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.models.cu005_bitacora.bitacora import Bitacora
from app.models.cu005_bitacora.notification import Notificacion
from app.packages.p2_catalogo.models.cu010_ordenes_compra.purchase import Compra
from app.packages.p2_catalogo.models.cu012_recepciones.reception import RecepcionCompra
from app.packages.p4_trazabilidad.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p4_trazabilidad.models.cu016_codigos_qr.qr_code import CodigoQR
from app.packages.p4_trazabilidad.models.cu018_trazabilidad.consulta_trazabilidad import ConsultaTrazabilidad
from app.packages.p4_trazabilidad.models.cu019_envios_logisticos.shipment import Envio
from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import (
    Alerta,
    EventoTrazabilidad,
)
from app.packages.p4_trazabilidad.models.cu023_reporte_sospecha.suspicion_report import (
    ReporteSospecha,
)
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from app.packages.p5_comercial.models.cu027_pagos.pago import Pago
from app.packages.p5_comercial.models.cu029_devoluciones.devolucion import Devolucion
from app.packages.p5_comercial.models.cu032_documentos_unidad.documento_unidad import DocumentoUnidad
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import RegistroBlockchain
from seed_date_utils import generar_par_imei, imei_valido, plan_etapas

RE_HIST = re.compile(r"^HIST-(\d{1,6})-(\d{4})(\d{2})-")
RE_HSALE = re.compile(r"^HSALE-(\d{1,6})-(\d{4})(\d{2})-")
RE_DEMO = re.compile(r"^DEMO-")

# Columnas operativas que jamas deben quedar en el futuro. Las fechas de
# vigencia (garantia, suscripcion, vencimiento documental) se excluyen a
# proposito porque representan ventanas futuras validas.
CAMPOS_DATETIME = [
    (EventoTrazabilidad, "fechahora"),
    (RegistroBlockchain, "fechaenvio"),
    (RegistroBlockchain, "fechaconfirmacion"),
    (Alerta, "fechadeteccion"),
    (Alerta, "fecharesolucion"),
    (ConsultaTrazabilidad, "fechahora"),
    (UnidadProducto, "fechaingreso"),
    (UnidadProducto, "fechaventa"),
    (CodigoQR, "fechageneracion"),
    (Venta, "fechaventa"),
    (Pago, "fechapago"),
    (Devolucion, "fechadevolucion"),
    (Envio, "fechasalida"),
    (Envio, "fechaestimada"),
    (Envio, "fechaentrega"),
    (RecepcionCompra, "fecharecepcion"),
    (Bitacora, "fechahora"),
    (Notificacion, "fechaenvio"),
    (Notificacion, "fechalectura"),
    (ReporteSospecha, "creadoen"),
    (ReporteSospecha, "actualizadoen"),
]

CAMPOS_DATE = [
    (Compra, "fechacompra"),
    (DocumentoUnidad, "fechaemision"),
]


def _periodo_de_serie(numeroserie: str) -> Optional[Tuple[int, int, int, str]]:
    """Devuelve (tenant, anio, mes, prefijo) o ``None`` si no es del seed."""
    for prefijo, patron in (("HIST", RE_HIST), ("HSALE", RE_HSALE)):
        match = patron.match(numeroserie or "")
        if match:
            tenant = int(match.group(1))
            anio = int(match.group(2))
            mes = int(match.group(3))
            if 1 <= mes <= 12:
                return tenant, anio, mes, prefijo
    return None


def _venta_de_unidad(db, idunidad: int) -> Optional[Venta]:
    idventa = db.execute(
        select(VentaDetalle.idventa)
        .join(VentaUnidad, VentaUnidad.idventadetalle == VentaDetalle.idventadetalle)
        .where(VentaUnidad.idunidad == idunidad)
        .limit(1)
    ).scalar()
    return db.get(Venta, idventa) if idventa else None


def _reubicar_venta(
    db,
    venta: Venta,
    objetivo: datetime,
    ahora: datetime,
    resumen: Dict[str, int],
    pagos: Optional[Dict[int, List[Pago]]] = None,
    devoluciones: Optional[Dict[int, List[Devolucion]]] = None,
) -> None:
    objetivo = min(objetivo, ahora - timedelta(minutes=1))
    if venta.fechaventa != objetivo:
        venta.fechaventa = objetivo
        resumen["ventas_reubicadas"] += 1

    if pagos is None:
        pagos_venta = db.execute(
            select(Pago).where(Pago.idventa == venta.idventa).order_by(Pago.idpago)
        ).scalars().all()
    else:
        pagos_venta = pagos.get(venta.idventa, [])
    for idx, pago in enumerate(pagos_venta):
        fechapago = min(objetivo + timedelta(hours=2 + idx), ahora)
        if fechapago < objetivo:
            fechapago = objetivo
        if pago.fechapago != fechapago:
            pago.fechapago = fechapago
            resumen["pagos_reubicados"] += 1

    if devoluciones is None:
        devs = db.execute(
            select(Devolucion).where(Devolucion.idventa == venta.idventa)
        ).scalars().all()
    else:
        devs = devoluciones.get(venta.idventa, [])
    for dev in devs:
        fecha_dev = min(objetivo + timedelta(days=6), ahora)
        if dev.fechadevolucion != fecha_dev:
            dev.fechadevolucion = fecha_dev
            resumen["devoluciones_reubicadas"] += 1


def _sanear_futuros(db, ahora: datetime, resumen: Dict[str, int]) -> None:
    tope = ahora - timedelta(minutes=1)
    for modelo, campo in CAMPOS_DATETIME:
        columna = getattr(modelo, campo)
        registros = db.execute(
            select(modelo).where(columna.isnot(None), columna > ahora)
        ).scalars().all()
        for registro in registros:
            setattr(registro, campo, tope)
            resumen["fechas_futuras_corregidas"] += 1

    for modelo, campo in CAMPOS_DATE:
        columna = getattr(modelo, campo)
        registros = db.execute(
            select(modelo).where(columna.isnot(None), columna > ahora.date())
        ).scalars().all()
        for registro in registros:
            setattr(registro, campo, ahora.date())
            resumen["fechas_futuras_corregidas"] += 1


def _sanear_imeis(
    db,
    unidades: Iterable[UnidadProducto],
    resumen: Dict[str, int],
    vistos: Optional[set] = None,
) -> None:
    if vistos is None:
        vistos = set()
    for unidad in unidades:
        actuales = {unidad.imei1, unidad.imei2}
        if (
            imei_valido(unidad.imei1)
            and imei_valido(unidad.imei2)
            and unidad.imei1 != unidad.imei2
            and unidad.imei1[:8] == unidad.imei2[:8]
            and not (actuales & vistos)
        ):
            vistos.update(actuales)
            continue
        base = unidad.numeroserie or f"unit-{unidad.idunidad}"
        imei1, imei2 = generar_par_imei(base)
        intento = 0
        while {imei1, imei2} & vistos:
            intento += 1
            imei1, imei2 = generar_par_imei(f"{base}|{intento}")
        vistos.update({imei1, imei2})
        unidad.imei1 = imei1
        unidad.imei2 = imei2
        resumen["imeis_corregidos"] += 1


def _sanear_qr(
    db,
    unidad: UnidadProducto,
    objetivo: datetime,
    ahora: datetime,
    resumen: Dict[str, int],
    codigos: Optional[List[CodigoQR]] = None,
) -> None:
    if codigos is None:
        codigos = db.execute(
            select(CodigoQR).where(CodigoQR.idunidad == unidad.idunidad)
        ).scalars().all()
    if not codigos:
        return
    objetivo = min(objetivo, ahora - timedelta(minutes=1))
    ingreso = unidad.fechaingreso or objetivo
    if objetivo <= ingreso:
        objetivo = min(ingreso + timedelta(minutes=5), ahora - timedelta(minutes=1))
    for codigo in codigos:
        if codigo.fechageneracion != objetivo:
            codigo.fechageneracion = objetivo
            resumen["qrs_reubicados"] += 1


def _sanear_recepciones(db, ahora: datetime, resumen: Dict[str, int]) -> None:
    """Garantiza que la recepcion sea posterior a la fecha de la compra."""
    tope = ahora - timedelta(minutes=1)
    filas = db.execute(
        select(RecepcionCompra, Compra)
        .join(Compra, Compra.idcompra == RecepcionCompra.idcompra)
        .order_by(RecepcionCompra.idrecepcion)
    ).all()
    for recepcion, compra in filas:
        if recepcion.fecharecepcion is None or compra.fechacompra is None:
            continue
        base = datetime.combine(compra.fechacompra, datetime.min.time())
        if recepcion.fecharecepcion > base:
            continue
        objetivo = min(base + timedelta(days=1), tope)
        if objetivo > base:
            recepcion.fecharecepcion = objetivo
            resumen["recepciones_reubicadas"] += 1


def _sanear_unidad_generica(
    db,
    unidad: UnidadProducto,
    ahora: datetime,
    resumen: Dict[str, int],
    *,
    ventas: Optional[Dict[int, Venta]] = None,
    venta_por_unidad: Optional[Dict[int, int]] = None,
    pagos: Optional[Dict[int, List[Pago]]] = None,
    devoluciones: Optional[Dict[int, List[Devolucion]]] = None,
    qrs: Optional[Dict[int, List[CodigoQR]]] = None,
) -> None:
    """Ordena ingreso < QR < venta para unidades de cualquier seed."""
    tope = ahora - timedelta(minutes=1)
    if ventas is not None and venta_por_unidad is not None:
        idventa = venta_por_unidad.get(unidad.idunidad)
        venta = ventas.get(idventa) if idventa else None
    else:
        venta = _venta_de_unidad(db, unidad.idunidad)
    venta_dt = (venta.fechaventa if venta is not None else None) or unidad.fechaventa
    if venta_dt is not None and venta_dt > tope:
        venta_dt = tope

    if unidad.fechaingreso is not None:
        ingreso = unidad.fechaingreso
    elif venta_dt is not None:
        # Sin fecha de ingreso: se infiere unos dias antes de la venta para no
        # mover ventas historicas validas hacia la fecha actual.
        ingreso = venta_dt - timedelta(days=5)
    else:
        ingreso = tope - timedelta(days=30)
    ingreso = min(ingreso, tope - timedelta(minutes=2))

    if venta_dt is not None and venta_dt <= ingreso + timedelta(minutes=1):
        candidata = ingreso + timedelta(minutes=10)
        if candidata <= tope:
            venta_dt = candidata
        else:
            ingreso = tope - timedelta(minutes=15)
            venta_dt = tope
    if ingreso != unidad.fechaingreso:
        unidad.fechaingreso = ingreso
        resumen["ingresos_reubicados"] += 1

    if venta_dt is not None:
        if venta is not None and venta.fechaventa != venta_dt:
            _reubicar_venta(
                db, venta, venta_dt, ahora, resumen, pagos=pagos, devoluciones=devoluciones
            )
            venta_dt = venta.fechaventa
        if unidad.fechaventa != venta_dt:
            unidad.fechaventa = venta_dt
            resumen["unidades_venta_reubicadas"] += 1

    codigos = qrs.get(unidad.idunidad, []) if qrs is not None else None
    if codigos is None:
        codigos = db.execute(
            select(CodigoQR).where(CodigoQR.idunidad == unidad.idunidad)
        ).scalars().all()
    for codigo in codigos:
        generado = codigo.fechageneracion
        if (
            generado is not None
            and generado > ingreso
            and generado <= tope
            and (venta_dt is None or generado < venta_dt)
        ):
            continue
        if venta_dt is not None:
            maximo = min(venta_dt, tope) - timedelta(seconds=30)
            minimo = ingreso + timedelta(seconds=30)
            objetivo = max(minimo, min(maximo, ingreso + timedelta(minutes=5)))
        else:
            objetivo = min(ingreso + timedelta(minutes=5), tope)
        codigo.fechageneracion = objetivo
        resumen["qrs_reubicados"] += 1


def _sanear_cadenas(db, ahora: datetime, resumen: Dict[str, int]) -> None:
    unidades = db.execute(
        select(UnidadProducto).where(
            or_(
                UnidadProducto.numeroserie.like("HIST-%"),
                UnidadProducto.numeroserie.like("HSALE-%"),
                UnidadProducto.numeroserie.like("DEMO-%"),
            )
        ).order_by(UnidadProducto.idunidad)
    ).scalars().all()

    _sanear_imeis(db, unidades, resumen)
    vistos_imei: set = set()
    for unidad in unidades:
        vistos_imei.update({unidad.imei1, unidad.imei2})

    # Contexto precargado para evitar miles de consultas contra la base
    # (Supabase): ventas, pagos, devoluciones y QR se resuelven en memoria.
    ventas: Dict[int, Venta] = {
        v.idventa: v for v in db.execute(select(Venta)).scalars().all()
    }
    venta_por_unidad: Dict[int, int] = {}
    for idunidad, idventa in db.execute(
        select(VentaUnidad.idunidad, VentaDetalle.idventa).join(
            VentaDetalle,
            VentaDetalle.idventadetalle == VentaUnidad.idventadetalle,
        )
    ).all():
        venta_por_unidad.setdefault(idunidad, idventa)
    pagos: Dict[int, List[Pago]] = defaultdict(list)
    for pago in db.execute(select(Pago).order_by(Pago.idpago)).scalars().all():
        pagos[pago.idventa].append(pago)
    devoluciones: Dict[int, List[Devolucion]] = defaultdict(list)
    for dev in db.execute(select(Devolucion)).scalars().all():
        devoluciones[dev.idventa].append(dev)
    qrs: Dict[int, List[CodigoQR]] = defaultdict(list)
    for codigo in db.execute(select(CodigoQR)).scalars().all():
        qrs[codigo.idunidad].append(codigo)

    grupos: Dict[Tuple[int, int, int, str], List[UnidadProducto]] = defaultdict(list)
    sueltas: List[UnidadProducto] = []
    for unidad in unidades:
        periodo = _periodo_de_serie(unidad.numeroserie)
        if periodo is None:
            sueltas.append(unidad)
        else:
            grupos[periodo].append(unidad)

    for (tenant, anio, mes, prefijo), lote in grupos.items():
        jitter = f"{tenant}-{anio:04d}-{mes:02d}" if prefijo == "HIST" else f"HSALE-{tenant}-{anio:04d}-{mes:02d}"
        plan = plan_etapas(anio, mes, ahora=ahora, jitter=jitter)
        lote.sort(key=lambda u: (u.numeroserie or "", u.idunidad))

        if prefijo == "HIST":
            numero_compra = f"OC-HIST-{tenant:02d}-{anio:04d}-{mes:02d}"
            compra = db.execute(
                select(Compra).where(Compra.numeroorden == numero_compra)
            ).scalars().first()
            if compra and compra.fechacompra != plan["compra"].date():
                compra.fechacompra = plan["compra"].date()
                resumen["compras_reubicadas"] += 1

            numero_recepcion = f"REC-HIST-{tenant:02d}-{anio:04d}-{mes:02d}"
            recepcion = db.execute(
                select(RecepcionCompra).where(
                    RecepcionCompra.numerodocumento == numero_recepcion
                )
            ).scalars().first()
            if recepcion and recepcion.fecharecepcion != plan["recepcion"]:
                recepcion.fecharecepcion = plan["recepcion"]
                resumen["recepciones_reubicadas"] += 1

        for idx, unidad in enumerate(lote):
            ingreso = plan["ingreso"] + timedelta(minutes=idx)
            qr = plan["qr"] + timedelta(minutes=idx)
            if ingreso >= qr:
                ingreso = qr - timedelta(minutes=1)
            if unidad.fechaingreso != ingreso:
                unidad.fechaingreso = ingreso
                resumen["ingresos_reubicados"] += 1
            _sanear_qr(
                db, unidad, qr, ahora, resumen, codigos=qrs.get(unidad.idunidad, [])
            )

            idventa = venta_por_unidad.get(unidad.idunidad)
            venta = ventas.get(idventa) if idventa else None
            if venta is None:
                continue
            objetivo = plan["venta"] + timedelta(minutes=idx)
            _reubicar_venta(
                db, venta, objetivo, ahora, resumen, pagos=pagos, devoluciones=devoluciones
            )
            if unidad.fechaventa != venta.fechaventa:
                unidad.fechaventa = venta.fechaventa
                resumen["unidades_venta_reubicadas"] += 1

    # DEMO y cualquier otra serie sin periodo: orden ingreso < QR < venta.
    for unidad in sueltas:
        _sanear_unidad_generica(
            db, unidad, ahora, resumen,
            ventas=ventas, venta_por_unidad=venta_por_unidad,
            pagos=pagos, devoluciones=devoluciones, qrs=qrs,
        )

    # Resto de unidades (series propias de ``seed.py`` y datos historicos):
    # mismas garantias de orden, IMEI Luhn y QR generado despues del ingreso.
    procesadas = {u.idunidad for u in unidades}
    restantes = db.execute(
        select(UnidadProducto).where(UnidadProducto.idunidad.notin_(procesadas))
    ).scalars().all()
    _sanear_imeis(db, restantes, resumen, vistos_imei)
    for unidad in restantes:
        _sanear_unidad_generica(
            db, unidad, ahora, resumen,
            ventas=ventas, venta_por_unidad=venta_por_unidad,
            pagos=pagos, devoluciones=devoluciones, qrs=qrs,
        )


def run_fix(*, dry_run: bool = False, session=None) -> Dict[str, int]:
    propia = session is None
    db = session or SessionLocal()
    ahora = get_bolivia_now()
    resumen: Dict[str, int] = defaultdict(int)
    try:
        db.flush()
        _sanear_futuros(db, ahora, resumen)
        _sanear_recepciones(db, ahora, resumen)
        _sanear_cadenas(db, ahora, resumen)
        if propia:
            if dry_run:
                db.rollback()
            else:
                db.commit()
        else:
            db.flush()
        return dict(resumen)
    except Exception:
        if propia:
            db.rollback()
        raise
    finally:
        if propia:
            db.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--dry-run", action="store_true", help="Simula sin escribir")
    grupo.add_argument("--apply", action="store_true", help="Aplica los cambios")
    args = parser.parse_args(argv)
    dry_run = not args.apply

    resumen = run_fix(dry_run=dry_run)
    print("== PROMPT 7 · FECHAS E IMEI ==")
    print(f"Modo: {'DRY-RUN (rollback)' if dry_run else 'APLICADO'}")
    for clave in sorted(resumen):
        print(f"  {clave}: {resumen[clave]}")
    if not resumen:
        print("  Sin cambios: los datos ya eran coherentes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
