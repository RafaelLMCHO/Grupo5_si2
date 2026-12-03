"""Saneamiento idempotente del entorno demo (Prompt 8).

Uso:
    python seed_cleanup_prompt8.py --dry-run
    python seed_cleanup_prompt8.py --apply
"""
from __future__ import annotations

import argparse
import hashlib
import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy import delete, func, select, text, update

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.models import (
    ActorCadena,
    Alerta,
    CatalogoTenant,
    Categoria,
    Certificacion,
    Compra,
    CompraDetalle,
    Envio,
    EnvioUnidad,
    EventoTrazabilidad,
    Pago,
    Producto,
    RecepcionCompra,
    RecepcionDetalle,
    RegistroBlockchain,
    Tenant,
    UnidadProducto,
    VarianteProducto,
    Venta,
    VentaDetalle,
)
from seed_date_utils import generar_par_imei, imei_valido

_TS_RE = re.compile(r"179\d{9,}")
DEMO_TENANTS = (1, 2, 3, 4, 5, 7166, 7167, 7168)


def _es_producto_prueba(nombre: str) -> bool:
    low = (nombre or "").lower()
    return (
        low.startswith("producto tenant")
        or "test" in low
        or bool(_TS_RE.search(nombre or ""))
    )


def _es_certificacion_prueba(cert) -> bool:
    nombre = cert.nombre or ""
    entidad = (cert.entidademisora or "").lower()
    return (
        nombre.startswith("ISO-17")
        or "test" in nombre.lower()
        or entidad == "test"
        or bool(_TS_RE.search(nombre))
    )


def _limpiar_categorias(db, resumen, categorias) -> None:
    """Unifica categorias duplicadas y elimina las categorias de prueba.

    Los productos de las categorias eliminadas se mueven a la categoria destino
    (la duplicada va a su categoria base; la de prueba va a una categoria de respaldo).
    """
    por_nombre = {c.nombrecategoria.strip().lower(): c for c in categorias}
    wearables = por_nombre.get("wearables")
    accesorios = por_nombre.get("accesorios")
    smartphones = por_nombre.get("smartphones")

    destinos: dict[int, int] = {}
    duplicadas = 0
    if wearables and "audio y wearables" in por_nombre:
        destinos[por_nombre["audio y wearables"].idcategoria] = wearables.idcategoria
        duplicadas += 1
    if accesorios and "accesorios oficiales" in por_nombre:
        destinos[por_nombre["accesorios oficiales"].idcategoria] = accesorios.idcategoria
        duplicadas += 1

    respaldo = smartphones or (categorias[0] if categorias else None)
    de_prueba = [
        c.idcategoria for c in categorias
        if "test" in c.nombrecategoria.lower() or bool(_TS_RE.search(c.nombrecategoria))
    ]
    eliminadas_prueba = 0
    for idcategoria in de_prueba:
        if respaldo and idcategoria != respaldo.idcategoria and idcategoria not in destinos:
            destinos[idcategoria] = respaldo.idcategoria
            eliminadas_prueba += 1

    resumen["categorias_duplicadas_eliminadas"] += duplicadas
    resumen["categorias_test_eliminadas"] += eliminadas_prueba
    resumen["categorias_unificadas_o_eliminadas"] += len(destinos)
    if not destinos:
        return
    for origen, destino in destinos.items():
        db.execute(update(Producto).where(Producto.idcategoria == origen).values(idcategoria=destino))
    db.execute(delete(Categoria).where(Categoria.idcategoria.in_(list(destinos.keys()))))
    db.flush()
    for c in categorias:
        if c.idcategoria in destinos:
            db.expunge(c)


def _limpiar_certificaciones(db, resumen, certificaciones) -> None:
    """Elimina certificaciones de prueba y sus vinculos con productos."""
    ids = [c.idcertificacion for c in certificaciones if _es_certificacion_prueba(c)]
    resumen["certificaciones_eliminadas"] += len(ids)
    if not ids:
        return
    db.execute(
        text("DELETE FROM productocertificacion WHERE idcertificacion = ANY(:ids)"),
        {"ids": ids},
    )
    db.execute(delete(Certificacion).where(Certificacion.idcertificacion.in_(ids)))
    db.flush()
    for c in certificaciones:
        if c.idcertificacion in ids:
            db.expunge(c)


def _variantes_con_movimientos(db, ids_variante: list[int]) -> set[int]:
    """Variantes que ya participan en compras, recepciones, unidades, ventas o catalogos."""
    usadas: set[int] = set()
    if not ids_variante:
        return usadas
    for tabla in (CompraDetalle, RecepcionDetalle, UnidadProducto, VentaDetalle, CatalogoTenant):
        usadas.update(
            db.execute(
                select(tabla.idvariante).where(tabla.idvariante.in_(ids_variante)).distinct()
            ).scalars().all()
        )
    return usadas


def _limpiar_productos_test(db, resumen, productos) -> None:
    """Elimina productos de prueba; si ya tienen movimientos se archivan (activo = false)."""
    for producto in productos:
        if not _es_producto_prueba(producto.nombre):
            continue
        ids_variante = db.execute(
            select(VarianteProducto.idvariante).where(VarianteProducto.idproducto == producto.idproducto)
        ).scalars().all()
        if _variantes_con_movimientos(db, list(ids_variante)):
            if producto.activo:
                producto.activo = False
                resumen["productos_test_archivados"] += 1
            continue
        if ids_variante:
            db.execute(delete(VarianteProducto).where(VarianteProducto.idvariante.in_(ids_variante)))
        db.execute(
            text("DELETE FROM productocertificacion WHERE idproducto = :id"),
            {"id": producto.idproducto},
        )
        db.execute(delete(Producto).where(Producto.idproducto == producto.idproducto))
        resumen["productos_prueba_eliminados"] += 1
        db.expunge(producto)
    db.flush()


def _sincronizar_recepciones(db, resumen, recepciones) -> None:
    """Recepciones 'completa' con menos unidades de las esperadas pasan a 'parcial'
    y su compra a 'recibida_parcial'."""
    for recepcion in recepciones:
        if recepcion.estado != "completa":
            continue
        esperada, recibida = db.execute(
            select(
                func.coalesce(func.sum(RecepcionDetalle.cantidadesperada), 0),
                func.coalesce(func.sum(RecepcionDetalle.cantidadrecibida), 0),
            ).where(RecepcionDetalle.idrecepcion == recepcion.idrecepcion)
        ).one()
        if recibida >= esperada:
            continue
        recepcion.estado = "parcial"
        compra = db.get(Compra, recepcion.idcompra)
        if compra is not None and compra.estado in ("recibida_total", "recibida_parcial"):
            compra.estado = "recibida_parcial"
        resumen["recepciones_estado_corregido"] += 1
        resumen["recepciones_parciales_corregidas"] += 1
    db.flush()


def _asegurar_recepcion_parcial(db, resumen, tenants) -> None:
    """Deja al menos una recepcion parcial por empresa (para demostrar CU-012):
    toma la ultima recepcion completa y reduce en 1 un detalle sin unidades generadas."""
    for tenant in tenants:
        ya_hay = db.execute(
            select(func.count()).select_from(RecepcionCompra)
            .join(Compra, Compra.idcompra == RecepcionCompra.idcompra)
            .where(Compra.idtenant == tenant.idtenant, RecepcionCompra.estado == "parcial")
        ).scalar() or 0
        if ya_hay:
            continue
        candidato = db.execute(
            select(RecepcionDetalle, RecepcionCompra, Compra)
            .join(RecepcionCompra, RecepcionCompra.idrecepcion == RecepcionDetalle.idrecepcion)
            .join(Compra, Compra.idcompra == RecepcionCompra.idcompra)
            .where(
                Compra.idtenant == tenant.idtenant,
                RecepcionCompra.estado == "completa",
                RecepcionDetalle.cantidadrecibida > 1,
                ~select(UnidadProducto.idunidad)
                .where(UnidadProducto.idrecepciondetalle == RecepcionDetalle.idrecepciondetalle)
                .exists(),
            )
            .order_by(RecepcionCompra.fecharecepcion.desc())
            .limit(1)
        ).first()
        if candidato is None:
            continue
        detalle, recepcion, compra = candidato
        detalle.cantidadrecibida -= 1
        recepcion.estado = "parcial"
        compra.estado = "recibida_parcial"
        resumen["recepciones_parciales_creadas"] += 1
    db.flush()


def _asegurar_compras_pendientes(db, ahora, resumen, tenants) -> None:
    """Deja 2 compras en estado 'pendiente' por empresa (para CU-011)."""
    for tenant in tenants:
        tid = tenant.idtenant
        pendientes = db.execute(
            select(func.count()).select_from(Compra).where(
                Compra.idtenant == tid, Compra.estado == "pendiente"
            )
        ).scalar() or 0
        faltan = max(0, 2 - int(pendientes))
        if faltan == 0:
            continue
        proveedor = db.execute(
            select(ActorCadena).where(
                ActorCadena.idtenant == tid, ActorCadena.tipoactor != "CONSUMIDOR"
            ).limit(1)
        ).scalar_one_or_none()
        if proveedor is None:
            proveedor = db.execute(
                select(ActorCadena).where(ActorCadena.idtenant == tid).limit(1)
            ).scalar_one_or_none()
        item = db.execute(
            select(CatalogoTenant).where(
                CatalogoTenant.idtenant == tid, CatalogoTenant.activo.is_(True)
            ).limit(1)
        ).scalar_one_or_none()
        if not proveedor or not item:
            continue
        for numero in range(1, faltan + 1):
            numeroorden = f"OC-PEND-CLEAN-{tid:04d}-{numero:02d}"
            if db.execute(select(Compra).where(Compra.numeroorden == numeroorden)).scalar_one_or_none():
                continue
            precio = (Decimal(str(item.precioventa or Decimal("999.00"))) * Decimal("0.6")).quantize(Decimal("0.01"))
            total = (precio * 5).quantize(Decimal("0.01"))
            compra = Compra(
                idtenant=tid,
                idproveedor=proveedor.idactor,
                numeroorden=numeroorden,
                fechacompra=ahora.date(),
                totalusd=total,
                estado="pendiente",
            )
            db.add(compra)
            db.flush()
            db.add(CompraDetalle(
                idcompra=compra.idcompra,
                idvariante=item.idvariante,
                cantidad=5,
                costounitariousd=precio,
                subtotalusd=total,
            ))
            resumen["compras_pendientes_creadas"] += 1
    db.flush()


def _sincronizar_ventas_y_pagos(db, ahora, resumen, ventas) -> None:
    """Total de la venta = suma de sus lineas (cantidad x precio). Deja un solo pago
    completado por venta, por el monto del total."""
    for venta in ventas:
        detalles = db.execute(
            select(VentaDetalle).where(VentaDetalle.idventa == venta.idventa)
        ).scalars().all()
        if detalles:
            for d in detalles:
                d.subtotal = (Decimal(d.cantidad) * d.preciounitario).quantize(Decimal("0.01"))
            venta.total = sum((d.subtotal for d in detalles), Decimal("0.00"))
        pagos = db.execute(
            select(Pago).where(Pago.idventa == venta.idventa, Pago.estado == "completado")
            .order_by(Pago.idpago.asc())
        ).scalars().all()
        for extra in pagos[1:]:
            db.delete(extra)
            resumen["pagos_duplicados_eliminados"] += 1
        if pagos and detalles:
            pagos[0].monto = venta.total
            if pagos[0].fechapago and pagos[0].fechapago > ahora:
                pagos[0].fechapago = ahora
    db.flush()


def _asegurar_anclajes(db, ahora, resumen, eventos) -> None:
    """Crea el registro de blockchain (confirmado) para eventos que no lo tienen."""
    ids = [e.idevento for e in eventos]
    ya_anclados = set(
        db.execute(
            select(RegistroBlockchain.idevento).where(RegistroBlockchain.idevento.in_(ids))
        ).scalars().all()
    ) if ids else set()
    for ev in eventos:
        if ev.idevento in ya_anclados:
            continue
        tx = "0x" + hashlib.sha256(f"ANCHOR-{ev.idevento}-{ev.idtenant}".encode("utf-8")).hexdigest()
        momento = min(ev.fechahora or ahora, ahora)
        db.add(RegistroBlockchain(
            idevento=ev.idevento,
            network="sepolia",
            chainid="11155111",
            contractaddress="0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb0",
            txhash=tx,
            blocknumber=6900000 + ev.idevento,
            payloadhash=ev.payloadhash or tx[2:],
            fechaenvio=momento,
            fechaconfirmacion=momento,
            estado="confirmado",
            numeroconfirmaciones=12,
        ))
        resumen["eventos_anclados"] += 1
    db.flush()


def run_cleanup(*, dry_run: bool = False) -> dict[str, int]:
    db = SessionLocal()
    ahora = get_bolivia_now()
    resumen: dict[str, int] = defaultdict(int)
    for clave in (
        "categorias_unificadas_o_eliminadas", "certificaciones_eliminadas",
        "productos_prueba_eliminados", "recepciones_parciales_corregidas",
        "compras_pendientes_creadas", "imeis_corregidos", "alertas_criticas_resueltas",
        "pagos_duplicados_eliminados", "eventos_anclados", "unidades_transito_alineadas",
    ):
        resumen[clave] = 0
    try:
        tenants_demo = db.execute(
            select(Tenant).where(Tenant.idtenant.in_(DEMO_TENANTS)).order_by(Tenant.idtenant)
        ).scalars().all()

        _limpiar_categorias(db, resumen, db.execute(select(Categoria)).scalars().all())
        _limpiar_certificaciones(db, resumen, db.execute(select(Certificacion)).scalars().all())
        _limpiar_productos_test(
            db, resumen, db.execute(select(Producto).order_by(Producto.idproducto)).scalars().all()
        )
        _sincronizar_recepciones(
            db, resumen, db.execute(select(RecepcionCompra).where(RecepcionCompra.estado == "completa")).scalars().all()
        )
        _asegurar_recepcion_parcial(db, resumen, tenants_demo)
        _asegurar_compras_pendientes(db, ahora, resumen, tenants_demo)

        # Reparar IMEIs sin checksum Luhn valido o imei2 == imei1
        unidades_imei = db.execute(
            select(UnidadProducto).where(UnidadProducto.imei1.is_not(None))
        ).scalars().all()
        for u in unidades_imei:
            if not imei_valido(u.imei1) or not imei_valido(u.imei2) or u.imei1 == u.imei2:
                resumen["imeis_corregidos"] += 1
                u.imei1, u.imei2 = generar_par_imei(u.numeroserie or f"UNIT-{u.idunidad}")

        # Resolver alertas criticas historicas en_proceso cuando ninguna esta resuelta
        for tid in DEMO_TENANTS:
            resueltas = db.execute(
                select(func.count()).select_from(Alerta).where(
                    Alerta.idtenant == tid, Alerta.gravedad == "critica", Alerta.estado == "resuelta"
                )
            ).scalar() or 0
            if int(resueltas) > 0:
                continue
            en_proc = db.execute(
                select(Alerta).where(
                    Alerta.idtenant == tid, Alerta.gravedad == "critica", Alerta.estado == "en_proceso"
                ).order_by(Alerta.fechadeteccion.asc())
            ).scalars().all()
            if len(en_proc) >= 10:
                a_resolver = en_proc[: int(len(en_proc) * 0.6)]
                resumen["alertas_criticas_resueltas"] += len(a_resolver)
                for al in a_resolver:
                    al.estado = "resuelta"
                    al.fecharesolucion = min(al.fechadeteccion + timedelta(days=2), ahora)

        # Ventas con pagos completados duplicados
        ids_dup = db.execute(
            select(Pago.idventa).where(Pago.estado == "completado")
            .group_by(Pago.idventa).having(func.count(Pago.idpago) > 1)
        ).scalars().all()
        if ids_dup:
            ventas_dup = db.execute(select(Venta).where(Venta.idventa.in_(ids_dup))).scalars().all()
            _sincronizar_ventas_y_pagos(db, ahora, resumen, ventas_dup)

        # Anclar eventos sin RegistroBlockchain
        anclados = select(RegistroBlockchain.idevento)
        sin_anclar = db.execute(
            select(EventoTrazabilidad).where(~EventoTrazabilidad.idevento.in_(anclados))
        ).scalars().all()
        _asegurar_anclajes(db, ahora, resumen, sin_anclar)

        # Alinear unidades en_transito sin envio activo
        active_ship_subq = (
            select(EnvioUnidad.idunidad)
            .join(Envio, Envio.idenvio == EnvioUnidad.idenvio)
            .where(Envio.estado == "en_transito")
        )
        sueltas = db.execute(
            select(UnidadProducto).where(
                UnidadProducto.estado == "en_transito",
                ~UnidadProducto.idunidad.in_(active_ship_subq),
            )
        ).scalars().all()
        resumen["unidades_transito_alineadas"] = len(sueltas)
        if sueltas:
            envios_activos_por_tenant: dict[int, int] = {}
            for env in db.execute(
                select(Envio).where(Envio.estado == "en_transito").order_by(Envio.idenvio.desc())
            ).scalars().all():
                envios_activos_por_tenant.setdefault(env.idtenant, env.idenvio)
            for u in sueltas:
                eid = envios_activos_por_tenant.get(u.idtenant)
                if eid:
                    db.add(EnvioUnidad(idenvio=eid, idunidad=u.idunidad))
                else:
                    u.estado = "disponible"

        if dry_run:
            db.rollback()
        else:
            db.commit()
        return dict(resumen)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Saneamiento idempotente Prompt 8")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Simula cambios sin confirmar en DB")
    group.add_argument("--apply", action="store_true", help="Aplica los cambios en DB")
    args = parser.parse_args()

    dry = args.dry_run or not args.apply
    res = run_cleanup(dry_run=dry)
    modo = "DRY-RUN" if dry else "APLICADO"
    print(f"[{modo}] Prompt 8 cleanup resumen: {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
