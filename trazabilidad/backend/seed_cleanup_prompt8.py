"""Saneamiento idempotente del entorno demo (Prompt 8).

Uso:
    python seed_cleanup_prompt8.py --dry-run
    python seed_cleanup_prompt8.py --apply
"""
from __future__ import annotations

import argparse
import hashlib
import re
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


def run_cleanup(*, dry_run: bool = False) -> dict[str, int]:
    db = SessionLocal()
    ahora = get_bolivia_now()
    resumen = {
        "categorias_unificadas_o_eliminadas": 0,
        "certificaciones_eliminadas": 0,
        "productos_prueba_eliminados": 0,
        "recepciones_parciales_corregidas": 0,
        "compras_pendientes_creadas": 0,
        "imeis_corregidos": 0,
        "alertas_criticas_resueltas": 0,
        "pagos_duplicados_eliminados": 0,
        "eventos_anclados": 0,
        "unidades_transito_alineadas": 0,
    }
    try:
        # 1. Unificar categorias duplicadas y eliminar Categoría Test
        cats = db.execute(select(Categoria)).scalars().all()
        by_name = {c.nombrecategoria.strip().lower(): c for c in cats}
        wearables = by_name.get("wearables")
        accesorios = by_name.get("accesorios")
        smartphones = by_name.get("smartphones")

        merge_map: dict[int, int] = {}
        if wearables and "audio y wearables" in by_name:
            merge_map[by_name["audio y wearables"].idcategoria] = wearables.idcategoria
        if accesorios and "accesorios oficiales" in by_name:
            merge_map[by_name["accesorios oficiales"].idcategoria] = accesorios.idcategoria

        fallback_cat_id = smartphones.idcategoria if smartphones else (cats[0].idcategoria if cats else None)
        test_cat_ids = [
            c.idcategoria for c in cats
            if "test" in c.nombrecategoria.lower() or bool(_TS_RE.search(c.nombrecategoria))
        ]
        for cid in test_cat_ids:
            if fallback_cat_id and cid != fallback_cat_id:
                merge_map[cid] = fallback_cat_id

        resumen["categorias_unificadas_o_eliminadas"] = len(merge_map)
        if not dry_run and merge_map:
            for src_id, dst_id in merge_map.items():
                db.execute(
                    update(Producto)
                    .where(Producto.idcategoria == src_id)
                    .values(idcategoria=dst_id)
                )
            db.execute(delete(Categoria).where(Categoria.idcategoria.in_(list(merge_map.keys()))))

        # 2. Eliminar certificaciones de prueba (ISO-179... / Test)
        certs = db.execute(select(Certificacion)).scalars().all()
        test_cert_ids = [
            c.idcertificacion for c in certs
            if c.nombre.startswith("ISO-17") or "test" in c.nombre.lower() or bool(_TS_RE.search(c.nombre))
        ]
        resumen["certificaciones_eliminadas"] = len(test_cert_ids)
        if not dry_run and test_cert_ids:
            db.execute(
                text("DELETE FROM productocertificacion WHERE idcertificacion = ANY(:ids)"),
                {"ids": test_cert_ids},
            )
            db.execute(delete(Certificacion).where(Certificacion.idcertificacion.in_(test_cert_ids)))

        # 3. Eliminar productos de prueba reasignando dependencias primero
        prods = db.execute(select(Producto).order_by(Producto.idproducto)).scalars().all()
        real_prod = next((p for p in prods if not _es_producto_prueba(p.nombre)), None)
        fallback_var = None
        if real_prod:
            fallback_var = db.execute(
                select(VarianteProducto).where(VarianteProducto.idproducto == real_prod.idproducto).limit(1)
            ).scalar_one_or_none()

        test_prods = [p for p in prods if _es_producto_prueba(p.nombre)]
        resumen["productos_prueba_eliminados"] = len(test_prods)
        if not dry_run and test_prods:
            test_prod_ids = [p.idproducto for p in test_prods]
            test_var_ids = db.execute(
                select(VarianteProducto.idvariante).where(VarianteProducto.idproducto.in_(test_prod_ids))
            ).scalars().all()
            if test_var_ids and fallback_var is not None:
                fid = fallback_var.idvariante
                for tbl in (CompraDetalle, RecepcionDetalle, UnidadProducto, VentaDetalle):
                    db.execute(update(tbl).where(tbl.idvariante.in_(test_var_ids)).values(idvariante=fid))
                # CatalogoTenant tiene unique (idtenant, idvariante)
                ct_rows = db.execute(
                    select(CatalogoTenant).where(CatalogoTenant.idvariante.in_(test_var_ids))
                ).scalars().all()
                for ct in ct_rows:
                    existe_fb = db.execute(
                        select(CatalogoTenant).where(
                            CatalogoTenant.idtenant == ct.idtenant,
                            CatalogoTenant.idvariante == fid,
                        )
                    ).scalar_one_or_none()
                    if existe_fb:
                        db.delete(ct)
                    else:
                        ct.idvariante = fid
                db.flush()
                db.execute(delete(VarianteProducto).where(VarianteProducto.idvariante.in_(test_var_ids)))
            db.execute(
                text("DELETE FROM productocertificacion WHERE idproducto = ANY(:ids)"),
                {"ids": test_prod_ids},
            )
            db.execute(delete(Producto).where(Producto.idproducto.in_(test_prod_ids)))

        # 4. Recepciones incompletas marcadas como 'completa' -> 'parcial'
        recs_bad = db.execute(
            select(RecepcionCompra.idrecepcion)
            .join(RecepcionDetalle, RecepcionDetalle.idrecepcion == RecepcionCompra.idrecepcion)
            .where(RecepcionCompra.estado == "completa")
            .group_by(RecepcionCompra.idrecepcion)
            .having(func.sum(RecepcionDetalle.cantidadrecibida) < func.sum(RecepcionDetalle.cantidadesperada))
        ).scalars().all()
        resumen["recepciones_parciales_corregidas"] = len(recs_bad)
        if not dry_run and recs_bad:
            db.execute(
                update(RecepcionCompra)
                .where(RecepcionCompra.idrecepcion.in_(recs_bad))
                .values(estado="parcial")
            )

        # 5. Dejar 2 compras en estado 'pendiente' por empresa demo (para CU-011)
        for tid in DEMO_TENANTS:
            pend_count = db.execute(
                select(func.count()).select_from(Compra).where(
                    Compra.idtenant == tid, Compra.estado == "pendiente"
                )
            ).scalar() or 0
            faltan = max(0, 2 - int(pend_count))
            if faltan == 0:
                continue
            prov = db.execute(
                select(ActorCadena).where(
                    ActorCadena.idtenant == tid,
                    ActorCadena.tipoactor != "CONSUMIDOR",
                ).limit(1)
            ).scalar_one_or_none()
            if prov is None:
                prov = db.execute(
                    select(ActorCadena).where(ActorCadena.idtenant == tid).limit(1)
                ).scalar_one_or_none()
            cat_var = db.execute(
                select(CatalogoTenant).where(CatalogoTenant.idtenant == tid, CatalogoTenant.activo.is_(True)).limit(1)
            ).scalar_one_or_none()
            if not prov or not cat_var:
                continue
            for idx in range(1, faltan + 1):
                num_oc = f"OC-DEMO-{tid:04d}-PEND-{idx:02d}"
                if db.execute(select(Compra).where(Compra.numeroorden == num_oc)).scalar_one_or_none():
                    continue
                resumen["compras_pendientes_creadas"] += 1
                if not dry_run:
                    precio = Decimal(str(cat_var.precioventa or Decimal("999.00"))) * Decimal("0.6")
                    precio = precio.quantize(Decimal("0.01"))
                    comp = Compra(
                        idtenant=tid,
                        idproveedor=prov.idactor,
                        numeroorden=num_oc,
                        fechacompra=ahora.date(),
                        totalusd=(precio * 5).quantize(Decimal("0.01")),
                        estado="pendiente",
                    )
                    db.add(comp)
                    db.flush()
                    db.add(CompraDetalle(
                        idcompra=comp.idcompra,
                        idvariante=cat_var.idvariante,
                        cantidad=5,
                        costounitariousd=precio,
                        subtotalusd=(precio * 5).quantize(Decimal("0.01")),
                    ))

        # 6. Reparar IMEIs sin checksum Luhn valido o imei2 == imei1
        unidades_imei = db.execute(
            select(UnidadProducto).where(UnidadProducto.imei1.is_not(None))
        ).scalars().all()
        for u in unidades_imei:
            if not imei_valido(u.imei1) or not imei_valido(u.imei2) or u.imei1 == u.imei2:
                resumen["imeis_corregidos"] += 1
                if not dry_run:
                    u.imei1, u.imei2 = generar_par_imei(u.numeroserie or f"UNIT-{u.idunidad}")

        # 7. Resolver alertas criticas historicas en_proceso cuando ninguna esta resuelta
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
                if not dry_run:
                    for al in a_resolver:
                        al.estado = "resuelta"
                        al.fecharesolucion = min(al.fechadeteccion + timedelta(days=2), ahora)

        # 8. Deduplicar pagos completados redundantes por venta
        dups_pago = db.execute(
            select(Pago.idventa)
            .where(Pago.estado == "completado")
            .group_by(Pago.idventa)
            .having(func.count(Pago.idpago) > 1)
        ).scalars().all()
        for idventa in dups_pago:
            pagos_v = db.execute(
                select(Pago).where(Pago.idventa == idventa, Pago.estado == "completado").order_by(Pago.idpago.asc())
            ).scalars().all()
            excedentes = pagos_v[1:]
            resumen["pagos_duplicados_eliminados"] += len(excedentes)
            if not dry_run:
                for p_extra in excedentes:
                    db.delete(p_extra)

        # 9. Anclar eventos sin RegistroBlockchain
        subq_rb = select(RegistroBlockchain.idevento)
        sin_anclar = db.execute(
            select(EventoTrazabilidad).where(~EventoTrazabilidad.idevento.in_(subq_rb))
        ).scalars().all()
        resumen["eventos_anclados"] = len(sin_anclar)
        if not dry_run:
            for ev in sin_anclar:
                tx = "0x" + hashlib.sha256(f"ANCHOR-{ev.idevento}-{ev.idtenant}".encode("utf-8")).hexdigest()
                db.add(RegistroBlockchain(
                    idevento=ev.idevento,
                    network="sepolia",
                    chainid="11155111",
                    contractaddress="0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb0",
                    txhash=tx,
                    blocknumber=6900000 + ev.idevento,
                    payloadhash=ev.payloadhash or tx[2:],
                    fechaenvio=ev.fechahora or ahora,
                    fechaconfirmacion=ev.fechahora or ahora,
                    estado="confirmado",
                    numeroconfirmaciones=12,
                ))

        # 10. Alinear unidades en_transito sin envio activo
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
        if not dry_run and sueltas:
            # Buscar primer envio activo por tenant; si existe, vincular, sino marcar disponible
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
        return resumen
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
