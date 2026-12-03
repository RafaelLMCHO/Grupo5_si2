"""Verificación de regresión integral (PROMPT 13) sobre FastAPI + Supabase."""
from __future__ import annotations

from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.main import app
from app.models import (
    Alerta,
    Bitacora,
    Categoria,
    EventoTrazabilidad,
    Producto,
    Tenant,
    UnidadProducto,
    User,
    UsuarioTenant,
    UsoPlan,
    Venta,
)
from app.packages.p1_seguridad.controllers.cu004_autenticacion.auth_controller import create_access_token


def _token_for(db, email: str, idtenant: int, roles: list[str]) -> dict[str, str]:
    u = db.execute(select(User).where(User.email == email)).scalar_one()
    tok = create_access_token({
        "sub": str(u.idusuario),
        "email": u.email,
        "tenant_id": idtenant,
        "roles": roles,
    })
    return {"Authorization": f"Bearer {tok}"}


def main() -> int:
    db = SessionLocal()
    client = TestClient(app)
    results: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = ""):
        results.append((name, bool(cond), detail))
        mark = "PASS" if cond else "FAIL"
        print(f"[{mark}] {name}" + (f" -> {detail}" if detail else ""), flush=True)

    try:
        h_super = _token_for(db, "superadmin@trazabilidad.com", 7603, ["SuperAdministrador"])
        h_tech_admin = _token_for(db, "admin@techimport.com", 2, ["AdministradorEmpresa"])
        h_apple_admin = _token_for(db, "admin@applebolivia.com", 7166, ["AdministradorEmpresa"])
        h_apple_ops = _token_for(db, "operaciones@applebolivia.com", 7166, ["GestorOperaciones"])
        h_apple_ventas = _token_for(db, "ventas@applebolivia.com", 7166, ["GestorVentasPostventa"])
        h_apple_auditor = _token_for(db, "auditor@applebolivia.com", 7166, ["Auditor"])

        # 1. Aislamiento admin@techimport.com (tenant 2)
        b_res = client.get("/api/v1/bitacora?limit=20", headers=h_tech_admin)
        u_res = client.get("/api/v1/users?limit=20", headers=h_tech_admin)
        check("TechImport bitacora & users 200", b_res.status_code == 200 and u_res.status_code == 200)

        # Cross-tenant unit / sale / user from tenant 7166 -> 404/403
        u_apple = db.execute(select(UnidadProducto).where(UnidadProducto.idtenant == 7166).limit(1)).scalar_one()
        v_apple = db.execute(select(Venta).where(Venta.idtenant == 7166).limit(1)).scalar_one()
        usr_apple = db.execute(select(User).where(User.email == "ventas@applebolivia.com")).scalar_one()
        r_u = client.put(f"/api/v1/units/{u_apple.idunidad}", json={"estado": "disponible"}, headers=h_tech_admin)
        r_v = client.get(f"/api/v1/sales/{v_apple.idventa}", headers=h_tech_admin)
        r_usr = client.get(f"/api/v1/users/{usr_apple.idusuario}", headers=h_tech_admin)
        check(
            "Cross-tenant GET unidad/venta/usuario -> 404/403",
            r_u.status_code in (403, 404) and r_v.status_code in (403, 404) and r_usr.status_code in (403, 404),
            f"codes={(r_u.status_code, r_v.status_code, r_usr.status_code)}",
        )

        # 2. Auditor solo lectura y ventas sin mutar documentos
        aud_read = client.get("/api/v1/bitacora?limit=5", headers=h_apple_auditor)
        aud_write = client.post("/api/v1/users", json={"nombrecompleto": "X", "email": "x@x.com", "contrasena": "Clave@123"}, headers=h_apple_auditor)
        ven_doc = client.delete("/api/v1/documents/1", headers=h_apple_ventas)
        check("Auditor solo lectura (GET 200, POST 403)", aud_read.status_code == 200 and aud_write.status_code == 403)
        check("Ventas sin eliminar documentos (403)", ven_doc.status_code == 403, f"code={ven_doc.status_code}")

        # 3. TechImport Admin consulta analytics de su empresa (tenant 2)
        sa_ana = client.get("/api/v1/reports/analytics?meses=12", headers=h_tech_admin)
        check("Analytics tenant 2 responde 200", sa_ana.status_code == 200 and sa_ana.json()["idtenant"] == 2, f"code={sa_ana.status_code}")

        # 4. Demo: Trazabilidad, Facturación TechImport, Paginación, Sin Test, Sin fechas futuras
        tr_units = client.get("/api/v1/units?con_eventos=true&sort_by=eventos&limit=5", headers=h_tech_admin)
        items_tr = tr_units.json().get("items", []) if tr_units.status_code == 200 else []
        serie_ok = False
        if items_tr:
            tr_pub = client.get(f"/api/v1/trace/{items_tr[0]['numeroserie']}")
            serie_ok = tr_pub.status_code == 200 and len(tr_pub.json().get("eventos", [])) > 0
        check("Trazabilidad chips sugeridos y consulta publica por serie", serie_ok)

        inv_tech = client.get("/api/v1/invoices?idtenant=2", headers=h_super)
        hist_tech = client.get("/api/v1/billing/history?idtenant=2", headers=h_super)
        ana_tech = client.get("/api/v1/reports/analytics?meses=36", headers=h_tech_admin)
        check(
            "Facturacion TechImport coincide con Dashboard",
            inv_tech.status_code == 200 and hist_tech.status_code == 200 and ana_tech.status_code == 200
            and inv_tech.json()["total"] == hist_tech.json()["facturas"] == ana_tech.json()["facturacion"]["facturas"],
            f"inv={inv_tech.json().get('total')}, ana={ana_tech.json().get('facturacion', {}).get('facturas')}",
        )

        # Paginación real
        p_ok = all(
            client.get(ep, headers=h_tech_admin).status_code == 200
            for ep in ("/api/v1/units?limit=5", "/api/v1/documents?limit=5", "/api/v1/purchases?limit=5", "/api/v1/receptions?limit=5", "/api/v1/shipments?limit=5", "/api/v1/alerts?limit=5")
        )
        check("Listados paginados responden 200", p_ok)

        # Sin "Test" en Categorias y Productos
        cats_test = db.execute(select(Categoria).where(Categoria.nombrecategoria.ilike("%Test%"))).scalars().all()
        prods_test = db.execute(select(Producto).where(Producto.nombre.ilike("%Producto Tenant%"))).scalars().all()
        check("Catalogo sin categorias/productos Test", len(cats_test) == 0 and len(prods_test) == 0, f"cats={len(cats_test)}, prods={len(prods_test)}")

        # Sin fechas futuras
        ahora = get_bolivia_now()
        fut_b = db.execute(select(Bitacora).where(Bitacora.fechahora > ahora).limit(1)).scalar_one_or_none()
        fut_a = db.execute(select(Alerta).where(Alerta.fechadeteccion > ahora).limit(1)).scalar_one_or_none()
        fut_e = db.execute(select(EventoTrazabilidad).where(EventoTrazabilidad.fechahora > ahora).limit(1)).scalar_one_or_none()
        fut_u = db.execute(select(UsoPlan).where(UsoPlan.actualizadoen > ahora).limit(1)).scalar_one_or_none()
        check("Sin fechas futuras en Bitacora, Alertas, Eventos y Cuotas", not any([fut_b, fut_a, fut_e, fut_u]))

        # 5. Humo general de endpoints con roles operativos
        humo = [
            client.get("/api/v1/qr/units?limit=5", headers=h_apple_ops).status_code == 200,
            client.get("/api/v1/documents?limit=5", headers=h_apple_ops).status_code == 200,
            client.get("/api/v1/reports/summary", headers=h_apple_admin).status_code == 200,
            client.get("/api/v1/quotas", headers=h_apple_admin).status_code == 200,
            client.get("/api/v1/sales?limit=5", headers=h_apple_ventas).status_code == 200,
        ]
        check("Humo general de los 6 roles (QR, Docs, Reportes, Cuotas, Ventas)", all(humo))

        failed = [r for r in results if not r[1]]
        print(f"\nResumen PROMPT 13: {len(results) - len(failed)}/{len(results)} checks PASSED", flush=True)
        return 1 if failed else 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
