"""Seed idempotente y consistente para CU-041 (Reparaciones), CU-043 (Transferencias) y CU-044 (Robos).

Uso:
    python seed_repechaje_cu041_cu044.py --dry-run
    python seed_repechaje_cu041_cu044.py --apply
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import timedelta
from decimal import Decimal
from sqlalchemy import select

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.models import (
    ActorCadena,
    OrdenServicio,
    OrdenServicioRepuesto,
    PropietarioUnidad,
    ReporteRobo,
    TransferenciaPropiedad,
    UnidadProducto,
    UsuarioTenant,
)

DEMO_TENANTS = (1, 2, 3, 4, 5, 7166, 7167, 7168)


def _hash_hex(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def run_seed(*, dry_run: bool = False) -> dict[str, int]:
    db = SessionLocal()
    ahora = get_bolivia_now()
    resumen = {
        "ordenes_servicio": 0,
        "repuestos": 0,
        "propietarios": 0,
        "transferencias": 0,
        "reportes_robo": 0,
    }
    try:
        for tid in DEMO_TENANTS:
            ut = db.execute(
                select(UsuarioTenant).where(UsuarioTenant.idtenant == tid).limit(1)
            ).scalar_one_or_none()
            if not ut:
                continue
            uid = ut.idusuario

            consumidores = db.execute(
                select(ActorCadena).where(
                    ActorCadena.idtenant == tid,
                    ActorCadena.tipoactor == "CONSUMIDOR",
                ).limit(2)
            ).scalars().all()
            if not consumidores:
                consumidores = db.execute(
                    select(ActorCadena).where(ActorCadena.idtenant == tid).limit(2)
                ).scalars().all()
            if not consumidores:
                continue
            c1 = consumidores[0]
            c2 = consumidores[1] if len(consumidores) > 1 else consumidores[0]

            unidades = db.execute(
                select(UnidadProducto)
                .where(UnidadProducto.idtenant == tid, UnidadProducto.estado == "vendido")
                .order_by(UnidadProducto.idunidad.asc())
                .limit(7)
            ).scalars().all()
            if len(unidades) < 5:
                continue

            # --- 1. CU-041: 3 Órdenes de Servicio por tenant ---
            specs_os = [
                (
                    f"OS-DEMO-{tid}-001",
                    unidades[0],
                    "entregado",
                    "Batería degradada (<78% capacidad)",
                    "Reemplazo de batería original Apple y calibración",
                    Decimal("89.00"),
                    False,
                    "Batería Original Apple Li-Ion",
                    Decimal("65.00"),
                    ahora - timedelta(days=12),
                    ahora - timedelta(days=9),
                ),
                (
                    f"OS-DEMO-{tid}-002",
                    unidades[1],
                    "en_reparacion",
                    "Falla intermitente en módulo Face ID",
                    "Reemplazo de sensor TrueDepth en curso",
                    Decimal("0.00"),
                    True,
                    "Módulo Sensor TrueDepth OEM",
                    Decimal("0.00"),
                    ahora - timedelta(days=3),
                    None,
                ),
                (
                    f"OS-DEMO-{tid}-003",
                    unidades[2],
                    "recibido",
                    "Puerto USB-C con falso contacto al cargar",
                    None,
                    Decimal("45.00"),
                    False,
                    None,
                    Decimal("0.00"),
                    ahora - timedelta(days=1),
                    None,
                ),
            ]
            for (
                cod, u, est, falla, diag, costo, gar, rep_desc, rep_costo, f_ing, f_ent
            ) in specs_os:
                existe = db.execute(
                    select(OrdenServicio).where(
                        OrdenServicio.idtenant == tid, OrdenServicio.codigoorden == cod
                    )
                ).scalar_one_or_none()
                if existe:
                    continue
                resumen["ordenes_servicio"] += 1
                if rep_desc:
                    resumen["repuestos"] += 1
                if not dry_run:
                    ph = _hash_hex(f"OS-{tid}-{cod}")
                    orden = OrdenServicio(
                        idtenant=tid,
                        idunidad=u.idunidad,
                        idcliente=c1.idactor,
                        codigoorden=cod,
                        fechaingreso=f_ing,
                        fechaestimada=f_ing + timedelta(days=4),
                        fechaentrega=f_ent,
                        estado=est,
                        descripcionfalla=falla,
                        diagnostico=diag,
                        costousd=costo,
                        cubiertagarantia=gar,
                        txhash="0x" + ph,
                        payloadhash=ph,
                        idusuario=uid,
                        creadoen=f_ing,
                        actualizadoen=f_ent or f_ing,
                    )
                    db.add(orden)
                    db.flush()
                    if rep_desc:
                        db.add(OrdenServicioRepuesto(
                            idorden=orden.idorden,
                            descripcion=rep_desc,
                            numeroserierepuesto=f"PART-{tid}-{cod[-3:]}",
                            cantidad=1,
                            costounitariousd=rep_costo,
                        ))

            # --- 2. CU-043: Transferencias de Propiedad e Historial ---
            u_tr1 = unidades[3]
            cod_tr1 = f"TR{tid:04d}A1"[:12]
            if not db.execute(select(TransferenciaPropiedad).where(TransferenciaPropiedad.codigo == cod_tr1)).scalar_one_or_none():
                resumen["transferencias"] += 1
                abierto = db.execute(
                    select(PropietarioUnidad).where(
                        PropietarioUnidad.idunidad == u_tr1.idunidad,
                        PropietarioUnidad.hasta.is_(None),
                    )
                ).scalar_one_or_none()
                if not abierto:
                    resumen["propietarios"] += 1
                resumen["propietarios"] += 1
                if not dry_run:
                    f_sol = ahora - timedelta(days=10)
                    f_resp = ahora - timedelta(days=9)
                    ph1 = _hash_hex(f"TR-{cod_tr1}")
                    tr1 = TransferenciaPropiedad(
                        idtenant=tid,
                        idunidad=u_tr1.idunidad,
                        idcedente=c1.idactor,
                        idreceptor=c2.idactor,
                        codigo=cod_tr1,
                        estado="aceptada",
                        fechasolicitud=f_sol,
                        fechavencimiento=f_sol + timedelta(days=7),
                        fecharespuesta=f_resp,
                        nota="Transferencia verificada entre propietarios",
                        txhash="0x" + ph1,
                        payloadhash=ph1,
                        idusuario=uid,
                        creadoen=f_sol,
                    )
                    db.add(tr1)
                    db.flush()
                    if not abierto:
                        abierto = PropietarioUnidad(
                            idtenant=tid,
                            idunidad=u_tr1.idunidad,
                            idcliente=c1.idactor,
                            desde=u_tr1.fechaventa or (f_sol - timedelta(days=20)),
                            hasta=f_resp,
                            origen="venta",
                        )
                        db.add(abierto)
                    else:
                        abierto.hasta = f_resp
                    db.flush()
                    db.add(PropietarioUnidad(
                        idtenant=tid,
                        idunidad=u_tr1.idunidad,
                        idcliente=c2.idactor,
                        desde=f_resp,
                        hasta=None,
                        origen="transferencia",
                        idtransferencia=tr1.idtransferencia,
                    ))

            u_tr2 = unidades[4]
            cod_tr2 = f"TR{tid:04d}P2"[:12]
            if not db.execute(select(TransferenciaPropiedad).where(TransferenciaPropiedad.codigo == cod_tr2)).scalar_one_or_none():
                resumen["transferencias"] += 1
                if not dry_run:
                    f_sol2 = ahora - timedelta(days=1)
                    db.add(TransferenciaPropiedad(
                        idtenant=tid,
                        idunidad=u_tr2.idunidad,
                        idcedente=c1.idactor,
                        idreceptor=None,
                        codigo=cod_tr2,
                        estado="pendiente",
                        fechasolicitud=f_sol2,
                        fechavencimiento=ahora + timedelta(days=6),
                        nota="Pendiente de aceptación por comprador",
                        idusuario=uid,
                        creadoen=f_sol2,
                    ))

            # --- 3. CU-044: Reportes de Robo / Pérdida ---
            u_rob1 = unidades[5] if len(unidades) > 5 else unidades[2]
            den1 = f"DEN-{tid}-001"
            if not db.execute(select(ReporteRobo).where(ReporteRobo.idtenant == tid, ReporteRobo.numerodenuncia == den1)).scalar_one_or_none():
                resumen["reportes_robo"] += 1
                if not dry_run:
                    db.add(ReporteRobo(
                        idtenant=tid,
                        idunidad=u_rob1.idunidad,
                        imei=u_rob1.imei1,
                        numeroserie=u_rob1.numeroserie,
                        tipo="robo",
                        estado="activo",
                        fechahecho=(ahora - timedelta(days=5)).date(),
                        lugar="Santa Cruz de la Sierra, Equipetrol",
                        descripcion="Equipo reportado como robado; bloqueado para reventa.",
                        numerodenuncia=den1,
                        idusuarioreporta=uid,
                        fechareporte=ahora - timedelta(days=4),
                    ))

            u_rob2 = unidades[6] if len(unidades) > 6 else unidades[1]
            den2 = f"DEN-{tid}-002"
            if not db.execute(select(ReporteRobo).where(ReporteRobo.idtenant == tid, ReporteRobo.numerodenuncia == den2)).scalar_one_or_none():
                resumen["reportes_robo"] += 1
                if not dry_run:
                    db.add(ReporteRobo(
                        idtenant=tid,
                        idunidad=u_rob2.idunidad,
                        imei=u_rob2.imei1,
                        numeroserie=u_rob2.numeroserie,
                        tipo="perdida",
                        estado="recuperado",
                        fechahecho=(ahora - timedelta(days=15)).date(),
                        lugar="La Paz, Zona Sur",
                        descripcion="Extravío temporal reportado por cliente.",
                        numerodenuncia=den2,
                        idusuarioreporta=uid,
                        fechareporte=ahora - timedelta(days=14),
                        fecharesolucion=ahora - timedelta(days=12),
                        observacionresolucion="Dispositivo recuperado y validado con propietario.",
                        idusuarioresuelve=uid,
                    ))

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
    parser = argparse.ArgumentParser(description="Seed idempotente CU-041, CU-043 y CU-044")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Simula sin confirmar en DB")
    group.add_argument("--apply", action="store_true", help="Aplica en DB")
    args = parser.parse_args()

    dry = args.dry_run or not args.apply
    res = run_seed(dry_run=dry)
    modo = "DRY-RUN" if dry else "APLICADO"
    print(f"[{modo}] CU-041/043/044 seed resumen: {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
