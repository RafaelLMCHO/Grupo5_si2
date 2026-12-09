"""repair_repechaje_demo: anula hashes falsos y repara propietarios solo en filas de demo marcadas."""
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

import repair_repechaje_demo as repair
import seed_repechaje_demo as seed_demo
from app.controllers.shared import get_bolivia_now
from app.models import ActorCadena, Tenant, UnidadProducto, User, VarianteProducto
from app.packages.p5_comercial.models.cu041_reparaciones.orden_servicio import OrdenServicio
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import (
    PropietarioUnidad, TransferenciaPropiedad,
)

FALSO = "0x" + "ab" * 32


def _escenario(db):
    ahora = get_bolivia_now()
    marca = uuid.uuid4().hex[:6]
    tenant = Tenant(nombre=f"Rep {marca}", razonsocial="Rep", nit=f"R{marca}", email=f"c@rep{marca}.com", activo=True)
    db.add(tenant)
    db.flush()
    t = tenant.idtenant
    usuario = User(nombrecompleto="U", email=f"u@rep{marca}.com", contrasenahash="x", activo=True)
    db.add(usuario)
    db.flush()
    actores = []
    for nombre in ("Cedente", "Receptor"):
        a = ActorCadena(idtenant=t, nombre=nombre, tipoactor="CONSUMIDOR")
        db.add(a)
        db.flush()
        actores.append(a)
    variante = db.execute(select(VarianteProducto.idvariante).limit(1)).scalar_one()
    unidades = []
    for i in range(4):
        u = UnidadProducto(idtenant=t, idvariante=variante, idrecepciondetalle=None, estado="vendido",
                           numeroserie=f"SNR{marca}{i}", fechaingreso=ahora - timedelta(days=60))
        db.add(u)
        db.flush()
        unidades.append(u)

    def transferencia(codigo, unidad, estado, receptor=None):
        tr = TransferenciaPropiedad(
            idtenant=t, idunidad=unidad.idunidad, idcedente=actores[0].idactor,
            idreceptor=receptor.idactor if receptor else None, codigo=codigo, estado=estado,
            fechasolicitud=ahora - timedelta(days=3), fechavencimiento=ahora + timedelta(days=1),
            fecharespuesta=ahora - timedelta(days=2) if estado == "aceptada" else None,
            txhash=FALSO, payloadhash=FALSO, idusuario=usuario.idusuario)
        db.add(tr)
        db.flush()
        return tr

    pendiente = transferencia("TR0002P1", unidades[0], "pendiente")
    aceptada = transferencia("TR0002A1", unidades[1], "aceptada", actores[1])
    real = transferencia("TRKQ7M3XZP", unidades[2], "pendiente")   # código real: no se toca
    orden = OrdenServicio(idtenant=t, idunidad=unidades[3].idunidad, codigoorden="OS-DEMO-001",
                          descripcionfalla="x", txhash=FALSO, payloadhash=FALSO, idusuario=usuario.idusuario)
    otra = OrdenServicio(idtenant=t, idunidad=unidades[2].idunidad, codigoorden="OS-2026-0001",
                         descripcionfalla="x", txhash=FALSO, payloadhash=FALSO, idusuario=usuario.idusuario)
    db.add_all([orden, otra])
    db.flush()
    return t, pendiente, aceptada, real, orden, otra, unidades, actores


def _duenos(db, idunidad):
    return [(p.idcliente, p.hasta is None, p.origen) for p in repair._propietarios_de(db, idunidad)]


def test_reparar_idempotente_y_reversible(db_session):
    db = db_session
    t, pend, acep, real, orden, otra, unidades, (ced, rec) = _escenario(db)

    cambios = repair.reparar_empresa(db, t)
    assert len(cambios.hashes) == 3                      # 2 transferencias de seed + 1 orden OS-DEMO
    assert pend.txhash is None and acep.txhash is None and orden.txhash is None
    assert real.txhash == FALSO and otra.txhash == FALSO  # filas ajenas intactas
    assert _duenos(db, unidades[0].idunidad) == [(ced.idactor, True, "venta")]
    assert _duenos(db, unidades[1].idunidad) == [(ced.idactor, False, "venta"), (rec.idactor, True, "transferencia")]
    assert _duenos(db, unidades[2].idunidad) == []        # unidad de la transferencia real, sin tocar

    segunda = repair.reparar_empresa(db, t)               # idempotente
    assert segunda.vacio()

    repair.revertir_empresa(db, cambios.a_json())
    db.expire_all()
    assert pend.txhash == FALSO and acep.payloadhash == FALSO and orden.txhash == FALSO
    assert _duenos(db, unidades[0].idunidad) == [] and _duenos(db, unidades[1].idunidad) == []


def test_codigos_de_semilla_vs_reales():
    assert repair.es_transferencia_semilla("TR0002A1")
    assert repair.es_transferencia_semilla("TR7166P12")
    assert not repair.es_transferencia_semilla("KQ7M3XZP2R")
    assert not repair.es_transferencia_semilla("TRKQ7M3XZP")


def test_candado_remoto_reutiliza_reglas():
    assert repair.permiso_para_ejecutar("db.railway.app", True, True, {}) is not None
    assert repair.permiso_para_ejecutar("db.railway.app", True, False, {"ALLOW_REMOTE_SEED": "1"}) is not None
    assert repair.permiso_para_ejecutar("db.railway.app", False, False, {"ALLOW_REMOTE_SEED": "1"}) is None
    assert repair.permiso_para_ejecutar("localhost", True, False, {}) is None


def test_el_seed_no_deja_hashes_ni_transferencias_sin_dueno(db_session):
    """Regresión de las tareas A del prompt: el seed del repo no genera hashes falsos y deja dueño."""
    from tests.test_seed_repechaje_demo import _empresa_con_historia
    db = db_session
    tenant = _empresa_con_historia(db)
    seed_demo.sembrar_empresa(db, tenant, principal=True)
    t = tenant.idtenant
    assert not db.execute(select(OrdenServicio).where(
        OrdenServicio.idtenant == t, OrdenServicio.txhash.is_not(None))).first()
    transf = db.execute(select(TransferenciaPropiedad).where(TransferenciaPropiedad.idtenant == t)).scalars().all()
    assert transf and all(x.txhash is None and x.payloadhash is None for x in transf)
    for x in transf:
        if x.estado in ("pendiente", "aceptada"):
            vigente = db.execute(select(PropietarioUnidad).where(
                PropietarioUnidad.idunidad == x.idunidad, PropietarioUnidad.hasta.is_(None))).scalar_one()
            assert vigente.idcliente == (x.idreceptor if x.estado == "aceptada" else x.idcedente)


def test_seed_cu041_cu044_sin_hashes_falsos_y_con_dueno(db_session, monkeypatch):
    """seed_repechaje_cu041_cu044 (20 por empresa): sin hashes inventados y con propietario coherente."""
    import seed_repechaje_cu041_cu044 as seed20
    from tests.test_seed_repechaje_demo import _empresa_con_historia

    db = db_session
    tenant = _empresa_con_historia(db)
    t = tenant.idtenant
    monkeypatch.setattr(seed20, "DEMO_TENANTS", (t,))

    class _SesionDePrueba:   # reutiliza la transacción de la prueba (sin commit real)
        def __getattr__(self, nombre):
            return getattr(db, nombre)

        def commit(self):
            db.flush()

        def close(self):
            pass

    monkeypatch.setattr(seed20, "SessionLocal", lambda: _SesionDePrueba())
    resumen = seed20.run_seed(dry_run=False)
    assert resumen["ordenes_servicio"] == 20 and resumen["transferencias"] == 20

    ordenes = db.execute(select(OrdenServicio).where(OrdenServicio.idtenant == t)).scalars().all()
    assert len(ordenes) == 20 and all(o.txhash is None and o.payloadhash is None for o in ordenes)
    transf = db.execute(select(TransferenciaPropiedad).where(TransferenciaPropiedad.idtenant == t)).scalars().all()
    assert len(transf) == 20 and all(x.txhash is None and x.payloadhash is None for x in transf)
    for x in transf:
        vigente = db.execute(select(PropietarioUnidad).where(
            PropietarioUnidad.idunidad == x.idunidad, PropietarioUnidad.hasta.is_(None))).scalar_one()
        assert vigente.idcliente == (x.idreceptor if x.estado == "aceptada" else x.idcedente)
    assert repair.reparar_empresa(db, t).vacio()   # el reparador no encuentra nada que corregir
