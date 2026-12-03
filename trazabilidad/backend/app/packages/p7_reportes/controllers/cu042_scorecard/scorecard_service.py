"""CU-042 - Cálculo del scorecard de proveedores y transportistas.

El puntaje se calcula EN VIVO con las tablas existentes (sin tablas nuevas, ADR-019).
Cada métrica se agrega en SQL con GROUP BY (sin N+1); las fórmulas son funciones puras.
"""
from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy import Date, and_, case, cast, func, select
from sqlalchemy.orm import Session

from app.models.cu013_actores_cadena.actor import ActorCadena
from app.packages.p2_catalogo.models.cu010_ordenes_compra.purchase import Compra
from app.packages.p2_catalogo.models.cu012_recepciones.reception import RecepcionCompra
from app.packages.p4_trazabilidad.models.cu019_envios_logisticos.shipment import Envio
from app.packages.p4_trazabilidad.models.cu020_asignacion_unidades_envio.shipment_unit import EnvioUnidad
from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import (
    Alerta, EventoUnidad,
)

# ---------------------------------------------------------------------------
# CONSTANTES DE LA FÓRMULA (único lugar; explican el puntaje en la defensa)
# ---------------------------------------------------------------------------
# Proveedor: puntaje = 100 - 40*pct_parciales - 30*pct_rechazadas
#                         - min(30, max(0, dias_prom_recepcion - 7) * 3)
PESO_PARCIALES = 40          # % de recepciones parciales (0..1) resta hasta 40 pts
PESO_RECHAZADAS = 30         # % de compras con recepción rechazada resta hasta 30 pts
DIAS_RECEPCION_TOLERADOS = 7 # hasta 7 días entre compra y recepción no penaliza
PENAL_POR_DIA_DEMORA = 3     # cada día extra resta 3 pts...
TOPE_PENAL_DEMORA = 30       # ...con un tope de 30 pts
# Transportista: puntaje = 100 - 50*(1 - pct_a_tiempo) - min(30, retraso_prom*5)
#                           - min(20, incidentes_por_envio*20)
PESO_NO_A_TIEMPO = 50
PENAL_POR_DIA_RETRASO = 5
TOPE_PENAL_RETRASO = 30
PENAL_INCIDENTES = 20
TOPE_PENAL_INCIDENTES = 20
# Semáforo
UMBRAL_VERDE = 80
UMBRAL_AMARILLO = 60
# Alertas de transporte que cuentan como "incidente" de condiciones
TIPOS_INCIDENTE = ("temperatura", "humedad", "vibracion")
MESES_POR_DEFECTO = 12
MAX_MESES = 36

TIPO_PROVEEDOR = "PROVEEDOR_EEUU"
TIPO_TRANSPORTISTA = "TRANSPORTISTA_INTERNACIONAL"


# ------------------------- funciones puras ---------------------------------
def semaforo(puntaje: Optional[int]) -> str:
    if puntaje is None:
        return "sin_datos"
    if puntaje >= UMBRAL_VERDE:
        return "verde"
    if puntaje >= UMBRAL_AMARILLO:
        return "amarillo"
    return "rojo"


def _acotar(valor: float) -> int:
    return int(round(max(0.0, min(100.0, valor))))


def puntaje_proveedor(m: dict) -> Optional[int]:
    if not m["compras"]:
        return None
    penal_demora = min(
        TOPE_PENAL_DEMORA,
        max(0.0, m["dias_promedio_recepcion"] - DIAS_RECEPCION_TOLERADOS) * PENAL_POR_DIA_DEMORA,
    )
    return _acotar(100 - PESO_PARCIALES * m["pct_recepciones_parciales"]
                   - PESO_RECHAZADAS * m["pct_compras_rechazadas"] - penal_demora)


def puntaje_transportista(m: dict) -> Optional[int]:
    if not m["envios"]:
        return None
    return _acotar(
        100 - PESO_NO_A_TIEMPO * (1 - m["pct_entregas_a_tiempo"])
        - min(TOPE_PENAL_RETRASO, m["retraso_promedio_dias"] * PENAL_POR_DIA_RETRASO)
        - min(TOPE_PENAL_INCIDENTES, m["incidentes_por_envio"] * PENAL_INCIDENTES)
    )


def rango_por_defecto(desde: Optional[date], hasta: Optional[date], hoy: date) -> Tuple[date, date]:
    hasta = hasta or hoy
    desde = desde or (hasta - timedelta(days=365))
    return desde, hasta


def meses_del_rango(desde: date, hasta: date) -> List[str]:
    meses, y, m = [], desde.year, desde.month
    while (y, m) <= (hasta.year, hasta.month):
        meses.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return meses


def _ratio(a: float, b: float) -> float:
    return (a / b) if b else 0.0


# ------------------------- agregaciones SQL --------------------------------
def _clave_mes(col):
    return func.to_char(col, "YYYY-MM")


def metricas_proveedores(db: Session, tenant_id: int, desde: date, hasta: date, hoy: date,
                         idactor: Optional[int] = None, por_mes: bool = False) -> Dict[tuple, dict]:
    """Una consulta para compras y otra para recepciones, ambas con GROUP BY."""
    mes = _clave_mes(Compra.fechacompra)
    cols = [Compra.idproveedor] + ([mes] if por_mes else [])
    filtro = [Compra.idtenant == tenant_id, Compra.fechacompra >= desde, Compra.fechacompra <= hasta]
    if idactor:
        filtro.append(Compra.idproveedor == idactor)
    futura = Compra.fechacompra > hoy

    compras = db.execute(
        select(*cols,
               func.count().filter(and_(~futura, Compra.estado != "cancelada")).label("validas"),
               func.count().filter(futura).label("futuras"))
        .where(*filtro).group_by(*cols)
    ).all()

    dias = cast(RecepcionCompra.fecharecepcion, Date) - Compra.fechacompra
    rec_valida = and_(dias >= 0, ~futura, Compra.estado != "cancelada",
                      cast(RecepcionCompra.fecharecepcion, Date) <= hoy)
    recepciones = db.execute(
        select(*cols,
               func.count().filter(rec_valida).label("recepciones"),
               func.count().filter(and_(rec_valida, RecepcionCompra.estado == "parcial")).label("parciales"),
               func.coalesce(func.sum(case((rec_valida, dias), else_=0)), 0).label("suma_dias"),
               func.count(func.distinct(case((and_(rec_valida, RecepcionCompra.estado == "rechazada"),
                                              Compra.idcompra)))).label("rechazadas"),
               func.count().filter(and_(~futura, ~rec_valida)).label("rec_invalidas"))
        .select_from(RecepcionCompra)
        .join(Compra, Compra.idcompra == RecepcionCompra.idcompra)
        .where(*filtro).group_by(*cols)
    ).all()

    rec = {tuple(r[:len(cols)]): r for r in recepciones}
    salida: Dict[tuple, dict] = {}
    for c in compras:
        clave = tuple(c[:len(cols)])
        validas, futuras = c[len(cols)], c[len(cols) + 1]
        r = rec.get(clave)
        n_rec = r.recepciones if r else 0
        salida[clave] = {
            "compras": validas,
            "recepciones": n_rec,
            "pct_recepciones_parciales": round(_ratio(r.parciales if r else 0, n_rec), 4),
            "pct_compras_rechazadas": round(_ratio(r.rechazadas if r else 0, validas), 4),
            # Sin recepciones aún no se penaliza demora (se asume el umbral tolerado).
            "dias_promedio_recepcion": round(_ratio(r.suma_dias, n_rec), 2) if n_rec else float(DIAS_RECEPCION_TOLERADOS),
            "excluidos": futuras + (r.rec_invalidas if r else 0),
        }
    return salida


def metricas_transportistas(db: Session, tenant_id: int, desde: date, hasta: date, ahora: datetime,
                            idactor: Optional[int] = None, por_mes: bool = False) -> Dict[tuple, dict]:
    mes = _clave_mes(Envio.fechasalida)
    cols = [Envio.idtransportista] + ([mes] if por_mes else [])
    filtro = [
        Envio.idtenant == tenant_id, Envio.idtransportista.is_not(None), Envio.estado == "entregado",
        Envio.fechasalida >= datetime.combine(desde, datetime.min.time()),
        Envio.fechasalida < datetime.combine(hasta + timedelta(days=1), datetime.min.time()),
    ]
    if idactor:
        filtro.append(Envio.idtransportista == idactor)
    valido = and_(
        Envio.fechaentrega.is_not(None), Envio.fechaestimada.is_not(None),
        Envio.fechaentrega >= Envio.fechasalida, Envio.fechaentrega <= ahora, Envio.fechasalida <= ahora,
    )
    tarde = and_(valido, Envio.fechaentrega > Envio.fechaestimada)
    dias_tarde = func.extract("epoch", Envio.fechaentrega - Envio.fechaestimada) / 86400.0
    filas = db.execute(
        select(*cols,
               func.count().filter(valido).label("envios"),
               func.count().filter(and_(valido, Envio.fechaentrega <= Envio.fechaestimada)).label("a_tiempo"),
               func.count().filter(tarde).label("tardios"),
               func.coalesce(func.sum(case((tarde, dias_tarde), else_=0.0)), 0.0).label("suma_retraso"),
               func.count().filter(~valido).label("excluidos"))
        .where(*filtro).group_by(*cols)
    ).all()

    # Incidentes: alertas de condiciones de transporte ligadas por evento a unidades del envío
    # y detectadas durante su ventana salida-entrega (el evento no guarda idenvio; ver ADR-019).
    inc = db.execute(
        select(*cols, func.count(func.distinct(Alerta.idalerta)).label("incidentes"))
        .select_from(Envio)
        .join(EnvioUnidad, EnvioUnidad.idenvio == Envio.idenvio)
        .join(EventoUnidad, EventoUnidad.idunidad == EnvioUnidad.idunidad)
        .join(Alerta, and_(Alerta.idevento == EventoUnidad.idevento, Alerta.idtenant == tenant_id))
        .where(*filtro, valido, Alerta.tipoalerta.in_(TIPOS_INCIDENTE),
               Alerta.fechadeteccion >= Envio.fechasalida, Alerta.fechadeteccion <= Envio.fechaentrega)
        .group_by(*cols)
    ).all()
    incidentes = {tuple(r[:len(cols)]): r.incidentes for r in inc}

    salida: Dict[tuple, dict] = {}
    for f in filas:
        clave = tuple(f[:len(cols)])
        n = f.envios
        salida[clave] = {
            "envios": n,
            "pct_entregas_a_tiempo": round(_ratio(f.a_tiempo, n), 4),
            "retraso_promedio_dias": round(_ratio(float(f.suma_retraso), f.tardios), 2),
            "incidentes": incidentes.get(clave, 0),
            "incidentes_por_envio": round(_ratio(incidentes.get(clave, 0), n), 4),
            "excluidos": f.excluidos,
        }
    return salida


# ------------------------- armado de respuestas ----------------------------
_VACIO_PROV = {"compras": 0, "recepciones": 0, "pct_recepciones_parciales": None,
               "pct_compras_rechazadas": None, "dias_promedio_recepcion": None, "excluidos": 0}
_VACIO_TRANS = {"envios": 0, "pct_entregas_a_tiempo": None, "retraso_promedio_dias": None,
                "incidentes": 0, "incidentes_por_envio": None, "excluidos": 0}


def _puntuar(tipo: str, m: dict) -> Optional[int]:
    return puntaje_proveedor(m) if tipo == "providers" else puntaje_transportista(m)


def _normalizar(tipo: str, m: Optional[dict]) -> dict:
    return m if m and (m.get("compras") or m.get("envios")) else {**(_VACIO_PROV if tipo == "providers" else _VACIO_TRANS),
                                                                   "excluidos": (m or {}).get("excluidos", 0)}


def construir_item(tipo: str, actor: ActorCadena, m: Optional[dict]) -> dict:
    m = _normalizar(tipo, m)
    puntaje = _puntuar(tipo, m)
    base = m["compras"] if tipo == "providers" else m["envios"]
    return {
        "idactor": actor.idactor, "nombre": actor.razonsocial or actor.nombre, "tipoactor": actor.tipoactor,
        "puntaje": puntaje, "semaforo": semaforo(puntaje), "base_calculo": base,
        "registros_excluidos": m["excluidos"],
        "metricas": {k: v for k, v in m.items() if k != "excluidos"},
    }


def tendencia_mensual(tipo: str, desde: date, hasta: date, por_mes: Dict[tuple, dict], idactor: int) -> List[dict]:
    serie = []
    for mes in meses_del_rango(desde, hasta):
        m = por_mes.get((idactor, mes))
        puntaje = _puntuar(tipo, m) if m else None
        base = (m["compras"] if tipo == "providers" else m["envios"]) if m else 0
        serie.append({"mes": mes, "puntaje": puntaje, "semaforo": semaforo(puntaje), "base_calculo": base})
    return serie


def listar_actores(db: Session, tenant_id: int, tipo: str, q: Optional[str] = None,
                   idactor: Optional[int] = None) -> List[ActorCadena]:
    tipoactor = TIPO_PROVEEDOR if tipo == "providers" else TIPO_TRANSPORTISTA
    stmt = select(ActorCadena).where(ActorCadena.idtenant == tenant_id, ActorCadena.tipoactor == tipoactor)
    if idactor:
        stmt = stmt.where(ActorCadena.idactor == idactor)
    if q:
        patron = f"%{q.strip()}%"
        stmt = stmt.where(ActorCadena.nombre.ilike(patron) | ActorCadena.razonsocial.ilike(patron))
    return list(db.execute(stmt).scalars().all())
