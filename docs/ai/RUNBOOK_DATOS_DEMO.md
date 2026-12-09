# Runbook — Datos de demo de CU-041 a CU-044

Script: `trazabilidad/backend/seed_repechaje_demo.py`. Probado el 08/12/2026 en la base local `blacktest_demo`.

## 1. Probar los CU en local (con la base ya poblada)

En PowerShell, backend:

```powershell
cd d:\proyectos\Grupo5\trazabilidad\backend
$env:DATABASE_URL = (Get-Content .env | Select-String '^DATABASE_URL=').Line.Split('=',2)[1] -replace '/BLACK$','/blacktest_demo'
uvicorn app.main:app --port 8000
```

La variable de entorno tiene prioridad sobre `.env`, así que `BLACK` no se toca. Web, en otra terminal: `cd trazabilidad\frontend; npm start` y abrir `http://localhost:4200`.

### Cuentas

La contraseña es la demo de `seed.py` (variable `SEED_PASSWORD`; ver credenciales demo en `HANDOFF_LATEST.md`). En «empresa» del login se puede escribir el id.

| Empresa (id) | Gestión | Consumidores (app móvil) |
| :- | :- | :- |
| Apple Bolivia SRL (7166), la principal | `admin@applebolivia.com` | `consumidor1..3@applebolivia.com` |
| TechImport (2) | `admin@techimport.com` | `consumidor1..3@techimport.com` |
| iStore (1) | `admin@istore.com` | `consumidor1..3@istore.com` |

### Qué mirar

| CU | Pantalla | Qué hay |
| :- | :- | :- |
| CU-041 | `/repairs`; móvil «Mis Reparaciones» | 36 órdenes en la principal y 12 en las otras, en los 6 estados, con y sin garantía. Cada consumidor tiene 3 (entregada, en reparación, lista). |
| CU-042 | `/scorecard` | Verde, amarillo, rojo y «sin datos». «Pacific Wholesale Miami» no tiene compras en 12 meses: al ampliar el rango aparece con puntaje. |
| CU-043 | `/transfers`; móvil «Transferir mi dispositivo» | Una transferencia en cada estado. `consumidor1` tiene la pendiente (el código se ve en `/transfers`): aceptarla con `consumidor2` o `consumidor3`. La aceptada deja un historial de 2 propietarios. |
| CU-044 | `/stolen-devices` y consulta pública | 10 reportes en la principal y 8 en las otras. Activos: una unidad en stock (bloquea la venta), un equipo de `consumidor3` (bloquea la transferencia), una en tránsito y un IMEI no registrado. |

El código pendiente **vence a las 72 horas**. Volver a ejecutar `--apply` lo renueva sin duplicar nada. Si ya se aceptó durante una prueba, usar `--revert` y luego `--apply`.

## 2. Comandos del script

```bash
python seed_repechaje_demo.py                    # dry-run (por defecto): muestra y descarta
python seed_repechaje_demo.py --apply            # idempotente
python seed_repechaje_demo.py --revert           # borra lo creado y restaura lo modificado
python seed_repechaje_demo.py --apply --tenants 7166,2
```

- Imprime siempre host y nombre de la base antes de hacer nada.
- Una transacción por empresa: si algo falla, esa empresa queda como estaba.
- Host distinto de `localhost`/`127.0.0.1`: exige `ALLOW_REMOTE_SEED=1`, y además `--confirm-remote` para `--apply` o `--revert`.
- `seed_repechaje_manifest.json` guarda, por base de datos, lo creado y los valores originales. **No se versiona. Sin ese archivo no se puede revertir.**

## 3. Qué crea y qué modifica (por empresa)

| Crea | Cantidad |
| :- | :- |
| Usuarios consumidores y sus clientes | 3 |
| Proveedores y transportistas (NIT `DEMO-…`) | 4 y 3 |
| Órdenes de servicio (`[DEMO]` en la falla) y repuestos | 36 o 12, más repuestos |
| Transferencias (`[DEMO]` en la nota) y filas de propietario | 5 y 13 |
| Reportes de robo (`DEN-DEMO-…`) | 10 u 8 |
| Eventos y alertas de transporte (`[DEMO]`) | 4 |

| Modifica (datos existentes) | Cambio |
| :- | :- |
| Unas 12 ventas | Pasan al cliente de cada consumidor demo. |
| Compras recientes (y 2 antiguas) | Cambian de proveedor y de fecha de compra; algunas quedan `recibida_parcial`. |
| Sus recepciones y detalles | Estado `parcial` y cantidad esperada mayor que la recibida. |
| Hasta 30 envíos entregados | Cambian de transportista y de fecha estimada. |

No crea `txhash` ni `payloadhash`. La única fecha futura es el vencimiento del código pendiente.

## 4. Verificación

El propio script imprime, por empresa, órdenes, transferencias y reportes por estado, el semáforo del scorecard y cuatro controles que deben dar 0 (fechas futuras, dos dueños abiertos, dos reportes activos y dos órdenes abiertas por unidad).

Línea base usada en local (base nueva `blacktest_demo`), en este orden: `alembic upgrade head` → `seed.py` → `seed_plans_subscriptions.py` → histórico de 36 meses (con un manifiesto aparte, para no sobrescribir los versionados) → `seed_traceability_prompt4.py` → `seed_billing_quotas_prompt6.py --apply` → `seed_chronology_prompt7.py --apply` → `seed_fix_prompt7.py --apply` → `seed_cleanup_prompt8.py --apply`.

## 5. Carga en la nube (la ejecuta Beimar a mano)

Ejecutar **desde tu PC**, no desde la consola de Railway: el disco del contenedor se borra en cada despliegue y se perdería el manifiesto.

1. Respaldo de la base de Supabase (panel de Supabase o `pg_dump`).
2. En una terminal nueva, definir `DATABASE_URL` con la cadena de Supabase (no escribirla en archivos del repo).
3. `alembic current` y luego `alembic upgrade head`. Deben aplicarse las migraciones que falten, en particular `d1e2f3a4b5c6` y `e2f3a4b5c6d7`.
4. Definir `SEED_PASSWORD` si no se quiere la contraseña demo pública en un sistema accesible por internet.
5. `ALLOW_REMOTE_SEED=1` y `python seed_repechaje_demo.py` (dry-run). Revisar avisos, conteos y semáforos.
6. `python seed_repechaje_demo.py --apply --confirm-remote`.
7. Guardar `seed_repechaje_manifest.json` en un lugar seguro y revisar las 4 pantallas.
8. Quitar `ALLOW_REMOTE_SEED` y `DATABASE_URL` de la terminal.

### Riesgos

- **Los datos de la nube pueden diferir** de la base local: el script elige con consultas y avisa si faltan ventas, compras o envíos. Revisar el dry-run antes de aplicar.
- **Cambia datos históricos** (sección 3): otros reportes por cliente, proveedor o transportista mostrarán valores distintos.
- El dry-run inserta y luego descarta: no deja filas, pero sí avanza las secuencias de ids.
- `--revert` desactiva (no borra) los usuarios demo que ya iniciaron sesión, porque tienen registros en la bitácora. Si durante la demo se crean ventas o devoluciones sobre los clientes demo, el `--revert` de esa empresa puede fallar y quedar sin cambios.

---

## Reparación de la demo ya desplegada (`repair_repechaje_demo.py`)

Corrige los datos cargados por `seed_repechaje_cu041_cu044.py` (versión anterior, con hashes inventados; ya corregido en el repo). Probado contra una base generada con ese seed: por empresa 20 órdenes `OS-DEMO-<id>-NNN` + 10 transferencias aceptadas (`TR<id>A1`, `A02`…`A10`) pierden el hash falso (30 por empresa; las 10 pendientes `P2`, `P12`…`P20` nunca tuvieron hash) y las 10 pendientes reciben propietario vigente (cedente). Las 20 denuncias por empresa solo se cuentan. Actúa solo en filas de demo marcadas (`OS-DEMO-%`, transferencias `TR<4 dígitos>A|P…`; las denuncias `DEN-<id>-%` solo se cuentan): (1) anula los `txhash`/`payloadhash` inventados (la UI muestra «No anclado») y (2) crea el propietario faltante de las transferencias pendientes/aceptadas. No toca otros datos. Es idempotente, `--dry-run` por defecto y guarda `repair_repechaje_manifest.json` (ignorado por git) para `--revert`.

Instrucciones para Rafael (dueño de la base en Railway), desde `trazabilidad/backend`, con `DATABASE_URL` de la base desplegada en el entorno (no escribirla en archivos del repo):

```bash
export ALLOW_REMOTE_SEED=1
python repair_repechaje_demo.py                          # 1) dry-run: muestra qué cambiaría y no guarda nada
python repair_repechaje_demo.py --apply --confirm-remote # 2) aplica y guarda el manifiesto
python repair_repechaje_demo.py --apply --confirm-remote # 3) (opcional) debe decir «Nada que cambiar»
python repair_repechaje_demo.py --revert --confirm-remote # revertir: restaura hashes y quita/reabre propietarios
```
Sin `ALLOW_REMOTE_SEED=1` el script se niega en hosts no locales; sin `--confirm-remote` se niega a escribir. El manifiesto debe conservarse en la misma máquina para poder revertir.
