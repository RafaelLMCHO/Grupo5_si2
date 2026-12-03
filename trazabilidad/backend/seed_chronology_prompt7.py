"""Corrección idempotente de orden cronológico y fechas futuras (Prompt 7).

Garantiza en la base de datos:
  1. compra.fechacompra <= recepcioncompra.fecharecepcion <= ahora
  2. recepcioncompra.fecharecepcion <= unidadproducto.fechaingreso <= ahora
  3. unidadproducto.fechaingreso <= codigoqr.fechageneracion <= ahora
  4. Ninguna fecha de bitacora, alerta, evento, venta, compra, recepcion,
     unidad, qr o usoplan supera ahora (hora oficial de Bolivia).

Uso:
    python seed_chronology_prompt7.py --dry-run
    python seed_chronology_prompt7.py --apply
"""
from __future__ import annotations

import argparse
from datetime import datetime, time, timedelta
from sqlalchemy import select

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.models import (
    Alerta,
    Bitacora,
    CodigoQR,
    Compra,
    EventoTrazabilidad,
    RecepcionCompra,
    RecepcionDetalle,
    UnidadProducto,
    UsoPlan,
    Venta,
)


def _to_naive(dt: datetime) -> datetime:
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


def run_fix(*, dry_run: bool = False) -> dict[str, int]:
    db = SessionLocal()
    ahora = get_bolivia_now()
    resumen = {
        "futuras_corregidas": 0,
        "recepciones_reordenadas": 0,
        "ingresos_reordenados": 0,
        "qrs_reordenados": 0,
    }
    try:
        # 0. Tope de fechas futuras <= ahora
        tablas_dt = [
            (Bitacora, "fechahora"),
            (EventoTrazabilidad, "fechahora"),
            (Venta, "fechaventa"),
            (Alerta, "fechadeteccion"),
            (Alerta, "fecharesolucion"),
            (RecepcionCompra, "fecharecepcion"),
            (UnidadProducto, "fechaingreso"),
            (CodigoQR, "fechageneracion"),
            (UsoPlan, "actualizadoen"),
        ]
        for model, col_name in tablas_dt:
            col = getattr(model, col_name)
            filas = db.execute(select(model).where(col > ahora)).scalars().all()
            resumen["futuras_corregidas"] += len(filas)
            if not dry_run:
                for fila in filas:
                    setattr(fila, col_name, ahora)

        compras_fut = db.execute(select(Compra).where(Compra.fechacompra > ahora.date())).scalars().all()
        resumen["futuras_corregidas"] += len(compras_fut)
        if not dry_run:
            for c in compras_fut:
                c.fechacompra = ahora.date()

        # 1. recepcioncompra.fecharecepcion >= compra.fechacompra
        filas_rc = db.execute(
            select(RecepcionCompra, Compra)
            .join(Compra, Compra.idcompra == RecepcionCompra.idcompra)
        ).all()
        receptions_override: dict[int, datetime] = {}
        for rc, comp in filas_rc:
            fc = comp.fechacompra
            fc_dt = datetime.combine(fc, time(0, 0)) if not isinstance(fc, datetime) else _to_naive(fc)
            fr = _to_naive(rc.fecharecepcion)
            if fr < fc_dt:
                nuevo_fr = min(fc_dt + timedelta(days=1, hours=10), ahora)
                if nuevo_fr < fc_dt:
                    nuevo_fr = fc_dt
                resumen["recepciones_reordenadas"] += 1
                receptions_override[rc.idrecepcion] = nuevo_fr
                if not dry_run:
                    rc.fecharecepcion = nuevo_fr

        # 2. unidadproducto.fechaingreso >= recepcioncompra.fecharecepcion
        filas_ui = db.execute(
            select(UnidadProducto, RecepcionCompra)
            .join(RecepcionDetalle, RecepcionDetalle.idrecepciondetalle == UnidadProducto.idrecepciondetalle)
            .join(RecepcionCompra, RecepcionCompra.idrecepcion == RecepcionDetalle.idrecepcion)
        ).all()
        ingresos_override: dict[int, datetime] = {}
        for unidad, rc in filas_ui:
            fr = receptions_override.get(rc.idrecepcion, _to_naive(rc.fecharecepcion))
            fi = _to_naive(unidad.fechaingreso) if unidad.fechaingreso else None
            if fi is None or fi < fr:
                nuevo_fi = min(fr + timedelta(minutes=15), ahora)
                resumen["ingresos_reordenados"] += 1
                ingresos_override[unidad.idunidad] = nuevo_fi
                if not dry_run:
                    unidad.fechaingreso = nuevo_fi

        # 3. codigoqr.fechageneracion >= unidadproducto.fechaingreso
        filas_qr = db.execute(
            select(CodigoQR, UnidadProducto)
            .join(UnidadProducto, UnidadProducto.idunidad == CodigoQR.idunidad)
        ).all()
        for qr, unidad in filas_qr:
            fi = ingresos_override.get(
                unidad.idunidad,
                _to_naive(unidad.fechaingreso) if unidad.fechaingreso else None,
            )
            if fi is None:
                continue
            fq = _to_naive(qr.fechageneracion) if qr.fechageneracion else None
            if fq is None or fq < fi:
                nuevo_fq = min(fi + timedelta(minutes=10), ahora)
                resumen["qrs_reordenados"] += 1
                if not dry_run:
                    qr.fechageneracion = nuevo_fq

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
    parser = argparse.ArgumentParser(description="Fix idempotente Prompt 7 (orden cronológico)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Simula cambios sin confirmar en DB")
    group.add_argument("--apply", action="store_true", help="Aplica los cambios en DB")
    args = parser.parse_args()

    dry = args.dry_run or not args.apply
    res = run_fix(dry_run=dry)
    modo = "DRY-RUN" if dry else "APLICADO"
    print(f"[{modo}] Prompt 7 cronología resumen: {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
