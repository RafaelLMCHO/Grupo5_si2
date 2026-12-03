"""Corrección idempotente de suscripciones, cuotas y facturas históricas (Prompt 6).

Uso:
    python seed_billing_quotas_prompt6.py --dry-run
    python seed_billing_quotas_prompt6.py --apply
"""
from __future__ import annotations

import argparse
from decimal import Decimal
from sqlalchemy import delete, func, select, update

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.models.cu001_tenants.tenant import Tenant
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p8_suscripciones.models.cu036_planes.subscription_models import Plan, Suscripcion
from app.packages.p8_suscripciones.models.cu038_cuotas.uso_plan import UsoPlan
from app.packages.p8_suscripciones.models.cu039_facturacion.factura import Cobro, Factura, FacturaDetalle


def run_fix(*, dry_run: bool = False) -> dict[str, int]:
    db = SessionLocal()
    ahora = get_bolivia_now()
    periodo_actual = ahora.strftime("%Y-%m")
    resumen = {
        "suscripciones_vencidas": 0,
        "facturas_trial_eliminadas": 0,
        "facturas_ajustadas": 0,
        "usoplan_sincronizados": 0,
        "usoplan_fechas_corregidas": 0,
    }
    try:
        # 1. Expirar suscripciones con fechafin pasada
        subs_vencidas = db.execute(
            select(Suscripcion).where(
                Suscripcion.estado.in_(["trial", "activa"]),
                Suscripcion.fechafin < ahora,
            )
        ).scalars().all()
        resumen["suscripciones_vencidas"] = len(subs_vencidas)
        if not dry_run:
            for sub in subs_vencidas:
                sub.estado = "vencida"
                sub.actualizadoen = ahora

        # 2. Corregir o eliminar facturas históricas ligadas a Trial ($0) o monto $99 inexistente
        facturas_hist = db.execute(
            select(Factura).where(Factura.numero.like("FAC-HIST-%"))
        ).scalars().all()

        subs_map = {
            s.idsuscripcion: s
            for s in db.execute(select(Suscripcion)).scalars().all()
        }
        plans_map = {
            p.idplan: p
            for p in db.execute(select(Plan)).scalars().all()
        }

        ids_eliminar: list[int] = []
        for fac in facturas_hist:
            sub = subs_map.get(fac.idsuscripcion) if fac.idsuscripcion else None
            plan = plans_map.get(sub.idplan) if sub else None
            es_trial = plan is not None and (plan.codigo == "trial" or Decimal(str(plan.preciomensual)) <= 0)
            if es_trial or (plan is None and Decimal(str(fac.monto)) == Decimal("99.00")):
                ids_eliminar.append(fac.idfactura)
            elif plan is not None:
                precio_plan = Decimal(str(plan.preciomensual))
                if Decimal(str(fac.monto)) != precio_plan and precio_plan > 0:
                    resumen["facturas_ajustadas"] += 1
                    if not dry_run:
                        fac.monto = precio_plan
                        db.execute(
                            update(FacturaDetalle)
                            .where(FacturaDetalle.idfactura == fac.idfactura)
                            .values(preciounitario=precio_plan, subtotal=precio_plan)
                        )
                        db.execute(
                            update(Cobro)
                            .where(Cobro.idfactura == fac.idfactura)
                            .values(monto=precio_plan)
                        )

        resumen["facturas_trial_eliminadas"] = len(ids_eliminar)
        if not dry_run and ids_eliminar:
            db.execute(delete(Cobro).where(Cobro.idfactura.in_(ids_eliminar)))
            db.execute(delete(FacturaDetalle).where(FacturaDetalle.idfactura.in_(ids_eliminar)))
            db.execute(delete(Factura).where(Factura.idfactura.in_(ids_eliminar)))

        # 3. Sincronizar UsoPlan del mes actual y limpiar fechas futuras
        usos_futuros = db.execute(
            select(UsoPlan).where(UsoPlan.actualizadoen > ahora)
        ).scalars().all()
        resumen["usoplan_fechas_corregidas"] = len(usos_futuros)
        if not dry_run:
            for uso in usos_futuros:
                uso.actualizadoen = ahora

        tenants = db.execute(select(Tenant.idtenant)).scalars().all()
        for tid in tenants:
            usuarios_reales = int(
                db.execute(
                    select(func.count(func.distinct(User.idusuario)))
                    .join(UsuarioTenant, UsuarioTenant.idusuario == User.idusuario)
                    .where(UsuarioTenant.idtenant == tid, User.activo.is_(True))
                ).scalar() or 0
            )
            unidades_reales = int(
                db.execute(
                    select(func.count(UnidadProducto.idunidad))
                    .where(UnidadProducto.idtenant == tid)
                ).scalar() or 0
            )
            uso = db.execute(
                select(UsoPlan).where(UsoPlan.idtenant == tid, UsoPlan.periodo == periodo_actual)
            ).scalar_one_or_none()
            if uso is None:
                resumen["usoplan_sincronizados"] += 1
                if not dry_run:
                    db.add(
                        UsoPlan(
                            idtenant=tid,
                            periodo=periodo_actual,
                            reportesgenerados=0,
                            unidadesregistradas=unidades_reales,
                            usuariosactivos=usuarios_reales,
                            actualizadoen=ahora,
                        )
                    )
            elif (
                uso.usuariosactivos != usuarios_reales
                or uso.unidadesregistradas != unidades_reales
            ):
                resumen["usoplan_sincronizados"] += 1
                if not dry_run:
                    uso.usuariosactivos = usuarios_reales
                    uso.unidadesregistradas = unidades_reales
                    uso.actualizadoen = ahora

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
    parser = argparse.ArgumentParser(description="Fix idempotente Prompt 6 (facturacion, suscripciones y cuotas)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Simula cambios sin confirmar en DB")
    group.add_argument("--apply", action="store_true", help="Aplica los cambios en DB")
    args = parser.parse_args()

    dry = args.dry_run or not args.apply
    res = run_fix(dry_run=dry)
    modo = "DRY-RUN" if dry else "APLICADO"
    print(f"[{modo}] Prompt 6 sync resumen: {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
