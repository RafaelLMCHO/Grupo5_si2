"""Reparación de datos de demostración de CU-041 / CU-043 ya cargados en una base.

Problemas que corrige (solo en filas de demo marcadas, nunca en datos reales):
  1. Las órdenes de servicio (`OS-DEMO-%`) y transferencias de demo (`TR<4 dígitos>A|P…`) llevan
     txhash/payloadhash inventados (no existen en la cadena): se ponen en NULL («No anclado»).
  2. Transferencias pendientes/aceptadas sin propietario coherente: se crea el propietario vigente
     (pendiente) o el historial cedente→receptor (aceptada) para que la unidad tenga dueño.
  3. Las denuncias `DEN-<id>-%` no tienen hash ni propietario propio: solo se cuentan (sin cambios).

Uso (desde trazabilidad/backend, con DATABASE_URL apuntando a la base objetivo):
  python repair_repechaje_demo.py                  # dry-run (por defecto): simula y descarta
  python repair_repechaje_demo.py --apply          # aplica y guarda el manifiesto
  python repair_repechaje_demo.py --revert         # deshace lo aplicado (según el manifiesto)
Base remota (no localhost): ALLOW_REMOTE_SEED=1 y, para escribir, --confirm-remote.
Idempotente: una segunda ejecución no encuentra nada que cambiar.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import timedelta
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, engine
from app.packages.p4_trazabilidad.models.cu044_dispositivos_reportados.reporte_robo import ReporteRobo
from app.packages.p5_comercial.controllers.cu043_transferencias.transfer_service import ALFABETO_CODIGO, LARGO_CODIGO
from app.packages.p5_comercial.models.cu041_reparaciones.orden_servicio import OrdenServicio
from app.packages.p5_comercial.models.cu043_transferencias.transferencia import (
    PropietarioUnidad, TransferenciaPropiedad,
)

MANIFEST = Path(__file__).with_name("repair_repechaje_manifest.json")
HOSTS_LOCALES = ("localhost", "127.0.0.1")
PREFIJO_ORDEN = "OS-DEMO-"
PATRON_TRANSFERENCIA = re.compile(r"^TR[0-9]{4}[AP][0-9A-Z]*$")
PATRON_DENUNCIA = re.compile(r"^DEN-[0-9]+-")


def es_transferencia_semilla(codigo: Optional[str]) -> bool:
    """TR0002A1, TR0002P3…; descarta los códigos reales (10 caracteres del alfabeto sin 0/1/I/O)."""
    if not codigo or not PATRON_TRANSFERENCIA.match(codigo):
        return False
    real = len(codigo) == LARGO_CODIGO and all(c in ALFABETO_CODIGO for c in codigo)
    return not real


class Cambios:
    def __init__(self) -> None:
        self.hashes: list[dict] = []        # {"tabla","id","txhash","payloadhash"} (valores anteriores)
        self.propietarios_creados: list[int] = []
        self.propietarios_modificados: list[dict] = []   # {"id","hasta"} (valor anterior)
        self.avisos: list[str] = []
        self.denuncias = 0

    def resumen(self) -> str:
        return (f"hashes falsos anulados={len(self.hashes)}, propietarios creados={len(self.propietarios_creados)}, "
                f"propietarios cerrados={len(self.propietarios_modificados)}, denuncias revisadas={self.denuncias}")

    def a_json(self) -> dict:
        return {"hashes": self.hashes, "propietarios_creados": self.propietarios_creados,
                "propietarios_modificados": self.propietarios_modificados}

    def vacio(self) -> bool:
        return not (self.hashes or self.propietarios_creados or self.propietarios_modificados)


def _anular_hashes(db: Session, idtenant: int, cambios: Cambios) -> None:
    ordenes = db.execute(select(OrdenServicio).where(
        OrdenServicio.idtenant == idtenant, OrdenServicio.codigoorden.like(f"{PREFIJO_ORDEN}%"),
    )).scalars().all()
    transferencias = [t for t in db.execute(select(TransferenciaPropiedad).where(
        TransferenciaPropiedad.idtenant == idtenant, TransferenciaPropiedad.codigo.like("TR%"),
    )).scalars().all() if es_transferencia_semilla(t.codigo)]
    for tabla, filas, clave in (("ordenservicio", ordenes, "idorden"),
                                ("transferenciapropiedad", transferencias, "idtransferencia")):
        for fila in filas:
            if fila.txhash is None and fila.payloadhash is None:
                continue
            cambios.hashes.append({"tabla": tabla, "id": getattr(fila, clave),
                                   "txhash": fila.txhash, "payloadhash": fila.payloadhash})
            fila.txhash = None
            fila.payloadhash = None
    db.flush()


def _propietarios_de(db: Session, idunidad: int) -> list[PropietarioUnidad]:
    return list(db.execute(select(PropietarioUnidad).where(
        PropietarioUnidad.idunidad == idunidad).order_by(PropietarioUnidad.desde, PropietarioUnidad.idpropietario)
    ).scalars())


def _crear_propietario(db: Session, cambios: Cambios, **datos) -> PropietarioUnidad:
    fila = PropietarioUnidad(**datos)
    db.add(fila)
    db.flush()
    cambios.propietarios_creados.append(fila.idpropietario)
    return fila


def _reparar_propietarios(db: Session, idtenant: int, cambios: Cambios) -> None:
    transferencias = [t for t in db.execute(select(TransferenciaPropiedad).where(
        TransferenciaPropiedad.idtenant == idtenant, TransferenciaPropiedad.codigo.like("TR%"),
        TransferenciaPropiedad.estado.in_(("pendiente", "aceptada")),
    ).order_by(TransferenciaPropiedad.idunidad, TransferenciaPropiedad.fechasolicitud)).scalars().all()
        if es_transferencia_semilla(t.codigo)]
    for t in transferencias:
        filas = _propietarios_de(db, t.idunidad)
        abierta = next((f for f in filas if f.hasta is None), None)
        del_cedente = [f for f in filas if f.idcliente == t.idcedente]
        etiqueta = f"transferencia {t.codigo} (unidad {t.idunidad})"
        if t.estado == "pendiente":
            if abierta is None and not filas:
                _crear_propietario(db, cambios, idtenant=idtenant, idunidad=t.idunidad, idcliente=t.idcedente,
                                   desde=t.fechasolicitud - timedelta(days=1), origen="venta")
            elif abierta is not None and abierta.idcliente != t.idcedente:
                cambios.avisos.append(f"{etiqueta}: el propietario vigente no es el cedente; sin cambios.")
            elif abierta is None:
                cambios.avisos.append(f"{etiqueta}: historial cerrado sin dueño vigente; sin cambios.")
            continue
        # aceptada: debe existir la fila del receptor ligada a la transferencia y la del cedente
        if t.idreceptor is None:
            cambios.avisos.append(f"{etiqueta}: aceptada sin receptor; sin cambios.")
            continue
        fin = t.fecharespuesta or t.fechasolicitud
        if any(f.idtransferencia == t.idtransferencia for f in filas):
            if not del_cedente:   # el receptor existe pero falta el tramo anterior del cedente
                _crear_propietario(db, cambios, idtenant=idtenant, idunidad=t.idunidad, idcliente=t.idcedente,
                                   desde=min(f.desde for f in filas) - timedelta(days=1), hasta=min(f.desde for f in filas),
                                   origen="venta")
            continue
        if abierta is not None and abierta.idcliente == t.idcedente:
            cambios.propietarios_modificados.append({"id": abierta.idpropietario, "hasta": None})
            abierta.hasta = fin
            db.flush()
        elif abierta is not None or filas:
            cambios.avisos.append(f"{etiqueta}: historial incoherente con la transferencia; sin cambios.")
            continue
        else:
            _crear_propietario(db, cambios, idtenant=idtenant, idunidad=t.idunidad, idcliente=t.idcedente,
                               desde=t.fechasolicitud - timedelta(days=1), hasta=fin, origen="venta")
        _crear_propietario(db, cambios, idtenant=idtenant, idunidad=t.idunidad, idcliente=t.idreceptor,
                           desde=fin, origen="transferencia", idtransferencia=t.idtransferencia)


def reparar_empresa(db: Session, idtenant: int) -> Cambios:
    cambios = Cambios()
    _anular_hashes(db, idtenant, cambios)
    _reparar_propietarios(db, idtenant, cambios)
    cambios.denuncias = sum(1 for (n,) in db.execute(select(ReporteRobo.numerodenuncia).where(
        ReporteRobo.idtenant == idtenant, ReporteRobo.numerodenuncia.like("DEN-%"))) if PATRON_DENUNCIA.match(n or ""))
    return cambios


def revertir_empresa(db: Session, datos: dict) -> None:
    from sqlalchemy import delete
    modelos = {"ordenservicio": (OrdenServicio, OrdenServicio.idorden),
               "transferenciapropiedad": (TransferenciaPropiedad, TransferenciaPropiedad.idtransferencia)}
    for fila in datos.get("hashes", []):
        modelo, columna = modelos[fila["tabla"]]
        objeto = db.execute(select(modelo).where(columna == fila["id"])).scalar_one_or_none()
        if objeto is not None:
            objeto.txhash = fila["txhash"]
            objeto.payloadhash = fila["payloadhash"]
    # primero se borran los creados (si no, dos filas abiertas chocarían con el índice único)
    for idpropietario in reversed(datos.get("propietarios_creados", [])):
        db.execute(delete(PropietarioUnidad).where(PropietarioUnidad.idpropietario == idpropietario))
    db.flush()
    for fila in datos.get("propietarios_modificados", []):
        objeto = db.get(PropietarioUnidad, fila["id"])
        if objeto is not None:
            objeto.hasta = fila["hasta"]
    db.flush()


def empresas_con_filas_demo(db: Session) -> list[int]:
    ids = set(db.execute(select(OrdenServicio.idtenant).where(OrdenServicio.codigoorden.like(f"{PREFIJO_ORDEN}%"))).scalars())
    for idtenant, codigo in db.execute(select(TransferenciaPropiedad.idtenant, TransferenciaPropiedad.codigo).where(
            TransferenciaPropiedad.codigo.like("TR%"))):
        if es_transferencia_semilla(codigo):
            ids.add(idtenant)
    return sorted(ids)


def permiso_para_ejecutar(host: Optional[str], escribe: bool, confirm_remote: bool, entorno: dict) -> Optional[str]:
    if (host or "").lower() in HOSTS_LOCALES:
        return None
    if entorno.get("ALLOW_REMOTE_SEED") != "1":
        return "Host remoto: defina ALLOW_REMOTE_SEED=1 para continuar."
    if escribe and not confirm_remote:
        return "Host remoto: para escribir agregue la bandera --confirm-remote."
    return None


def _leer_manifiesto() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}


def _guardar_manifiesto(datos: dict) -> None:
    temporal = MANIFEST.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")
    temporal.replace(MANIFEST)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Repara hashes falsos y propietarios de la demo CU-041/CU-043")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--dry-run", action="store_true", help="Simula y descarta (por defecto)")
    modo.add_argument("--apply", action="store_true")
    modo.add_argument("--revert", action="store_true")
    parser.add_argument("--confirm-remote", action="store_true")
    args = parser.parse_args(argv)
    if sys.platform.startswith("win"):
        sys.stdout.reconfigure(encoding="utf-8")

    url = engine.url
    nombre_modo = "REVERT" if args.revert else "APPLY" if args.apply else "DRY-RUN"
    print(f"Base de datos: host={url.host} puerto={url.port} nombre={url.database} | modo {nombre_modo}")
    motivo = permiso_para_ejecutar(url.host, args.apply or args.revert, args.confirm_remote, os.environ)
    if motivo:
        print(f"[RECHAZADO] {motivo}")
        return 2

    clave_base = f"{url.host}/{url.database}"
    manifiesto = _leer_manifiesto()
    de_esta_base = manifiesto.get(clave_base, {})
    errores = 0
    with SessionLocal() as sondeo:
        tenants = sorted(int(k) for k in de_esta_base) if args.revert else empresas_con_filas_demo(sondeo)
    if not tenants:
        print("No hay nada que " + ("revertir (manifiesto vacío)." if args.revert else "reparar."))
        return 0
    for idtenant in tenants:
        db = SessionLocal()
        try:
            print(f"\n== empresa {idtenant}")
            if args.revert:
                revertir_empresa(db, de_esta_base[str(idtenant)])
                db.commit()
                del de_esta_base[str(idtenant)]
                manifiesto[clave_base] = de_esta_base
                _guardar_manifiesto(manifiesto)
                print("  Revertido.")
                continue
            cambios = reparar_empresa(db, idtenant)
            for aviso in cambios.avisos:
                print(f"  [aviso] {aviso}")
            print(f"  {cambios.resumen()}")
            if args.apply:
                if not cambios.vacio():
                    previo = de_esta_base.get(str(idtenant), {"hashes": [], "propietarios_creados": [],
                                                              "propietarios_modificados": []})
                    nuevo = cambios.a_json()
                    for k in previo:
                        previo[k].extend(nuevo[k])
                    de_esta_base[str(idtenant)] = previo
                    manifiesto[clave_base] = de_esta_base
                    _guardar_manifiesto(manifiesto)   # antes del commit: nunca queda un cambio sin registrar
                db.commit()
                print("  Aplicado." if not cambios.vacio() else "  Nada que cambiar.")
            else:
                db.rollback()
                print("  (dry-run: no se guardó nada)")
        except Exception as exc:
            db.rollback()
            errores += 1
            print(f"  [ERROR] {type(exc).__name__}: {exc}\n  Se revirtió la transacción de esta empresa.")
        finally:
            db.close()
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
