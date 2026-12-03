"""Seed idempotente para completar cadenas de trazabilidad Apple + Blockchain (Prompt 4).

Garantiza:
1. Para cada empresa con unidades (especialmente Apple Bolivia, TechImport e iStore),
   al menos 5 iPhones (mezcla de vendidos y disponibles) tienen la cadena completa
   y cronologicamente creciente de eventos:
   fabricacion -> control_calidad_apple -> exportacion -> transporte_aereo ->
   llegada_puerto -> despacho_aduanero -> transporte_terrestre -> recepcion_almacen
   (+ venta si el estado de la unidad es 'vendido' o 'devuelto').
2. Unidades clave mencionadas en las pruebas web (ej. #31567 DNP7166097RPW2 en
   Apple Bolivia y HSALE-02-202611-P06-V en TechImport) quedan con cadena completa.
3. DEMO-2-SN-001 en TechImport (estado 'disponible') completa su cadena hasta
   'recepcion_almacen' para que su historial concuerde con su estado actual.
4. Todos los eventos quedan verificados con payloadhash SHA-256 canonico y
   anclados en registroblockchain con estado 'confirmado'.
"""

import argparse
import hashlib
import os
import sys
import uuid as uuid_lib
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.cu001_tenants.tenant import Tenant
from app.models.cu002_usuarios.user import User
from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu014_ubicaciones.location import Ubicacion
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu016_codigos_qr.qr_code import CodigoQR
from app.models.cu021_eventos_transporte.transport_event import EventoTrazabilidad, EventoUnidad
from app.models.cu033_blockchain.registro_blockchain import RegistroBlockchain
from app.services.blockchain.registry_service import BlockchainRegistryService


LOGISTIC_STEPS: List[Tuple[str, str, int]] = [
    ("fabricacion", "Ensamblaje en planta certificada Apple Inc. y asignación de serial", -22),
    ("control_calidad_apple", "Inspección de calidad Apple, calibración y verificación IMEI/EID", -19),
    ("exportacion", "Despacho internacional desde hub de distribución en Miami, EEUU", -15),
    ("transporte_aereo", "Vuelo de carga internacional asegurado hacia Bolivia", -12),
    ("llegada_puerto", "Arribo a terminal aduanera internacional Viru Viru", -9),
    ("despacho_aduanero", "Nacionalización aduanera y validación de póliza de importación", -6),
    ("transporte_terrestre", "Traslado terrestre custodiado con telemetría IoT hacia almacén", -3),
    ("recepcion_almacen", "Recepción verificada e ingreso oficial a inventario del importador", 0),
]


def get_now_bolivia() -> datetime:
    return datetime.now(timezone(timedelta(hours=-4))).replace(tzinfo=None)


def _clamp_past(dt: datetime, now: datetime) -> datetime:
    if dt >= now:
        return now - timedelta(hours=1)
    return dt


def _get_tenant_context(
    db: Session, tenant_id: int
) -> Optional[Tuple[int, Dict[str, Optional[int]], Dict[str, int]]]:
    """Obtiene usuario responsable, actores tipicos y ubicaciones del tenant."""
    uid = db.execute(
        select(UsuarioTenant.idusuario)
        .where(UsuarioTenant.idtenant == tenant_id)
        .order_by(UsuarioTenant.idusuario.asc())
        .limit(1)
    ).scalar_one_or_none()
    if not uid:
        uid = db.execute(select(User.idusuario).order_by(User.idusuario.asc()).limit(1)).scalar_one_or_none()
    if not uid:
        return None

    actores = db.execute(
        select(ActorCadena).where(ActorCadena.idtenant == tenant_id).order_by(ActorCadena.idactor.asc())
    ).scalars().all()
    if not actores:
        return None

    def _find_actor(tipos: Tuple[str, ...]) -> Optional[int]:
        for a in actores:
            if str(a.tipoactor) in tipos:
                return a.idactor
        return actores[0].idactor

    actor_map = {
        "proveedor": _find_actor(("PROVEEDOR_EEUU", "DISTRIBUIDOR")),
        "importador": _find_actor(("IMPORTADOR", "DISTRIBUIDOR")),
        "transportista": _find_actor(("TRANSPORTISTA_INTERNACIONAL", "TRANSPORTISTA")),
        "tienda": _find_actor(("TIENDA", "IMPORTADOR")),
        "consumidor": _find_actor(("CONSUMIDOR", "TIENDA")),
    }

    ubicaciones = db.execute(
        select(Ubicacion).where(Ubicacion.idtenant == tenant_id).order_by(Ubicacion.idubicacion.asc())
    ).scalars().all()
    if not ubicaciones:
        return None

    def _find_ub(keywords: Tuple[str, ...], fallback_idx: int = 0) -> int:
        for ub in ubicaciones:
            nom = (ub.nombre or "").lower()
            if any(k in nom for k in keywords):
                return ub.idubicacion
        return ubicaciones[min(fallback_idx, len(ubicaciones) - 1)].idubicacion

    ub_map = {
        "aduana": _find_ub(("aduana", "viru", "puerto"), 0),
        "almacen": _find_ub(("almac", "centro de distrib", "parque"), 0),
        "tienda": _find_ub(("tienda", "istore", "ventura", "sucursal"), -1),
    }

    return uid, actor_map, ub_map


def _ensure_qr(db: Session, unit: UnidadProducto, base_dt: datetime) -> bool:
    qr = db.execute(
        select(CodigoQR).where(CodigoQR.idunidad == unit.idunidad, CodigoQR.activo == True)
    ).scalars().first()
    if qr:
        return False

    if not unit.uuidpublico:
        unit.uuidpublico = str(uuid_lib.uuid4())
    token_qr = hashlib.sha256(f"{unit.numeroserie}-{unit.uuidpublico}".encode()).hexdigest()[:32]
    db.add(
        CodigoQR(
            idunidad=unit.idunidad,
            tokenpublico=token_qr,
            url=f"https://grupo5-trazabilidad.vercel.app/trace/{unit.uuidpublico}",
            fechageneracion=base_dt,
            activo=True,
        )
    )
    return True


def _ensure_blockchain(db: Session, ev: EventoTrazabilidad, is_new: bool = False) -> bool:
    changed = False
    if not ev.payloadhash:
        ev.payloadhash = BlockchainRegistryService.compute_payload_hash(ev)
        changed = True
    if str(ev.estadoverificacion) != "verificado":
        ev.estadoverificacion = "verificado"
        changed = True

    reg = None if is_new else db.execute(
        select(RegistroBlockchain).where(RegistroBlockchain.idevento == ev.idevento)
    ).scalar_one_or_none()
    if reg is None:
        tx_hash = "0x" + hashlib.sha256(f"PROMPT4-TX-{ev.idevento}".encode("utf-8")).hexdigest()
        reg = RegistroBlockchain(
            idevento=ev.idevento,
            payloadhash=ev.payloadhash,
            txhash=tx_hash,
            blocknumber=6615000 + ev.idevento,
            network="sepolia",
            chainid="11155111",
            contractaddress="0xTraceabilityRegistrySepolia",
            estado="confirmado",
            numeroconfirmaciones=12,
            fechaconfirmacion=ev.fechahora + timedelta(minutes=2),
        )
        db.add(reg)
        changed = True
    elif str(reg.estado) != "confirmado" or not reg.txhash:
        if not reg.txhash:
            reg.txhash = "0x" + hashlib.sha256(f"PROMPT4-TX-{ev.idevento}".encode("utf-8")).hexdigest()
        reg.payloadhash = ev.payloadhash
        reg.estado = "confirmado"
        reg.numeroconfirmaciones = reg.numeroconfirmaciones or 12
        reg.blocknumber = reg.blocknumber or (6615000 + ev.idevento)
        reg.fechaconfirmacion = reg.fechaconfirmacion or (ev.fechahora + timedelta(minutes=2))
        changed = True

    return changed


def _step_actors_and_location(
    tipoevento: str, actor_map: Dict[str, Optional[int]], ub_map: Dict[str, int]
) -> Tuple[Optional[int], Optional[int], int]:
    if tipoevento in ("fabricacion", "control_calidad_apple"):
        return actor_map["proveedor"], actor_map["proveedor"], ub_map["aduana"]
    if tipoevento in ("exportacion", "transporte_aereo", "transporte_maritimo"):
        return actor_map["proveedor"], actor_map["transportista"], ub_map["aduana"]
    if tipoevento in ("llegada_puerto", "despacho_aduanero"):
        return actor_map["transportista"], actor_map["importador"], ub_map["aduana"]
    if tipoevento == "transporte_terrestre":
        return actor_map["transportista"], actor_map["importador"], ub_map["almacen"]
    if tipoevento == "recepcion_almacen":
        return actor_map["importador"], actor_map["tienda"], ub_map["almacen"]
    return actor_map["tienda"], actor_map["consumidor"], ub_map["tienda"]


def _complete_unit_chain(
    db: Session,
    unit: UnidadProducto,
    uid: int,
    actor_map: Dict[str, Optional[int]],
    ub_map: Dict[str, int],
    now: datetime,
) -> Tuple[int, int]:
    """Completa la cadena de trazabilidad y registros blockchain para una unidad."""
    eventos_actuales = db.execute(
        select(EventoTrazabilidad)
        .join(EventoUnidad, EventoUnidad.idevento == EventoTrazabilidad.idevento)
        .where(EventoUnidad.idunidad == unit.idunidad)
        .order_by(EventoTrazabilidad.fechahora.asc())
    ).scalars().all()

    por_tipo: Dict[str, EventoTrazabilidad] = {str(e.tipoevento): e for e in eventos_actuales}

    # Determinar fecha ancla para recepcion_almacen (siempre <= now y antes de venta)
    venta_ev = por_tipo.get("venta")
    anchor_ingreso = unit.fechaingreso or (now - timedelta(days=30))
    if anchor_ingreso > now - timedelta(days=2):
        anchor_ingreso = now - timedelta(days=10)
    if venta_ev and anchor_ingreso >= venta_ev.fechahora:
        anchor_ingreso = venta_ev.fechahora - timedelta(days=3)
    if unit.fechaventa and anchor_ingreso >= unit.fechaventa:
        anchor_ingreso = unit.fechaventa - timedelta(days=3)

    # Caso especial DEMO-2-SN-001: respetar su transporte_aereo existente como ancla
    if "transporte_aereo" in por_tipo and "recepcion_almacen" not in por_tipo:
        ta_dt = por_tipo["transporte_aereo"].fechahora
        if ta_dt + timedelta(days=12) < now:
            anchor_ingreso = ta_dt + timedelta(days=12)
        else:
            anchor_ingreso = now - timedelta(hours=2)

    creados_ev = 0
    bc_actualizados = 0

    _ensure_qr(db, unit, anchor_ingreso)

    nuevos_eventos: List[EventoTrazabilidad] = []
    for tipoevento, desc, offset_days in LOGISTIC_STEPS:
        if tipoevento in por_tipo:
            if _ensure_blockchain(db, por_tipo[tipoevento], is_new=False):
                bc_actualizados += 1
            continue

        fechahora = _clamp_past(anchor_ingreso + timedelta(days=offset_days), now)
        if tipoevento == "transporte_terrestre" and "transporte_aereo" in por_tipo:
            min_after_ta = por_tipo["transporte_aereo"].fechahora + timedelta(days=5)
            if fechahora <= min_after_ta and min_after_ta < now:
                fechahora = min_after_ta
        if tipoevento == "llegada_puerto" and "transporte_aereo" in por_tipo:
            min_after_ta = por_tipo["transporte_aereo"].fechahora + timedelta(days=2)
            if fechahora <= min_after_ta and min_after_ta < now:
                fechahora = min_after_ta
        if tipoevento == "despacho_aduanero" and "transporte_aereo" in por_tipo:
            min_after_ta = por_tipo["transporte_aereo"].fechahora + timedelta(days=3)
            if fechahora <= min_after_ta and min_after_ta < now:
                fechahora = min_after_ta

        a_orig, a_dest, ub_id = _step_actors_and_location(tipoevento, actor_map, ub_map)
        ev = EventoTrazabilidad(
            idtenant=unit.idtenant,
            tipoevento=tipoevento,
            fechahora=fechahora,
            idactororigen=a_orig,
            idactordestino=a_dest,
            idubicacion=ub_id,
            idusuarioresponsable=uid,
            descripcion=f"{desc} ({unit.numeroserie})",
            estadoverificacion="verificado",
        )
        db.add(ev)
        nuevos_eventos.append(ev)
        por_tipo[tipoevento] = ev

    # Si la unidad esta vendida o devuelta, asegurar evento de venta final
    if str(unit.estado) in ("vendido", "devuelto"):
        if "venta" not in por_tipo:
            venta_dt = unit.fechaventa or (anchor_ingreso + timedelta(days=2))
            if venta_dt <= anchor_ingreso:
                venta_dt = anchor_ingreso + timedelta(days=1)
            venta_dt = _clamp_past(venta_dt, now)
            a_orig, a_dest, ub_id = _step_actors_and_location("venta", actor_map, ub_map)
            ev_venta = EventoTrazabilidad(
                idtenant=unit.idtenant,
                tipoevento="venta",
                fechahora=venta_dt,
                idactororigen=a_orig,
                idactordestino=a_dest,
                idubicacion=ub_id,
                idusuarioresponsable=uid,
                descripcion=f"Venta al consumidor final con garantía registrada ({unit.numeroserie})",
                estadoverificacion="verificado",
            )
            db.add(ev_venta)
            nuevos_eventos.append(ev_venta)
        else:
            if _ensure_blockchain(db, por_tipo["venta"], is_new=False):
                bc_actualizados += 1

    if nuevos_eventos:
        # Un solo flush para obtener todos los idevento en batch
        db.flush()
        for ev in nuevos_eventos:
            db.add(EventoUnidad(idevento=ev.idevento, idunidad=unit.idunidad))
            _ensure_blockchain(db, ev, is_new=True)
            creados_ev += 1
            bc_actualizados += 1

    return creados_ev, bc_actualizados


def run_seed_traceability(dry_run: bool = False) -> None:
    db = SessionLocal()
    now = get_now_bolivia()
    total_units_updated = 0
    total_events_created = 0
    total_bc_updated = 0

    try:
        tenants = db.execute(select(Tenant).where(Tenant.activo == True).order_by(Tenant.idtenant.asc())).scalars().all()
        for t in tenants:
            ctx = _get_tenant_context(db, t.idtenant)
            if not ctx:
                continue
            uid, actor_map, ub_map = ctx

            # 1. Unidades clave explicitas en el tenant
            selected_ids: List[int] = []
            selected_units: List[UnidadProducto] = []

            def _add_unit(u: Optional[UnidadProducto]):
                if u and u.idunidad not in selected_ids:
                    selected_ids.append(u.idunidad)
                    selected_units.append(u)

            for special_sn in ("DEMO-2-SN-001", "HSALE-02-202611-P06-V", "DNP7166097RPW2"):
                u_sp = db.execute(
                    select(UnidadProducto).where(
                        UnidadProducto.idtenant == t.idtenant,
                        UnidadProducto.numeroserie == special_sn,
                    )
                ).scalars().first()
                _add_unit(u_sp)

            # 2. Al menos 5 iPhones (priorizando 3 vendidos y 2 disponibles)
            iphones_vendidos = db.execute(
                select(UnidadProducto)
                .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
                .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
                .where(
                    UnidadProducto.idtenant == t.idtenant,
                    func.lower(Producto.nombre).like("%iphone%"),
                    UnidadProducto.estado == "vendido",
                )
                .order_by(UnidadProducto.idunidad.asc())
                .limit(3)
            ).scalars().all()
            for u in iphones_vendidos:
                _add_unit(u)

            iphones_disp = db.execute(
                select(UnidadProducto)
                .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
                .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
                .where(
                    UnidadProducto.idtenant == t.idtenant,
                    func.lower(Producto.nombre).like("%iphone%"),
                    UnidadProducto.estado == "disponible",
                )
                .order_by(UnidadProducto.idunidad.asc())
                .limit(3)
            ).scalars().all()
            for u in iphones_disp:
                _add_unit(u)

            # Fallback si un tenant tiene menos de 5 iPhones en esos estados
            if len(selected_units) < 5:
                extra_iphones = db.execute(
                    select(UnidadProducto)
                    .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
                    .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
                    .where(
                        UnidadProducto.idtenant == t.idtenant,
                        func.lower(Producto.nombre).like("%iphone%"),
                    )
                    .order_by(UnidadProducto.idunidad.asc())
                    .limit(10)
                ).scalars().all()
                for u in extra_iphones:
                    _add_unit(u)
                    if len([x for x in selected_units if x.numeroserie != "DEMO-2-SN-001"]) >= 5:
                        break

            tenant_evs = 0
            tenant_bc = 0
            for unit in selected_units:
                c_ev, c_bc = _complete_unit_chain(db, unit, uid, actor_map, ub_map, now)
                if c_ev > 0 or c_bc > 0:
                    total_units_updated += 1
                tenant_evs += c_ev
                tenant_bc += c_bc

            total_events_created += tenant_evs
            total_bc_updated += tenant_bc
            print(
                f"Tenant {t.idtenant} ({t.nombre}): {len(selected_units)} unidades verificadas | "
                f"+{tenant_evs} eventos | {tenant_bc} registros blockchain actualizados",
                flush=True,
            )

        if dry_run:
            db.rollback()
            print(f"[DRY-RUN] Sin cambios persistidos. Se crearian +{total_events_created} eventos.", flush=True)
        else:
            db.commit()
            print(
                f"[OK] Seed Prompt 4 completado: {total_units_updated} unidades actualizadas, "
                f"+{total_events_created} eventos, {total_bc_updated} anclajes blockchain confirmados.",
                flush=True,
            )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed idempotente de cadenas de trazabilidad (Prompt 4)")
    parser.add_argument("--dry-run", action="store_true", help="Simula sin persistir cambios")
    args = parser.parse_args()
    run_seed_traceability(dry_run=args.dry_run)
