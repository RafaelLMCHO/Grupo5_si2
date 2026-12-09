"""Seed idempotente y consistente para CU-041 (Reparaciones), CU-043 (Transferencias) y CU-044 (Robos).
Puebla 20 registros por empresa demo en cada módulo sobre conjuntos disjuntos de unidades.
No escribe txhash/payloadhash (un hash inventado no existe en la cadena: la UI muestra «No anclado»)
y deja a cada transferencia pendiente o aceptada con su propietario vigente/historial coherente.
Para bases ya cargadas con la versión anterior: repair_repechaje_demo.py.

Uso:
    python seed_repechaje_cu041_cu044.py --dry-run
    python seed_repechaje_cu041_cu044.py --apply
"""
from __future__ import annotations

import argparse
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
POR_EMPRESA = 20

_FALLAS = [
    ("Batería degradada (<78% capacidad)", "Reemplazo de batería original Apple y calibración", Decimal("89.00"), "Batería Original Apple Li-Ion", Decimal("65.00")),
    ("Falla intermitente en módulo Face ID", "Reemplazo de sensor TrueDepth OEM", Decimal("0.00"), "Módulo Sensor TrueDepth OEM", Decimal("0.00")),
    ("Puerto USB-C con falso contacto al cargar", "Limpieza y cambio de flex de carga", Decimal("45.00"), "Flex Puerto Carga USB-C", Decimal("25.00")),
    ("Pantalla OLED con líneas verticales", "Cambio de módulo OLED original", Decimal("189.00"), "Módulo Pantalla OLED Original", Decimal("140.00")),
    ("Altavoz auricular con audio distorsionado", "Sustitución de cápsula auricular", Decimal("55.00"), "Altavoz Auricular Apple", Decimal("30.00")),
]
_ESTADOS_OS = ("entregado", "en_reparacion", "recibido", "en_diagnostico", "listo")
_LUGARES = ("Santa Cruz de la Sierra, Equipetrol", "La Paz, Zona Sur", "Cochabamba, Cala Cala", "Tarija, Centro")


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
                ).order_by(ActorCadena.idactor.asc())
            ).scalars().all()
            if not consumidores:
                consumidores = db.execute(
                    select(ActorCadena).where(ActorCadena.idtenant == tid).limit(4)
                ).scalars().all()
            if not consumidores:
                continue

            # 60 unidades vendidas por empresa: 0..19 (CU-041), 20..39 (CU-043), 40..59 (CU-044)
            unidades = db.execute(
                select(UnidadProducto)
                .where(UnidadProducto.idtenant == tid, UnidadProducto.estado == "vendido")
                .order_by(UnidadProducto.idunidad.asc())
                .limit(POR_EMPRESA * 3)
            ).scalars().all()
            if len(unidades) < POR_EMPRESA * 3:
                continue

            # --- 1. CU-041: 20 Órdenes de Servicio por tenant ---
            for idx in range(POR_EMPRESA):
                cod = f"OS-DEMO-{tid}-{idx + 1:03d}"
                if db.execute(
                    select(OrdenServicio).where(
                        OrdenServicio.idtenant == tid, OrdenServicio.codigoorden == cod
                    )
                ).scalar_one_or_none():
                    continue
                u = unidades[idx]
                c1 = consumidores[idx % len(consumidores)]
                falla, diag, costo, rep_desc, rep_costo = _FALLAS[idx % len(_FALLAS)]
                est = _ESTADOS_OS[idx % len(_ESTADOS_OS)]
                gar = costo == Decimal("0.00")
                f_ing = ahora - timedelta(days=2 + (idx % 20))
                f_ent = f_ing + timedelta(days=2) if est == "entregado" else None
                if f_ent and f_ent > ahora:
                    f_ent = ahora - timedelta(hours=1)

                resumen["ordenes_servicio"] += 1
                if est != "recibido":
                    resumen["repuestos"] += 1
                if not dry_run:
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
                        diagnostico=diag if est != "recibido" else None,
                        costousd=costo,
                        cubiertagarantia=gar,
                        # Sin txhash/payloadhash: un hash inventado no existe en la cadena (queda «No anclado»)
                        idusuario=uid,
                        creadoen=f_ing,
                        actualizadoen=f_ent or f_ing,
                    )
                    db.add(orden)
                    db.flush()
                    if est != "recibido":
                        db.add(OrdenServicioRepuesto(
                            idorden=orden.idorden,
                            descripcion=rep_desc,
                            numeroserierepuesto=f"PART-{tid}-{idx + 1:03d}",
                            cantidad=1,
                            costounitariousd=rep_costo,
                        ))

            # --- 2. CU-043: 20 Transferencias de Propiedad por tenant (10 aceptadas + 10 pendientes) ---
            for idx in range(POR_EMPRESA):
                u_tr = unidades[POR_EMPRESA + idx]
                c1 = consumidores[idx % len(consumidores)]
                c2 = consumidores[(idx + 1) % len(consumidores)]
                es_aceptada = idx < 10
                # Mantener compatibilidad con los 2 códigos previos (TR{tid:04d}A1 / P2)
                if idx == 0:
                    cod_tr = f"TR{tid:04d}A1"[:12]
                elif idx == 10:
                    cod_tr = f"TR{tid:04d}P2"[:12]
                else:
                    pref = "A" if es_aceptada else "P"
                    cod_tr = f"TR{tid:04d}{pref}{idx + 1:02d}"[:12]

                if db.execute(select(TransferenciaPropiedad).where(TransferenciaPropiedad.codigo == cod_tr)).scalar_one_or_none():
                    continue

                resumen["transferencias"] += 1
                if not es_aceptada and not db.execute(select(PropietarioUnidad.idpropietario).where(
                        PropietarioUnidad.idunidad == u_tr.idunidad, PropietarioUnidad.hasta.is_(None))).first():
                    resumen["propietarios"] += 1
                if es_aceptada:
                    abierto = db.execute(
                        select(PropietarioUnidad).where(
                            PropietarioUnidad.idunidad == u_tr.idunidad,
                            PropietarioUnidad.hasta.is_(None),
                        )
                    ).scalar_one_or_none()
                    if not abierto:
                        resumen["propietarios"] += 1
                    resumen["propietarios"] += 1
                    if not dry_run:
                        f_sol = ahora - timedelta(days=5 + idx)
                        f_resp = f_sol + timedelta(hours=12)
                        tr = TransferenciaPropiedad(
                            idtenant=tid,
                            idunidad=u_tr.idunidad,
                            idcedente=c1.idactor,
                            idreceptor=c2.idactor,
                            codigo=cod_tr,
                            estado="aceptada",
                            fechasolicitud=f_sol,
                            fechavencimiento=f_sol + timedelta(days=7),
                            fecharespuesta=f_resp,
                            nota="Transferencia verificada entre propietarios",
                            idusuario=uid,
                            creadoen=f_sol,
                        )
                        db.add(tr)
                        db.flush()
                        if not abierto:
                            db.add(PropietarioUnidad(
                                idtenant=tid,
                                idunidad=u_tr.idunidad,
                                idcliente=c1.idactor,
                                desde=u_tr.fechaventa or (f_sol - timedelta(days=20)),
                                hasta=f_resp,
                                origen="venta",
                            ))
                        else:
                            abierto.hasta = f_resp
                        db.flush()
                        db.add(PropietarioUnidad(
                            idtenant=tid,
                            idunidad=u_tr.idunidad,
                            idcliente=c2.idactor,
                            desde=f_resp,
                            hasta=None,
                            origen="transferencia",
                            idtransferencia=tr.idtransferencia,
                        ))
                else:
                    if not dry_run:
                        f_sol = ahora - timedelta(hours=6 + idx)
                        # El cedente debe ser el propietario vigente de la unidad (si no hay, se crea)
                        vigente = db.execute(
                            select(PropietarioUnidad).where(
                                PropietarioUnidad.idunidad == u_tr.idunidad,
                                PropietarioUnidad.hasta.is_(None),
                            )
                        ).scalar_one_or_none()
                        if vigente:
                            cedente_id = vigente.idcliente
                        else:
                            cedente_id = c1.idactor
                            db.add(PropietarioUnidad(
                                idtenant=tid,
                                idunidad=u_tr.idunidad,
                                idcliente=cedente_id,
                                desde=u_tr.fechaventa or (f_sol - timedelta(days=20)),
                                hasta=None,
                                origen="venta",
                            ))
                            db.flush()
                        db.add(TransferenciaPropiedad(
                            idtenant=tid,
                            idunidad=u_tr.idunidad,
                            idcedente=cedente_id,
                            idreceptor=None,
                            codigo=cod_tr,
                            estado="pendiente",
                            fechasolicitud=f_sol,
                            fechavencimiento=ahora + timedelta(days=6),
                            nota="Pendiente de aceptación por comprador",
                            idusuario=uid,
                            creadoen=f_sol,
                        ))

            # --- 3. CU-044: 20 Reportes de Robo / Pérdida por tenant (10 activos + 10 recuperados) ---
            for idx in range(POR_EMPRESA):
                u_rob = unidades[(POR_EMPRESA * 2) + idx]
                den = f"DEN-{tid}-{idx + 1:03d}"
                if db.execute(select(ReporteRobo).where(ReporteRobo.idtenant == tid, ReporteRobo.numerodenuncia == den)).scalar_one_or_none():
                    continue
                resumen["reportes_robo"] += 1
                es_activo = idx < 10
                if not dry_run:
                    f_hecho = (ahora - timedelta(days=3 + idx)).date()
                    f_rep = ahora - timedelta(days=2 + idx)
                    db.add(ReporteRobo(
                        idtenant=tid,
                        idunidad=u_rob.idunidad,
                        imei=u_rob.imei1,
                        numeroserie=u_rob.numeroserie,
                        tipo="robo" if es_activo else "perdida",
                        estado="activo" if es_activo else "recuperado",
                        fechahecho=f_hecho,
                        lugar=_LUGARES[idx % len(_LUGARES)],
                        descripcion="Equipo reportado como robado; bloqueado para reventa." if es_activo else "Extravío temporal reportado por cliente.",
                        numerodenuncia=den,
                        idusuarioreporta=uid,
                        fechareporte=f_rep,
                        fecharesolucion=None if es_activo else (f_rep + timedelta(days=1)),
                        observacionresolucion=None if es_activo else "Dispositivo recuperado y validado con propietario.",
                        idusuarioresuelve=None if es_activo else uid,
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
    parser = argparse.ArgumentParser(description="Seed idempotente CU-041, CU-043 y CU-044 (20 por empresa)")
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
