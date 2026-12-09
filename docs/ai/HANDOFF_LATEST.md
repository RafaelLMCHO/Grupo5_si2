# Relevo Operativo de Agentes (Handoff Latest)

> **Documento:** Pase de Posta Inmediato entre Sesiones de Agentes de IA  
> **Ubicación:** `docs/ai/HANDOFF_LATEST.md`  
> **Fecha / Sesión:** 2026-12-02  
> **Sprint Activo:** Correcciones Post-Pruebas Web — Prompt 12 completado; siguiente: Prompt 13.  
> **Estado Técnico:** **Prompts 4, 5, 6, 7 y 8 Completados | `seed_cleanup_prompt8.py`: idempotente (`18` categorías, `16` certificaciones, `48` productos test, `7,692` IMEIs Luhn, `170` alertas críticas, `7` pagos duplicados, `13` eventos anclados, `1,630` unidades en tránsito) | `test_cleanup_prompt8.py`: 2/2 PASSED**

---

## 00. REPECHAJE — Correcciones tras la verificación del despliegue

- **Seed `seed_repechaje_cu041_cu044.py`** (viene de `origin/Rafael`, integrado con merge en `repechaje-cus`): corregido para no escribir txhash/payloadhash y dejar propietario vigente en las transferencias pendientes (cedente = dueño actual) y aceptadas; prueba `test_seed_cu041_cu044_sin_hashes_falsos_y_con_dueno`. `repair_repechaje_demo.py` verificado contra una base generada con la versión anterior del seed (8 empresas × 30 hashes y 10 propietarios) sin inyectar datos a mano: dry-run, apply, segundo apply («Nada que cambiar») y revert OK; sobre la base del seed corregido no encuentra nada.
- **`repair_repechaje_demo.py`** (nuevo): anula hashes falsos de `OS-DEMO-%` y transferencias de seed (`TR<4 dígitos>A|P…`, distinguidas de los códigos reales, que usan un alfabeto sin 0/1/I/O) y crea el propietario faltante (pendiente → cedente vigente; aceptada → cedente cerrado + receptor vigente). Dry-run por defecto, `--apply`, `--revert` con manifiesto, candado remoto (`ALLOW_REMOTE_SEED=1` + `--confirm-remote`). Probado en copia local (`blacktest_repair`): dry-run no guarda, apply, segundo apply sin cambios, revert restaura. Pruebas: `tests/test_repair_repechaje_demo.py` (4).
- **Web:** «Plan y consumo» usa los nombres de Cuotas (`controllers/shared/quota-labels.ts`, reutilizado por `quotas-management.controller.ts`); Reparaciones y el historial de propietarios muestran «No anclado» cuando no hay hash.
- Instrucciones para Rafael en `RUNBOOK_DATOS_DEMO.md`. No se ejecutó nada en Railway.

---

## 00. REPECHAJE — Dashboards con actualización automática (prompt code dashboard, parte 1)

- **`controllers/shared/auto-refresh.ts`** (nuevo): clase `AutoRefresh` con la constante única `AUTO_REFRESH_INTERVAL_MS = 30000`. Refresco silencioso (solo actualiza señales al llegar la respuesta), sin solapar consultas, pausado con la pestaña oculta y con refresco inmediato al volver, `destroy()` limpia temporizadores y suscripción, un 401 detiene el ciclo hasta `restart()`, etiqueta «Actualizado automáticamente hace Xs · hh:mm:ss» y aviso discreto si falla (conserva los últimos datos).
- **`reporting.controller.ts`** (+ vista): usa `forkJoin` (resumen, trazabilidad, dashboard) y la etiqueta junto a «Recargar». **`analytics-panel.controller.ts`** (+ vista/css): mismo mecanismo; «Recargar» y el cambio de empresa cancelan una consulta en curso y consultan de inmediato. Ambos observan `AuthService.token` (cambio de empresa del superadmin → refresco ya con el token nuevo).
- **`dashboard.controller.ts`** no se modificó: no muestra cifras propias, aloja `<app-analytics-panel>`, que ya se actualiza.
- Pruebas (vitest, `vi.useFakeTimers()` en lugar de `fakeAsync`, que requiere zone-testing): `auto-refresh.spec.ts` (8) y `reporting.controller.spec.ts` (2). `ng test` 11 verdes, `ng build` OK. Backend sin cambios.
- **No realizado:** prueba en navegador con capturas y la verificación del sistema desplegado (partes A–I del prompt): requieren navegador, el despliegue de Rafael, el APK y credenciales que debe teclear el usuario. No se tocó la nube.
- Para desplegar: pedir a Rafael que integre `repechaje-cus` en `Rafael` y vuelva a desplegar en Vercel (Railway sin cambios).

---

## 00. REPECHAJE — P15 Datos de demo para CU-041 a CU-044

- **`trazabilidad/backend/seed_repechaje_demo.py`:** portable (sin ids fijos), idempotente, reversible, `--dry-run` por defecto, transacción por empresa y candado para hosts remotos. Guía y pasos de nube en `docs/ai/RUNBOOK_DATOS_DEMO.md`.
- **`tests/test_seed_repechaje_demo.py`** (8 pruebas): coherencia, idempotencia, renovación del código pendiente, `--revert` y candado remoto.
- Probado en la base local nueva `blacktest_demo` (con los seeds existentes): dry-run, apply, segundo apply sin cambios, revert idéntico a la línea base (comparando el contenido de todas las tablas) y re-apply; endpoints reales de los 4 CU con usuarios demo. **La base quedó poblada.**
- No se ejecutó nada contra Supabase/Railway.

---

## 00. REPECHAJE — P14 Suite total y reporte final

- Verificación completa en `docs/ai/REPORTE_FINAL_REPECHAJE.md`: base limpia (`alembic upgrade head` + `seed.py` + suite) **379 passed**; suite sobre `blacktest` 379 passed; migración con downgrade/upgrade OK; OpenAPI sin rutas ni campos eliminados (22 rutas nuevas, campos aditivos); `ng build` OK; `flutter analyze` sin problemas.
- Hallazgo preexistente: `verify_regression_prompt13.py` depende de ids de la nube (empresa 7166); no es ejecutable en una base local y no se corrió contra la nube.
- Pendiente: datos de demo, migración y despliegue en la nube, pruebas manuales de interfaz (T073, T075, T077, T079) e integración de `repechaje-cus` en `Rafael`/`main`.

---

## 00. REPECHAJE — P13 Documento de actualización del documento oficial (ingeniería inversa)

### Qué se hizo
- **`docs/informes/repechaje/Actualizacion_Documento_Oficial_CU041_a_CU044.md`:** texto para pegar en el documento oficial, con los mismos títulos de sección: 3.5 Funciones, 3.6 Product Backlog (Sprint 5, T072–T079), 3.7 RF-37 a RF-44, 3.8 RNF-24 a RNF-29, 3.9 y 3.10, historias de usuario (Beimar: CU-041 y CU-042; Rafael: CU-043 y CU-044), Sprint Backlog, 5.2.1.2 diseño de datos (diccionarios, relaciones y DDL), 5.2.1.3 lógica de negocio (reglas, comunicación y clases), 5.2.2.1 componentes, 5.2.3.1 plan de pruebas (8 pruebas de tarea) y 5.2.3.2 reporte.
- **`docs/informes/repechaje/Diagramas_CU041_a_CU044.md`:** PlantUML de secuencia (flujo principal y de excepción) y de estado por CU, comunicación y clases en texto, y diagrama de datos de las 5 tablas. Sin imágenes ni .drawio.
- No se modificó código ni `documento_oficial_texto.txt`.

### Verificación cruzada
- Todos los archivos citados existen; todos los endpoints citados existen en los routers; los estados citados salen de los CheckConstraint de los modelos; los 6 archivos de test citados existen.
- Suite backend (blacktest): **379 passed**. Pruebas de API marcadas «Satisfactorio» con la cantidad real: 041=15, 042=17, 043=24 + 14 de integración, 044=14 + 7 de migración.

### Pendiente declarado
- Las 4 pruebas de interfaz (T073, T075, T077, T079) están en **«Pendiente»**: Beimar debe ejecutarlas con `ng serve` y la app móvil y actualizar el estado.
- Horas de las tareas T072–T079 (estimadas 23 h Beimar / 22 h Rafael) y fechas del Sprint 5: **a confirmar por el equipo**. El apellido de Rafael se tomó del documento oficial (Montaño Roca Rafael).

---

## 00. REPECHAJE — P12 Integración y documentación viva (CU-041 a CU-044)

### Qué se hizo
- **`tests/test_repechaje_integracion.py` (14 tests):** robo activo bloquea venta y transferencia y se libera al resolver; reparación abierta bloquea la transferencia hasta entregarse; tras transferir, el nuevo dueño es el cliente de la orden y la ve en `/repairs/mine` (y el anterior no); la línea de tiempo muestra venta → transferencia → reparación en orden; `alerta_robo` solo activa y sin datos internos (lugar, denuncia); aislamiento de los 4 CU con usuarios de la empresa 2; **matriz RBAC** de 25 endpoints × 5 roles (403 donde no corresponde, acceso donde sí), sin token, SuperAdministrador y Auditor de solo lectura. Consumidor no entra a CU-042 ni CU-044.
- **Revisión de calidad:** retirados imports sin usar en CU-042, CU-043 y CU-044 (`pyflakes`); sin `print`, TODO ni secretos en lo agregado (los avisos de `voice_query_engine.py` y `sale_controller.py` ya existían y no se tocaron).
- **Menús/rutas:** cada pantalla nueva aparece solo a los roles de su guard (`/repairs`, `/stolen-devices`: Admin, Operaciones, Postventa, Auditor; `/transfers`: Admin, Postventa, Auditor; `/scorecard`: Admin, Operaciones, Auditor; el SuperAdministrador entra por URL a la empresa activa, como el resto de módulos de empresa). Sin enlaces rotos.
- **Bitácora:** el middleware global audita todo POST/PUT/PATCH/DELETE bajo `/api/v1` con usuario y empresa del token, así que los 4 CU quedan cubiertos sin código extra (entidad = primer segmento de la ruta: Repairs, Transfers, Stolen-devices). Los GET de CU-042 no se auditan, igual que el resto de lecturas. **No se pudo probar en la suite:** el middleware usa su propia sesión y las pruebas corren en una transacción que no se confirma, así que no ve los usuarios de prueba.
- **Cuotas:** ningún CU nuevo consume cuota (no crean unidades ni usuarios; el scorecard no genera reportes exportables). No se agregó ninguna cuota y el bloqueo 429 existente no se ve afectado.
- **Documentación:** `USE_CASES_MAP.md` (44 CU, paquetes, plataforma, RF), `ARCHITECTURE.md` (sección "Extensión del Repechaje" con paquetes, tablas y puntos de integración), `docs/informes/database_blockhain_DDL.sql` (5 tablas nuevas, generadas desde los modelos), ADR-017 a ADR-020 en `DECISION_LOG.md` (estados String+CHECK, dueño actual perezoso, bloqueo por consulta, anclaje best-effort, scorecard en vivo, vínculo consumidor↔cliente).

### Pruebas
- Suite backend: **379 passed**. `npx ng build` OK. `flutter analyze`: No issues found.

### Pendiente declarado
- **Carga de datos de demo para CU-041…044** (no hay seeds; no existe un consumidor demo ligado a un cliente con unidades) y **migración/despliegue en Supabase/Railway** (la migración `e2f3a4b5c6d7` aún no se aplicó en la nube).
- Revisión visual de las pantallas web nuevas con `ng serve` y prueba de la app móvil en emulador/dispositivo (no se pudieron probar en este entorno).

---

## 00. REPECHAJE — P11 Móvil Flutter (CU-041 y CU-043)

### Qué se hizo
- **CU-041 "Mis reparaciones"** (`models/repair_model.dart`, `controllers/repair_service.dart|repair_controller.dart`, `views/repairs_view.dart`): lista desde `GET /repairs/mine` con chips de color por estado, código, equipo (modelo y serie) y fechas; detalle con indicador de pasos (o aviso si fue rechazada), falla, diagnóstico, repuestos, costo o "Cubierta por garantía", fechas y `txhash` abreviado con Copiar. Pull-to-refresh y estados cargando/vacío/error en español. El detalle sale del propio listado (`/repairs/{id}` no admite al Consumidor y `/mine` ya trae los repuestos).
- **CU-043 "Transferir mi dispositivo"** (`models/transfer_model.dart`, `controllers/transfer_service.dart|transfer_controller.dart`, `views/transfers_view.dart`): pestaña **Mis transferencias** (elegir uno de mis dispositivos → `POST /transfers` → diálogo con el código grande, Copiar, **Compartir** con `share_plus` y vencimiento; lista con estado; Cancelar si está pendiente) y pestaña **Recibir** (ingresar código → vista previa → Aceptar con confirmación o Rechazar; errores del backend en español).
- **Dashboard:** dos tarjetas nuevas visibles **solo si `esConsumidor`**; las existentes no cambian. Rutas en `core/api_config.dart`.
- **Backend (endpoint aditivo):** `GET /api/v1/transfers/my-devices` (solo Consumidor) devuelve las unidades que el consumidor posee hoy (fila abierta de `propietariounidad` o, si falta, la venta) con `transferencia_pendiente`. La tarea pedía usar la fuente de "Mis compras" (CU-028), pero esa se arma por `Venta.idcliente` y tras una transferencia seguiría mostrando el equipo al primer comprador y nunca al nuevo dueño; por eso se agregó este endpoint (+1 test).
- Sin dependencias nuevas.

### Pruebas
- `flutter analyze`: **No issues found**. El proyecto móvil no tiene carpeta `test/`, así que no se agregaron tests de modelo (no hay estilo vigente que seguir).
- Suite backend: **365 passed**.
- **Contrato:** verificado con los tests de la API (P05 `/repairs/mine`, P09 `/transfers*` y `/my-devices`), no con `curl`: la base local no tiene un consumidor demo ligado a un cliente con unidades (se creará con la carga de datos de demo posterior; no se inventó un seed). **No se probó la app en un emulador/dispositivo.**
- No se incluyeron `generated_plugin_registrant.*` ni `generated_plugins.cmake` en el commit.

---

## 00. REPECHAJE — P10 CU-043 web (transferencias)

### Qué se hizo
- **Archivos nuevos:** `models/transfer.model.ts`, `controllers/services/transfer.service.ts`, `controllers/pages/transfer-management.controller.ts`, `views/pages/transfer-management.view.html|css`. **Ruta propia `/transfers`** (guard: SuperAdministrador, AdministradorEmpresa, GestorVentasPostventa, Auditor) y botón "Transferencias (CU-043)" en el dashboard junto a Postventa. **Por qué no una pestaña de `post-sales`:** esa pantalla agrupa devoluciones y garantías con listas sin paginar y no la ve el Auditor; transferencias necesita paginación, filtros propios y acceso del Auditor (mismo criterio que P06).
- **Pantalla:** listado paginado con filtros (estado, código/serie), badges por estado (pendiente ámbar, aceptada verde, rechazada/cancelada gris, vencida rojo claro) y fechas con hora; modal "Nueva transferencia en nombre del cliente" con `<app-unit-autocomplete>` que al elegir la unidad muestra el **propietario actual** (fila "actual" de `/units/{id}/owners`), nota opcional y, al crearla, **código en cuadro grande con botón Copiar** y fecha de vencimiento; errores del backend (robo, reparación, devolución, pendiente) mostrados tal cual en español; "Cancelar" en las pendientes; el Auditor no ve botones de escritura ni códigos. **Historial de propietarios** desde cada fila o desde un buscador de unidad: línea de tiempo con cliente, desde/hasta, origen (venta/transferencia) y `txhash` abreviado con Copiar. Tabla en tarjetas ≤640 px.
- **Línea de tiempo:** `public-trace` y `traceability` muestran la etiqueta "🔁 Transferencia de propiedad" (método `etiquetaEvento`).
- **Backend (cambio aditivo):** `GET /units/{id}/owners` ahora incluye `txhash` por fila (el de la transferencia que la originó) para no consultar cada transferencia por separado; test actualizado.

### Pruebas
- `npx ng build` OK (solo el aviso de presupuesto de CSS de 4 kB, como otras pantallas; el CSS pesa 6.3 kB, bajo el límite duro de 8 kB). Suite backend: **364 passed**.
- **No se probó la pantalla en un navegador** (no hay navegador automatizable aquí) ni se hizo el recorrido manual con `ng serve`; queda pendiente. El flujo completo (crear, ver código, cancelar, crear otra, aceptar por API, historial) está cubierto por los 23 tests de P09 contra la API real.

---

## 00. REPECHAJE — P09 CU-043 backend (transferencia de propiedad)

### Qué se hizo
- **API `/api/v1/transfers`** (`p5_comercial/controllers|views/cu043_transferencias/`, registrada en `p5_comercial/router.py`): `POST` inicia (código de 10 caracteres sin 0/O/1/I, vence en 72 h; 409 si la unidad no está `vendido`, ya hay una pendiente, devolución abierta, reparación abierta o reporte de robo/pérdida activo; 403 si no es el dueño actual y no es gestor), `POST /accept {codigo}` (atómico: cierra la fila del cedente, abre la del receptor, revalida los bloqueos, ancla en blockchain best-effort; 410 si venció), `POST /{id}/reject`, `POST /{id}/cancel`, `GET /transfers` paginado (`estado`, `q` por código/serie; el Consumidor ve solo las suyas), `GET /transfers/{id}` y `GET /api/v1/units/{id}/owners` (historial; el Auditor ve nombres enmascarados `J*** P***`, no existía un patrón previo). Se agregó además **`GET /transfers/by-code/{codigo}`** (vista previa para el receptor): sin él el receptor, que solo conoce el código, no podría conocer el `id` que exige `reject`.
- **Archivos:** `transfer_controller.py`, `transfer_service.py` (código, vencimiento, bloqueos, notificación), `transfer_views.py`, `services/unit_ownership_service.py` (`propietario_actual` con inicialización perezosa), línea de tiempo en `cu016_codigos_qr/public_trace_controller.py` (evento aditivo `transferencia`, sin datos personales), `tests/test_cu043_transferencias.py` (23 tests). Sin tablas nuevas (ya creadas en P02).
- **Identidad del consumidor (decisión):** igual que CU-028 y CU-041: el actor cliente del usuario es el actor de la empresa activa con el **mismo correo** (`_resolve_cliente`). No hay otro vínculo usuario↔actor en el repo. Por eso el receptor "de la misma empresa" se garantiza buscando el código solo dentro de su empresa activa (otra empresa → 404).
- **Dueño actual:** fila abierta de `propietariounidad`; si falta se crea desde la venta al primer movimiento (`origen='venta'`). `GET owners` no escribe: muestra la fila deducida sin guardarla. Una unidad solo puede estar en una venta (`uq_ventaunidad_idunidad`), por eso no se contempla reventa tras devolución.
- **Vencimiento:** `expirar_transferencias_vencidas` se llama al crear, listar y consultar por código; al aceptar/rechazar/cancelar una vencida se marca `vencida`, se guarda y se responde 410.
- **Notificaciones:** al aceptar o rechazar se avisa al cedente (`PushGateway.notify_user`, best-effort). El flujo es solo por código, así que no se notifica al receptor antes.
- **Permisos:** Consumidor (iniciar las suyas, aceptar, rechazar, cancelar las suyas, listar las suyas), GestorVentasPostventa/AdministradorEmpresa/SuperAdministrador (gestionar la empresa y ver códigos), Auditor (lectura sin códigos y con nombres enmascarados), GestorOperaciones solo `owners`.

### Pruebas
- Suite backend: **364 passed** (blacktest local). No se tocó Angular ni Flutter.

---

## 00. REPECHAJE — P08 CU-042 web (scorecard)

### Qué se hizo
- **Archivos nuevos:** `models/scorecard.model.ts`, `controllers/services/scorecard.service.ts`, `controllers/pages/scorecard.controller.ts`, `views/pages/scorecard.view.html|css`. Ruta `/scorecard` (guard: SuperAdministrador, AdministradorEmpresa, GestorOperaciones, Auditor) y botón "Scorecard (CU-042)" en el dashboard junto a Reportes. Igual que Reportes, el menú solo lo muestra a roles de empresa (el SuperAdministrador entra por URL eligiendo empresa activa).
- **Pantalla:** pestañas Proveedores/Transportistas; filtro de fechas (12 meses por defecto, valida desde ≤ hasta y sin fechas futuras, en español) y búsqueda por nombre; tarjetas resumen (actores por semáforo, promedio, registros excluidos); tabla ranking con posición, métricas clave, barra + número de puntaje y semáforo con color **y** texto (Bueno/Regular/Crítico/Sin datos); panel lateral de detalle con desglose de penalizaciones por factor, `registros_excluidos` como indicador de calidad de datos y gráfico de tendencia en SVG propio (sin dependencias nuevas; los meses sin datos cortan la línea). Tabla en tarjetas ≤640 px.
- **Texto de ayuda** (desplegable) alineado con el código: compras rechazadas = compras con al menos una recepción rechazada; incidentes = alertas de temperatura, humedad o vibración de las unidades del envío dentro de su ventana salida-entrega; umbrales 80/60.
- El desglose usa las mismas constantes que el backend (`FORMULA` en el modelo): si se cambian en `scorecard_service.py`, hay que actualizarlas también allí.

### Pruebas
- `npx ng build` OK (solo el aviso de presupuesto de CSS de 4 kB, como otras pantallas; el CSS pesa 4.9 kB). Backend sin cambios: **341 passed**.
- **No se probó la pantalla en un navegador** (sin navegador automatizable): revisión visual y contraste de cifras contra `/docs` pendiente con `ng serve`. La API que consume está cubierta por los 17 tests de P07.

---

## 00. REPECHAJE — P07 CU-042 backend (scorecard)

### Qué se hizo
- **API de solo lectura** `GET /api/v1/reports/scorecard/providers|carriers?desde&hasta&q` (ranking completo, sin paginar: son pocos actores por empresa) y `GET /reports/scorecard/{providers|carriers}/{idactor}` (métricas + tendencia mensual con `null` en meses sin datos). Rango por defecto: 12 meses; máximo 36 (400 si se excede o `desde > hasta`). Roles: SuperAdministrador, AdministradorEmpresa, GestorOperaciones, Auditor (403 al resto). Actor de otra empresa o de otro tipo → 404.
- **Archivos:** `p7_reportes/controllers/cu042_scorecard/{scorecard_service,scorecard_controller}.py`, `p7_reportes/views/cu042_scorecard/scorecard_views.py`, router registrado en `p7_reportes/router.py`, `tests/test_cu042_scorecard.py` (17 tests). **Sin tablas ni columnas nuevas** (ADR-019).
- **Agregación en SQL** (una consulta por métrica con `GROUP BY`); un test cuenta consultas y comprueba que no crecen con el número de actores.

### Revisión de datos reales (límites encontrados)
- `compra` no tiene fecha prometida: el retraso del proveedor es `fecharecepcion::date − fechacompra`.
- "Compra rechazada" = compra con al menos una recepción en estado `rechazada` (el estado de compra no tiene ese valor). Compras `cancelada` no cuentan.
- `eventotrazabilidad` **no guarda `idenvio`**: los incidentes del transportista se infieren por alertas `temperatura|humedad|vibracion` ligadas por `eventounidad → enviounidad` a unidades del envío y detectadas entre salida y entrega. Si una unidad viaja en dos envíos con ventanas superpuestas podría contarse dos veces (caso raro).
- Solo cuentan envíos `entregado`. El mes de la tendencia de transportistas es el de `fechasalida`; el de proveedores, el de `fechacompra`.
- Excluidos (`registros_excluidos`): compras con fecha futura, recepciones anteriores a la compra o futuras; envíos sin fechas completas, con `fechaentrega < fechasalida` o con fechas futuras.
- `retraso_promedio_dias` = promedio sobre los envíos tardíos (no sobre todos), para no penalizar dos veces lo ya penalizado por `pct_entregas_a_tiempo`. Proveedor sin recepciones aún: no se penaliza demora.

### Pruebas
- Suite backend: **341 passed** (blacktest local). No se tocó Angular ni Flutter.

---

## 00. REPECHAJE — P06 CU-041 web

### Qué se hizo (CU-041 web)
- **Archivos nuevos:** `models/repair.model.ts`, `controllers/services/repair.service.ts`, `controllers/pages/repair-management.controller.ts`, `views/pages/repair-management.view.html|css`.
- **Ruta propia `/repairs`** (guard: SuperAdministrador, AdministradorEmpresa, GestorOperaciones, GestorVentasPostventa, Auditor) y botón "Servicio Técnico (CU-041)" en el dashboard junto a Postventa. **Por qué no una pestaña de `post-sales`:** esa pantalla solo la ven AdministradorEmpresa y GestorVentasPostventa, usa listas sin paginar y comparte CSS con ventas; CU-041 necesita GestorOperaciones y Auditor, paginación real y su propio detalle, así que una ruta independiente es más limpia.
- **Pantalla:** listado paginado (`<app-pagination-bar>`) con filtros (estado, garantía, código/serie/IMEI, rango de fechas) y badges por estado; modal "Nueva orden" con `<app-unit-autocomplete>` que al elegir la unidad consulta la garantía (`/warranties/units/{id}/current`) y avisa si está vigente, vencida, no existe o no se pudo consultar (GestorOperaciones no puede ver garantías: el backend la detecta igual al crear); detalle con indicador de pasos, solo la siguiente transición válida + "Rechazar" (hasta diagnóstico), pide diagnóstico/costo/fecha-hora de entrega en el paso que corresponde, repuestos alta/baja con total y costo al cliente, `txhash` abreviado con botón Copiar. Auditor sin botones de escritura. Tabla en tarjetas ≤640 px.
- **Línea de tiempo:** las reparaciones entregadas ya llegan en `/trace` (P05); `public-trace` y `traceability` muestran la etiqueta "🛠️ Reparación" (método `etiquetaEvento`).
- **Backend (ajuste):** la validación "entrega no anterior al ingreso" ahora compara al minuto (la pantalla envía la hora sin segundos).

### Pruebas
- `npx ng build` OK (solo warnings de presupuesto de CSS ya habituales; el CSS de la pantalla se compactó para no pasar el límite duro de 8 kB).
- Suite backend: **324 passed**.
- **Prueba manual (API real, backend local sobre `blacktest`, `ventas@istore.com`):** venta de 2 unidades → garantía a una → orden con garantía (`cubierta=true`, costo 0 aun con repuesto de $120) y orden sin garantía (costo $120) → recorrido recibido → diagnóstico → reparación → listo → entregado → ambas aparecen como `reparacion` en `/trace` y en el historial de la unidad. `txhash` queda nulo porque la blockchain está en modo degradado en local (esperado). **No se probó la pantalla en un navegador** (sin navegador automatizable aquí): revisión visual pendiente con `ng serve`.

---

## 00. REPECHAJE — P05 CU-041 backend

### Qué se hizo (CU-041 backend, paquete P5)
- **API `/api/v1/repairs`** (`controllers|views/cu041_reparaciones/`, registrada en `p5_comercial/router.py`): `POST` (código `OS-AAAA-NNNNNN` por empresa, detecta garantía vigente → `cubiertagarantia`, costo 0; 409 orden abierta; 400 unidad no vendida; 404 unidad de otra empresa), `GET` paginado con filtros (`estado`, `cubiertagarantia`, `q`, `desde`, `hasta`), `GET /{id}` (repuestos, garantía, total), `PATCH /{id}/status` (transiciones válidas, diagnóstico obligatorio al salir de `en_diagnostico`, `fechaentrega` obligatoria y no futura), `POST/DELETE /{id}/parts` (recalcula costo), `GET /mine` (Consumidor), `GET /api/v1/units/{id}/repairs`.
- **`unidad_tiene_reparacion_abierta(db, unidad)`** en `repair_service.py` (lo usará CU-043).
- **Dueño de la unidad:** nuevo seam `app/services/unit_ownership_service.py` (`dueno_actual_id`: fila abierta de `propietariounidad` o, si no existe, la última venta).
- **`/repairs/mine`:** misma identidad que CU-028 (actor de la empresa con el correo del usuario; reutiliza `_resolve_cliente`).
- **Blockchain (decisión importante, ADR-018):** `tipoevento` es un enum cerrado de PostgreSQL sin valor utilizable ('reparacion' no existe). En vez de modificarlo, se ancla el hash directo en el contrato (`BlockchainRegistryService.anchor_hash`, eventId en rango reservado 2.000.000.000+) y se guarda `txhash/payloadhash` en la orden, best-effort. Servicio reutilizable `record_notarization_service.py` (lo usará CU-043).
- **Línea de tiempo:** `/trace/{term}` agrega eventos `reparacion` (órdenes `entregado`), sin falla ni costos.
- **Notificación:** al pasar a `listo`, `PushGateway.notify_user` (nuevo, aditivo) avisa al cliente. Mutaciones auditadas por el middleware.
- **Regla de costo:** si no hay garantía, agregar/quitar repuestos recalcula `costousd` = suma de repuestos; el `costousd` del PATCH permite fijar un monto distinto (p. ej. con mano de obra) hasta el próximo cambio de repuestos.

### Pruebas
`tests/test_cu041_reparaciones.py` (15; anclaje mockeado para éxito y fallo). Suite completa: **324 passed, 0 failed**.

### Para P06
Respuesta de orden: `idorden, codigoorden, idunidad, numeroserie, modelo, idcliente, clientenombre, fechaingreso, fechaestimada, fechaentrega, estado, descripcionfalla, diagnostico, costousd, cubiertagarantia, idgarantia, garantia{}, totalrepuestosusd, txhash, payloadhash, repuestos[]`. El listado viene sin `repuestos`.

---

## 00. REPECHAJE — P04 CU-044 web

### Qué se hizo (CU-044 web)
- **Archivos nuevos:** `models/stolen-device.model.ts`, `controllers/services/stolen-device.service.ts`, `controllers/pages/stolen-device-management.controller.ts`, `views/pages/stolen-device-management.view.html|css`.
- **Pantalla `/stolen-devices`** (guard: SuperAdministrador, AdministradorEmpresa, GestorOperaciones, GestorVentasPostventa, Auditor): listado paginado con `<app-pagination-bar>`, filtros estado/tipo/búsqueda, badges (activo rojo, recuperado verde, descartado gris), modal "Nuevo reporte" (unidad con `<app-unit-autocomplete>` o IMEI/serie manual, fecha máx. hoy), modal "Resolver", acciones de escritura ocultas para Auditor, estados cargando/error/vacío (sin "Total" si hubo error), tabla en tarjetas ≤640 px.
- **Menú:** botón "Robados/Perdidos (CU-044)" en el dashboard (`canAccess('stolen-devices')`: AdminEmpresa, Operaciones, Ventas, Auditor; el SuperAdmin no ve módulos del plano de datos, igual que el resto).
- **Fechas:** `date-format.ts` ahora tiene `formatDateOnly` (yyyy-MM-dd sin desfase de zona) y `todayBoliviaIso`.
- **Alerta pública:** `trace.model.ts` (`alerta_robo`) y franja roja en `public-trace.view.html` y `traceability.view.html`.

### Pruebas
- `npx ng build` OK (solo warnings de presupuesto de CSS que ya existían en otras pantallas).
- Suite backend: **309 passed**.
- **Prueba manual (API real, backend local sobre `blacktest`, `admin@istore.com`, empresa 1):** traza pública sin alerta → crear reporte (201) → duplicado (409) → listado filtrado (1) → traza pública con `alerta_robo {activo, robo, 2026-12-01}` → resolver (200) → traza sin alerta. **No se probó la pantalla en un navegador** (en este entorno no hay navegador automatizable): queda pendiente una revisión visual por Beimar con `ng serve`.

---

## 00. REPECHAJE — P03 CU-044 backend

### Qué se hizo (CU-044 backend, paquete P4)
- **API `/api/v1/stolen-devices`** (`controllers|views/cu044_dispositivos_reportados/`, registrada en `p4_trazabilidad/router.py`): `POST` (201; enlaza la unidad por IMEI/serie; 409 si ya hay reporte activo; 400 fecha futura; 422 sin identificador), `GET` paginado `{total, items}` con filtros `estado`, `tipo`, `q`, `desde`, `hasta` (`skip/limit`), `GET /check`, `GET /{id}`, `PATCH /{id}/resolve` (solo desde `activo`; 409 si ya resuelto).
- **Roles:** crear/resolver → SuperAdministrador, AdministradorEmpresa, GestorOperaciones, GestorVentasPostventa; lectura además Auditor; Consumidor 403. Siempre `resolve_tenant_id` + `idtenant`.
- **Servicio reutilizable** `stolen_device_service.py`: `buscar_reporte_activo` y `unidad_tiene_reporte_activo(db, unidad)` (P09 lo usará para bloquear transferencias). Coincide por `idunidad`, IMEI 1/2 o serie.
- **Bloqueo de venta:** `UnitAvailabilityService.assert_not_reported` (seam) llamado en `POST /sales` y en la asignación de unidades (CU-025/026) → 409 "La unidad X está reportada como robada/perdida…".
- **Trazabilidad pública:** `GET /trace/{term}` agrega el campo **aditivo** `alerta_robo {activo, tipo, fecha}` solo con reporte activo (busca entre empresas, expone solo esos tres datos).
- **Notificación:** `PushGateway.notify_tenant` ahora acepta `roles=` (aditivo); se avisa a AdministradorEmpresa y GestorOperaciones (best-effort).
- Bitácora: el middleware ya audita POST/PATCH (entidad `Stolen-devices`).

### Pruebas
`tests/test_cu044_dispositivos_reportados.py` (14). Suite completa: **309 passed, 0 failed** (blacktest local).

### Para P04
Respuesta de listado: `{total, items[]}`, cada item con `idreporte, idunidad, numeroserie, imei, modelo, tipo, estado, fechahecho, lugar, descripcion, numerodenuncia, fechareporte, fecharesolucion, observacionresolucion`. `alerta_robo` va en la respuesta pública de `/trace`.

---

## 00. REPECHAJE — P02 tablas nuevas

### Qué se hizo
- **Modelos** (registrados en `app/models/__init__.py`): `OrdenServicio`/`OrdenServicioRepuesto` (`p5_comercial/models/cu041_reparaciones/orden_servicio.py`), `TransferenciaPropiedad`/`PropietarioUnidad` (`p5_comercial/models/cu043_transferencias/transferencia.py`), `ReporteRobo` (`p4_trazabilidad/models/cu044_dispositivos_reportados/reporte_robo.py`). Estados `String` + `CheckConstraint`; índice único parcial `uq_propietariounidad_abierto`; índices en `reporterobo(imei)`, `(numeroserie)` y `(idunidad, estado)`.
- **Migración `e2f3a4b5c6d7`** (idempotente, un solo head). Verificada en BD vacía temporal (`blacktest_vacia`, ya eliminada): upgrade → downgrade → upgrade limpios y comparación columnas/CHECK/índices contra los modelos sin diferencias.
- **Test** `tests/test_migracion_repechaje.py` (7): existencia de tablas, CHECK de estados inválidos, repuesto con cantidad 0, reporte sin identificador, un solo propietario abierto por unidad.
- **ADR-017** en `docs/DECISION_LOG.md`; tablas en `CURRENT_STATE.md` §2.1.

### Pruebas
`python -m pytest tests -q` → **295 passed, 0 failed** (blacktest local).

### Nota para P03+
`require_roles` aplica ADR-016 (el SuperAdministrador no entra al plano de datos salvo que el CU similar lo permita): copiar el criterio de garantías/devoluciones al definir roles.

---

## 00. REPECHAJE — P01 correcciones previas

**Rama:** `repechaje-cus` (desde `Rafael`). Base local de pruebas: `blacktest` (PostgreSQL local, creada con `alembic upgrade head` + `python seed.py`; la base `BLACK` de Beimar no se tocó).

### Qué se hizo
1. **Migración `d1e2f3a4b5c6`** (`alembic/versions/d1e2f3a4b5c6_crear_reportes_de_sospecha.py`): crea `reportesospecha`, `reportesospechaevidencia` y sus 3 enums (`tipo_anomalia_enum`, `estado_reporte_enum`, `gravedad_reporte_enum`) solo si no existen (`has_table` / `checkfirst`). Un solo head. Verificado en BD vacía: ninguna tabla de `Base.metadata` quedó sin crear; upgrade/downgrade/upgrade OK.
2. **`seed_cleanup_prompt8.py`:** el test `test_prompt8_seed_coherence.py` importaba 8 funciones que no existían (no solo `_asegurar_anclajes`). Se extrajo `run_cleanup` en funciones por paso: `_limpiar_categorias`, `_limpiar_certificaciones`, `_limpiar_productos_test` (sin movimientos se borra; con movimientos se archiva), `_sincronizar_recepciones`, `_asegurar_recepcion_parcial`, `_asegurar_compras_pendientes` (prefijo `OC-PEND-CLEAN`), `_sincronizar_ventas_y_pagos`, `_asegurar_anclajes`. `run_cleanup` las orquesta; el test no se tocó.
3. **IA:** `VoiceReportResponse` declara `tasa_global`, `unidades_afectadas`, `total_devoluciones` (opcionales); `process_voice_query` los propaga. Los modelos TS/Dart ignoran campos extra.
4. **Web:** el filtro de empresa de Usuarios (con "Todas las Empresas") solo se renderiza si `isSuperAdmin()`.
5. **Test flaky:** `tests/test_public_trace.py` usaba milisegundos para el SKU y chocaba; ahora usa uuid.

### Pruebas
`python -m pytest tests -q` → **288 passed, 0 failed** (blacktest). `npx ng build` OK.

---

## 0. Sesión actual (2026-12-02): PROMPT 11 — Tasas de devoluciones y garantías del asistente IA

### Acciones realizadas

1. **Numerador correcto:** el reporte de calidad cuenta unidades devueltas distintas, no cabeceras de devolución ni la suma de pólizas de garantía. La tasa queda limitada a `0..100%` y expone numerador/denominador.
2. **Consistencia visual:** tabla, KPIs y gráfico ahora representan las mismas unidades afectadas. Las garantías se etiquetan como cobertura emitida, no como reclamo.
3. **Datos demo:** el seed histórico alterna causas entre defecto de fábrica, daño de transporte, producto incorrecto e insatisfacción, en vez de sembrar una única causa.
4. **Pruebas:** se reforzó `test_ai_voice_new_queries.py`; `compileall` finalizó correctamente. La ejecución de pytest sigue dependiendo de la BD de pruebas disponible.

## 0.1 Sesión previa (2026-12-02): PROMPT 10 — Denuncias y navegación (CU-023)

### Acciones realizadas

1. **Gestión web de denuncias:** la pantalla pública ahora muestra, para roles autenticados autorizados, el listado del tenant activo, filtro por estado y cambio de estado. El formulario público de alta y el endpoint legado se conservan.
2. **RBAC:** AdministradorEmpresa y GestorOperaciones pueden resolver/cambiar estado; Auditor mantiene lectura del listado y detalle sin mutación. El backend continúa aplicando el filtro `tenant_id`.
3. **Navegación:** se añadió «Volver al Panel» cuando hay sesión y el `authGuard` conserva la URL solicitada en `returnUrl`; tras el login se vuelve a dicha ruta si es interna.
4. **Verificación:** compilación Python de CU-023 y comprobación TypeScript sin errores.

## 0.1 Sesión previa (2026-12-02): PROMPT 9 — Documentos: vigencia, hash y verificación por archivo (CU-032)

### Acciones realizadas

1. **Vigencia:** `GET /api/v1/documents` admite el filtro opcional `vigencia` (`vigente`, `por_vencer`, `vencido`, `sin_vencimiento`). La respuesta incorpora `estado_vigencia`; el umbral de aviso es 30 días en hora Bolivia.
2. **Auditoría de verificación:** cada comprobación guarda en Bitácora el ID del documento, actor e IP con acción `VERIFICAR_DOCUMENTO_INTEGRO` o `VERIFICAR_DOCUMENTO_ALTERADO`.
3. **Web:** la tabla muestra badges de vigencia y el filtro correspondiente; el hash conserva tooltip completo y botón Copiar. El modal permite elegir un archivo, calcula SHA-256 enteramente en el navegador con Web Crypto y reutiliza el endpoint de verificación existente.
4. **Pruebas:** `test_documents_cu032.py` amplía cobertura para vigencia y los dos resultados auditados. `python -m compileall` y `npx tsc --noEmit -p tsconfig.app.json` finalizaron sin errores. La ejecución de pytest quedó bloqueada por la conectividad/configuración de la base de pruebas local; debe reintentarse contra `blacktest`/Supabase antes de cerrar la rama.

## 0.1 Sesión previa (2026-12-02): PROMPT 8 - Limpieza de Datos de Prueba y Coherencia Operativa

### 1. Acciones Realizadas

1. **Backend (`reception_controller.py`):**
   * En `create_recepcion()`: si `estado == "completa"` pero `sum(cantidadrecibida) < sum(cantidadesperada)`, se fuerza automáticamente `estado = "parcial"`.
2. **Saneamiento Idempotente en Supabase (`seed_cleanup_prompt8.py`):**
   * Aplicado con `--apply` y validado con `--dry-run` (`0` cambios en segunda pasada):
     * `categorias_unificadas_o_eliminadas: 18` (`Audio y Wearables` → `Wearables`, `Accesorios Oficiales` → `Accesorios` y eliminación de `Categoría Test ...`).
     * `certificaciones_eliminadas: 16` (`ISO-17...`).
     * `productos_prueba_eliminados: 48` (reasignación previa de dependencias hacia variantes reales Apple).
     * `compras_pendientes_creadas: 12` (2 compras `pendiente` por empresa demo para probar CU-011).
     * `imeis_corregidos: 7692` (checksum Luhn válido y `imei2 != imei1` vía `seed_date_utils.generar_par_imei`).
     * `alertas_criticas_resueltas: 170`, `pagos_duplicados_eliminados: 7`, `eventos_anclados: 13`, `unidades_transito_alineadas: 1,630`.
3. **Pruebas (`tests/test_cleanup_prompt8.py`):**
   * `test_imei_luhn_valido_y_distintos` y `test_recepcion_incompleta_se_marca_parcial` **2/2 PASSED**.

---

## 0.1 Sesión previa (2026-12-02): PROMPT 7 - Fechas Futuras y Orden Cronológico en Seeds y BD

### 1. Acciones Realizadas

1. **Validación Backend (`trazabilidad/backend`):**
   * `app/packages/p4_trazabilidad/controllers/cu021_eventos_transporte/transport_event_controller.py`: agregada validación `validar_fecha_no_futura(hora_bolivia, "fecha del evento")` en `record_event()`, alineada con `sale_controller.py` y `blockchain_controller.py`.
2. **Saneamiento Idempotente en Supabase (`seed_chronology_prompt7.py`):**
   * Corregido el orden cronológico en cascada (`compra <= recepcion <= ingreso <= qr <= ahora`) sobre los registros existentes: `recepciones_reordenadas: 66`, `ingresos_reordenados: 206`, `qrs_reordenados: 578`, `futuras_corregidas: 0`.
   * Re-ejecución con `--dry-run`: `0` cambios pendientes.
3. **Pruebas (`tests/test_chronology_prompt7.py`):**
   * `test_validar_fecha_no_futura_rechaza_futuro` y `test_plan_etapas_respeta_orden_y_tope_actual` **2/2 PASSED**.

---

## 0.1 Sesión previa (2026-12-02): PROMPT 6 - Consistencia Facturación/Cuotas vs Dashboard, Bloqueo por Cuota y Auto-Vencimiento

### 1. Acciones Realizadas y Cambios en Backend, Seed y Frontend Web

1. **Backend (`trazabilidad/backend`):**
   * `app/packages/p8_suscripciones/controllers/cu037_suscripciones/subscription_controller.py`: agregado `SubscriptionService.sincronizar_vencidas()` (ejecutado al consultar `/suscripciones`, `/suscripciones/{id}` y `/suscripciones/tenant/{id}/actual`), cálculo consistente de `diasrestantes` y `estado_efectivo` con `get_bolivia_now()`, y corrección en `actual` para devolver suscripciones vencidas sin crear un nuevo Trial gratuito.
   * `app/packages/p8_suscripciones/controllers/cu038_cuotas/quota_controller.py`: agregados `QuotaController.enforce_quota()` y `QuotaController.get_real_usage_counts()`, validación estricta de `idtenant` opcional para SuperAdmin en `GET /quotas`, bloqueo HTTP `429` cuando se alcanza la cuota (`usuariosactivos`, `unidadesregistradas`, `reportesgenerados`) y `403` si la suscripción no está activa, manteniendo `Enterprise` (`None`) como ilimitado.
   * `app/packages/p8_suscripciones/controllers/cu039_facturacion/billing_controller.py` y `cu040_notificaciones/billing_notification_controller.py`: resolución en lote (`_build_responses`, eliminando N+1 queries) y parámetro opcional `idtenant` en `/invoices`, `/billing/history`, `/billing/notifications` y `/billing/notifications/process` validado con `resolve_tenant_id`.
   * Bloqueo en puntos de creación/activación: `user_controller.py` (`create_user` y reactivación en `update_user`), `unit_controller.py` (`create_unit`), `reception_controller.py` (`registrar_recepcion` previo a generar unidades), `report_controller.py` (`pdf` + `resumen` sincronizado) y `ai_report_controller.py` (`voice-report` consume `reportesgenerados`). `report_analytics_service.py` sincroniza vencidas y usa `QuotaController.get_real_usage_counts` en `_suscripcion()`.

2. **Seeds y Corrección Idempotente en Supabase (`trazabilidad/backend`):**
   * `seed_historical_6m.py`: eliminada la regresión de asignar `$99.00` a planes Trial (`preciomensual == 0`); ahora omite facturas mensuales ficticias para Trial y sincroniza el mes en curso con conteos reales.
   * `seed_billing_quotas_prompt6.py`: ejecutado contra PostgreSQL (`--apply`): `facturas_trial_eliminadas: 108` (36×3 empresas Trial con montos `$99` ficticios) y `usoplan_sincronizados: 7`. Re-ejecución `--dry-run`: `0` cambios.

3. **Frontend Web Angular (`trazabilidad/frontend/src/app/`):**
   * `subscription.model.ts`, `subscription-plans.controller.ts` / `.view.html`, `subscription-management.view.html`: límites nulos muestran `"Ilimitado"` y `parseLimit` evita convertir `null` en `0` al editar Enterprise.
   * `quotas.service.ts`, `quotas-management.controller.ts` / `.view.html`: selector de empresa para SuperAdmin, etiquetas legibles (`Reportes generados (este mes)`, `Unidades registradas (total)`, `Usuarios activos (total)`) también en el `<select>` y toast, regla descriptiva y fecha `actualizadoen` formateada (`dd/MM/yyyy HH:mm`).
   * `billing.service.ts`, `billing-management.controller.ts` / `.view.html`: selector de empresa para SuperAdmin, paginación con `<app-pagination-bar>`, default `preciounitario` corregido de `'99.00'` a `'49.00'` y fechas formateadas (`dd/MM/yyyy`).

4. **Pruebas y Compilación:**
   * `tests/test_quotas_billing_prompt6.py`: **4/4 PASSED** (bloqueo del 4º usuario en Trial con 429, transición automática a `vencida` al consultar, paridad exacta `/invoices` = `/billing/history` = `/reports/analytics`, límites ilimitados en Enterprise).
   * Suites combinadas (`test_quotas_billing_prompt6.py`, `test_sprint4_reportes_y_suscripciones.py`, `test_subscriptions_cu036_cu037.py`, `test_dashboard_integral_36m.py`, `test_users.py`, `test_ai_cross_tenant.py`): **33/33 PASSED**.
   * `npm run build` (Angular): compilación exitosa con 0 errores (`dist/frontend`).

---

## 0.1 Sesión previa (2026-12-02): PROMPT 5 - Paginación Real y Autocompletado Remoto de Unidades

### 1. Acciones Realizadas y Cambios en Backend y Frontend Web

1. **Backend (`trazabilidad/backend` — 100% compatible con app móvil Flutter):**
   * `app/main.py`: Agregado `expose_headers=["X-Total-Count"]` en `CORSMiddleware`.
   * `qr_controller.py` / `qr_views.py`, `reception_controller.py` / `reception_views.py`, `shipment_controller.py` / `shipment_views.py`:
     * Calculan `total` real sobre la consulta filtrada y envían la cabecera `X-Total-Count`.
     * Soportan el query param opcional `paginated: bool = False`: cuando es `false` (default para móvil y tests actuales) devuelven la lista directa `List[...]`; cuando es `true` devuelven `{ total, items }`.
   * `unit_controller.py`: Agregado filtro opcional `idunidad: Optional[int]` en `GET /api/v1/units` para resolver selecciones puntuales en autocompletados.
   * `document_controller.py`: Resolución en batch de `UnidadProducto` en `list_documents` para poblar `numeroserie` en la tabla.

2. **Frontend Web Angular (`trazabilidad/frontend/src/app/`):**
   * Componentes reutilizables compartidos:
     * `controllers/shared/pagination-bar.controller.ts` & `views/shared/pagination-bar.view.html` (`<app-pagination-bar>` con selector de tamaño `10/20/50/100`, anterior/siguiente y texto `"Mostrando X - Y de N ..."`).
     * `controllers/shared/unit-autocomplete.controller.ts` & `views/shared/unit-autocomplete.view.html` (`<app-unit-autocomplete>` con búsqueda remota debounced de 250ms sobre `UnitService.searchUnits`).
   * Servicios actualizados: `unit.service.ts` (`searchUnits`), `qr.service.ts` (`paginated=true` + lectura de `total`), `reception.service.ts` (`paginated=true` + `totalSignal`) y `transport.service.ts` (`paginated=true` + `totalSignal`).
   * Paginación real y total real integrados en: Compras (`purchase-management`), Recepciones (`reception-management`), Envíos (`transport-management`) y Alertas (`alert-management`), completando los 7 listados junto con Documentos, Unidades y Códigos QR.
   * Selectores `<select>` de unidades reemplazados por `<app-unit-autocomplete>` en: Documentos (barra de filtros + modal adjuntar), Alertas (barra de filtros + modal registrar incidencia) y Certificados (selector principal).

3. **Pruebas y Compilación:**
   * `tests/test_pagination_prompt5.py`: **1/1 PASSED** (cubre `/units`, `/documents`, `/qr/units`, `/receptions` y `/shipments` tanto en modo móvil `List[] + X-Total-Count` como `paginated=true`).
   * `npm run build` (Angular): compilación exitosa con 0 errores (`dist/frontend`).

---

## 0.0. Sesión previa (2026-12-02): PROMPT 4 - Trazabilidad Completa, Sugerencias con Eventos y Certificado Público

### 1. Acciones Realizadas y Cambios en Backend, Seed y Frontend Web

1. **Seed Idempotente y Saneamiento de Datos (`trazabilidad/backend/seed_traceability_prompt4.py`):**
   * Garantiza al menos **5 iPhones** por empresa activa (mezcla de vendidos y disponibles) con la cadena completa y cronológicamente creciente (`fabricacion` → `control_calidad_apple` → `exportacion` → `transporte_aereo` → `llegada_puerto` → `despacho_aduanero` → `transporte_terrestre` → `recepcion_almacen`, y `venta` cuando el estado es `vendido`/`devuelto`).
   * Corrige la unidad `DEMO-2-SN-001` en TechImport (`disponible`) completando su cadena hasta `recepcion_almacen` para alinear su historial con su estado actual.
   * Completa la cadena completa y QR activo en unidades clave (`DNP7166097RPW2` / `#31567` en Apple Bolivia y `HSALE-02-202611-P06-V` en TechImport).
   * Calcula `payloadhash` SHA-256 canónico (`BlockchainRegistryService.compute_payload_hash`) y registra el anclaje en `registroblockchain` con estado `confirmado`, `txhash`, `blocknumber` y `network='sepolia'`.
   * Ejecutado contra Supabase: **47 unidades actualizadas, +397 eventos, 398 anclajes blockchain**. Segunda corrida con `--dry-run`: **+0 eventos** (idempotencia verificada).

2. **Backend (`trazabilidad/backend/app/packages/p4_trazabilidad/`):**
   * `views/cu015_unidades_producto/unit_views.py`: Agregado campo aditivo `total_eventos: int = 0` en `UnitResponse`.
   * `controllers/cu015_unidades_producto/unit_controller.py`: Agregados query params opcionales `con_eventos: Optional[bool]` y `sort_by: Optional[str]` (`"eventos"` prioriza mayor cantidad de eventos, productos `iPhone` y unidades vendidas) y conteo batch de `total_eventos` sin afectar contratos de la app móvil.
   * `views/cu016_codigos_qr/public_trace_views.py`: Agregados campos opcionales `payloadhash`, `txhash`, `blocknumber`, `blockchain_network`, `blockchain_estado` en `TraceEventoInfo`.
   * `controllers/cu016_codigos_qr/public_trace_controller.py`: Outerjoin con `RegistroBlockchain` para exponer hashes/tx por evento, búsqueda flexible por `uuidpublico`, `numeroserie` (case-insensitive), `imei1`, `imei2`, `tokenpublico` o `url`, y preservación de `404` cuando se consulta por UUID de unidad sin QR activo (`test_trace_unidad_sin_qr_activo_devuelve_404`).

3. **Frontend Web Angular (`trazabilidad/frontend/src/app/`):**
   * `models/auth.models.ts` y `models/trace.model.ts`: Añadido `total_eventos` a `UnitItem` y campos blockchain a `TraceEventoInfo`.
   * `controllers/services/unit.service.ts` y `trace.service.ts`: Parámetros opcionales `conEventos` y `sortBy` en `getUnits()`, y `encodeURIComponent` en `getTrace()`.
   * `controllers/pages/traceability.controller.ts` y `views/pages/traceability.view.html`: Chips sugeridos cargados con `con_eventos=true` y `sort_by=eventos` mostrando conteo real de eventos y estado; botón `Ver Certificado Público` renderizado como `<a [routerLink]="['/trace', t.uuidpublico]" target="_blank">` para abrir la página pública sin bloqueos ni login; visualización de `txhash`, `blocknumber` y `payloadhash` en cada hito.
   * `controllers/pages/public-trace.controller.ts` y `views/pages/public-trace.view.html`: Carga del certificado usando `res.uuidpublico || uuid` (soporte cuando se entra por serie) y renderizado de `txhash` / `payloadhash` en la línea de tiempo pública.

4. **Pruebas y Compilación:**
   * `tests/test_public_trace.py`: **8/8 PASSED** (incluyendo nuevos tests `test_trace_busqueda_por_serie_e_imei_con_blockchain` y `test_units_con_eventos_y_ordenamiento`).
   * `npm run build` (Angular): compilación exitosa con 0 errores (`dist/frontend`).

5. **Siguiente Paso del Plan de Correcciones (`.txt`):**
   * **PROMPT 5:** Listados con paginación real (`{ items, total }`, anterior/siguiente, "mostrando X-Y de N") y selectores de unidad con autocompletado remoto sin cargar 900+ filas.

---

## 0.1. Sesión previa (2026-11-24): Reportes Dinámicos de IA para SuperAdmin (Comparativa Multi-Empresa) en Web

**Petición del Usuario:**
1. *"diseñame una implementacion en el superadmin en la parte de reportes dinamico ia , reportes de comparaciones entre todas las empresas, solo eso"*
2. *"solo en la parte web implementalo, no lo hagas en el movil"*
3. *"¿el dashboard se actualiza si vendo o aumento algo?"*

### 1. Acciones Realizadas y Cambios en Backend y Frontend Web

1. **Parser de Consultas en Lenguaje Natural (`backend/app/services/ai/voice_query_parser.py`):**
   * Agregada la intención de primer nivel `comparacion_tenants` con frases clave ("comparar empresas", "comparacion entre empresas", "ranking de empresas", "benchmark multiempresa", "ventas por empresa", "stock por empresa").
   * Integración de `Benchmark Comparativo Multi-Empresa (SuperAdmin)` en la interpretación canónica.

2. **Motor de Agregación Cross-Tenant y Seguridad (`backend/app/services/ai/voice_query_engine.py`):**
   * Implementada la función `query_cross_tenant_comparison_data(db, query, parsed)` que agrega datos reales de todos los `Tenant` activos:
     * Ventas netas y monto facturado acumulado (`Venta.total`).
     * Stock disponible (`UnidadProducto.estado == 'disponible'`).
     * Unidades vendidas históricas o por período.
     * Garantías activas (`GarantiaUnidad` unidas a `UnidadProducto`).
     * Alertas e incidencias de telemetría registradas (`Alerta.idalerta`).
   * Generación de KPIs consolidados (`Empresa Líder en Ventas`, `Facturación Red Consolidada`, `Stock Global Disponible`, `Garantías Tramitadas`), gráfico de barras horizontales (`chart_type: 'bar'`) y tabla multidimensional con ranking.
   * Síntesis ejecutiva y mensaje de voz TTS con datos deterministas consolidados de la red.
   * Protección estricta: `process_voice_query` valida `if not is_superadmin: raise HTTPException(status_code=403)` ante cualquier consulta cross-tenant.

3. **Controlador y Exportación Segura (`backend/app/packages/p4_trazabilidad/controllers/cu022_ia/ai_report_controller.py`):**
   * Detección de privilegios mediante `_es_superadmin(db, current_user)`.
   * En `export_report_document`, verificación de que snapshots marcados con `is_cross_tenant: True` solo puedan ser descargados en PDF/Excel por un SuperAdministrador (403 Forbidden para usuarios estándar).

4. **Frontend Web Angular (`frontend/src/app/controllers/pages/dashboard.controller.ts` y `dashboard.view.html`):**
   * Detección reactiva de rol SuperAdministrador (`isSuperAdmin()`).
   * Activación de 4 chips de acceso rápido específicos para SuperAdmin:
     * `🏢 Comparativa de ventas e ingresos entre todas las empresas`
     * `📊 Ranking de stock y rotación de inventario en la red`
     * `🚨 Comparación de incidencias y garantías por empresa`
     * `📈 Participación de mercado entre todas las empresas`
   * Badge distintivo `🌐 SuperAdmin Multi-Tenant` en el modal del asistente y `🏢 Benchmark Multi-Empresa` en el encabezado del reporte generado.
   * Cero modificaciones en la app móvil Flutter (alcance estrictamente WEB solicitado por el usuario).

5. **Pruebas Automatizadas y Verificación:**
   * Creada la suite `backend/tests/test_ai_cross_tenant.py` (4 tests pasando al 100% contra la base de datos Supabase):
     * Parser reconoce intenciones comparativas.
     * SuperAdmin genera reporte comparativo completo con KPIs, ranking y gráfico de barras.
     * Usuario sin rol SuperAdministrador recibe 403 Forbidden.
     * Descarga de documento comparativo PDF/Excel bloqueada (403) para no-SuperAdmin.
   * `npm run build` en Angular completado con 0 errores.
   * Backend desplegado en Railway `sprint#4`.

**Petición del Usuario:**
"ahora implementa la prioridad 0" (siguiendo las directrices canónicas de `prompts_correcciones_grupo5.txt`):
* **Prompt 1 (Bitácora & Notificaciones CU-005):** Filtrado estricto por tenant en backend; agregar columnas Usuario (email) y Empresa; sólo SuperAdmin ve todas las empresas o filtra por tenant.
* **Prompt 2 (Usuarios & Roles CU-002, CU-003):** Filtrado estricto por tenant en backend; 403/404 ante operaciones cross-tenant; ocultar selector de empresas para no-SuperAdmin; proteger filas de usuarios privilegiados.
* **Prompt 3 (RBAC & Permisos):** Mutación de documentos restringida a SuperAdmin, AdminEmpresa y GestorOperaciones (Ventas/Postventa solo consulta y verifica); Auditor con acceso de solo lectura limpio a Unidades, QR, Envíos, Documentos, Catálogo Empresa y Certificados sin botones de acción; suprimir "Total: 0" ante mensajes de error.

### 1. Acciones Realizadas y Cambios en Backend y Frontend

1. **Prompt 1 - Bitácora y Notificaciones (CU-005):**
   * `backend/.../bitacora_views.py`: Se extendió `BitacoraResponse` agregando `usuario_email: Optional[str]`, `usuario_nombre: Optional[str]`, `empresa_nombre: Optional[str]` e `idtenant: Optional[int]`.
   * `backend/.../bitacora_controller.py`:
     * `list_bitacora`: Aplica filtro estricto por `UsuarioTenant.idtenant == active_tenant_id` para usuarios que no sean SuperAdministrador. Para SuperAdministrador, permite ver todas las empresas o filtrar por el parámetro `tenant_id`. Se realizan joins con `User` y `Tenant` para poblar el email del actor y la razón social de la empresa.
     * `list_notifications`: Restringe las notificaciones estrictamente al `idusuario` del `current_user` y sus vínculos en la empresa activa.
     * Endpoint `@router.get("/bitacora")`: Asegura la inyección de `current_user: User = Depends(get_current_user)` y el query param `tenant_id: Optional[int] = None`.
   * `frontend/.../auth.models.ts`: Se actualizaron las interfaces `BitacoraItem` y `BitacoraResponse`.
   * `frontend/.../audit-notification.view.html`: Se agregaron las columnas `Usuario` (email del actor) y `Empresa` en la tabla de bitácora.

2. **Prompt 2 - Gestión de Usuarios y Asignación de Roles (CU-002, CU-003):**
   * `backend/.../user_controller.py`:
     * `list_users`: Filtra rigurosamente por `UsuarioTenant.idtenant == active_tenant_id`. Excluye usuarios SuperAdministrador de los listados de tenants estándar y excluye al usuario raíz plataforma (ID 1, `admin@trazabilidad.com`) de empresas ajenas a iStore Bolivia.
     * `_build_user_response`: Acepta `tenant_id: Optional[int] = None` para evitar asignar la empresa incorrecta en usuarios con múltiples vínculos históricos.
   * `backend/.../role_controller.py`:
     * `get_user_roles`: Retorna `404 Not Found` si un usuario no-SuperAdmin intenta consultar roles de un SuperAdmin o de un usuario que no pertenece a su tenant activo.
     * `assign_user_roles`: Retorna `403 Forbidden` si un `AdministradorEmpresa` intenta asignar el rol `SuperAdministrador` o si intenta mutar roles de un SuperAdmin o usuario cross-tenant.
   * `frontend/.../user-management.controller.ts`:
     * Incorporación de métodos reactivos `isSuperAdmin()` y `canModifyUser(user)`.
   * `frontend/.../user-management.view.html`:
     * El selector de empresas `<select>` se oculta condicionalmente con `@if (isSuperAdmin() && tenants().length > 0)`.
     * Las filas de usuarios protegidos (SuperAdministrador o usuarios fuera de la empresa) ocultan los botones de Editar/Eliminar y muestran un badge `"Protegido"`.

3. **Prompt 3 - Gobernanza RBAC y Auditoría:**
   * `backend/.../document_controller.py`:
     * Se crearon las tuplas canónicas de roles:
       `ROLES_MUTACION_DOCUMENTOS = ("SuperAdministrador", "AdministradorEmpresa", "GestorOperaciones")`
       `ROLES_CONSULTA_DOCUMENTOS = ("SuperAdministrador", "AdministradorEmpresa", "GestorOperaciones", "GestorVentasPostventa", "Auditor")`
     * Endpoints de mutación (`POST /units/{idunidad}`, `DELETE /{iddocumento}`) protegidos estrictamente con `requires_mutacion_documentos`.
   * `backend/.../unit_controller.py`: Se habilitó al rol `Auditor` para consultar `GET /units` (`ROLES_CONSULTA_UNIDAD`).
   * `backend/.../qr_controller.py`: Se habilitó al rol `Auditor` para consultar `GET /qr/units` (`ROLES_CONSULTA_QR`).
   * `backend/.../shipment_controller.py`: Se habilitó al rol `Auditor` para consultar `GET /shipments` y `GET /shipments/{idenvio}`.
   * `frontend/.../app.routes.ts`: Se otorgaron permisos de ruta para `Auditor` en `qr-codes`, `tenant-catalog` y `documents`, y para `GestorOperaciones` en `documents`.
   * `frontend/.../dashboard.controller.ts`: Se sincronizó el acceso rápido al menú de documentos.
   * `frontend/.../document-management.controller.ts` & `view.html`: Se inyectó `AuthService` y se creó `canManageDocs()`, ocultando `+ Adjuntar Documento` y `Eliminar` para `Auditor` y `GestorVentasPostventa`.
   * `frontend/.../unit-management.controller.ts` & `view.html`: Se ocultaron botones de mutación para `Auditor`.
   * `frontend/.../transport-management.controller.ts` & `view.html`: Se ocultaron acciones de creación, transición de estado y registro de hitos logísticos para `Auditor`.
   * Supresión de mensajes `"Total: 0"` o listas vacías redundantes cuando existe un mensaje de error activo en pantalla.

4. **Validaciones y Pruebas Unitarias:**
   * Suite ejecutada contra Supabase Cloud (`aws-0-us-west-2.pooler.supabase.com`):
     * `test_audit.py`: 3 passed (100%)
     * `test_users.py`: 10 passed (100%)
     * `test_roles.py`: 5 passed (100%)
     * `test_rbac.py`: 5 passed (100%)
     * `test_documents_cu032.py`: 9 passed (100%)
     * **Resultado Total: 32 PASSED | 0 FAILED | 0 ERRORS**
   * Compilación exitosa de Frontend Angular (`ng build` -> Initial total 1.07 MB).

5. **Despliegues en la Nube:**
   * **Backend Railway:** Desplegado mediante `railway up --service sprint#4` hacia `https://sprint4-production.up.railway.app`.
   * **Frontend Vercel:** Desplegado en producción con alias público canónico limpio:
     **`https://grupo5-trazabilidad.vercel.app`** (HTTP 200 sin intercepción de equipo).

6. **Control de Versiones (Git):**
   * Commit y push ejecutados a `https://github.com/RafaelLMCHO/Grupo5_si2.git` en la rama `Rafael`.

---

**Petición del Usuario:**
1. Desbloquear enlaces individuales de Vercel para acceso público sin login de equipo (SSO).
2. Solventar observaciones de credenciales demo para móvil (`admin@istore.com`, `superadmin@trazabilidad.com` y cuenta `Consumidor`).
3. Reparar reporte de voz en móvil.
4. Generar APK Release de Flutter para pruebas en físico.

### 1. Acciones Realizadas y Verificaciones
1. **Desbloqueo de Vercel SSO:**
   * Se parcheó el proyecto en la API de Vercel con `ssoProtection: null`.
   * Verificado con HTTP 200 directo tanto en la URL principal `https://frontend-sepia-seven-97.vercel.app` como en la URL individual de despliegue `https://frontend-hbvjomrpq-sistemas26.vercel.app`.
2. **Creación y Validación de Usuario Consumidor (CU-028):**
   * Se creó en Supabase Cloud el usuario `consumidor@istore.com` (idusuario `14711`, contraseña hasheada `Admin123!`).
   * Se asoció a Tenant 1 (`iStore Bolivia S.A.`, idusuariotenant `16989`) con rol `Consumidor` (`idrol = 5`).
   * Se vinculó al `actorcadena` ID `2207` actualizando su email a `consumidor@istore.com`.
   * Verificado contra Railway: `GET /api/v1/consumer/history` retorna **144 compras históricas** con número de serie y UUIDs por un total de \$204,984.00 USD.
3. **Ajustes en Flutter Móvil:**
   * `api_config.dart`: Configurado `cloudRailway` (`https://sprint4-production.up.railway.app/api/v1`) como backend por defecto.
   * `ai_assistant_controller.dart`: Detección dinámica de locales compatibles con español (`es_BO`, `es_419`, `es_US`) para el reconocedor de voz offline de Android en Bolivia y feedback de error visible en pantalla.
   * `login_view.dart`: Configurados por defecto Tenant `1`, `admin@istore.com`, `Admin123!` y agregados 3 botones rápidos (ActionChips): `Admin iStore`, `SuperAdmin` y `Consumidor`.
4. **Compilación de APK Release Exitosa:**
   * Artefacto compilado: `mobile/build/app/outputs/flutter-apk/app-release.apk` (70.0MB).
5. **Git Push:**
   * Cambios commiteados y subidos a `https://github.com/RafaelLMCHO/Grupo5_si2.git` rama `Rafael`.

---

## 0. Sesión actual (2026-11-23): Despliegue de Frontend Web en Vercel

**Petición del Usuario:** Subir el frontend web a Vercel.

### 1. Despliegue en Producción
* **Comando:** `vercel --prod --yes` ejecutado exitosamente.
* **URL Canónica de Producción:** **`https://frontend-sepia-seven-97.vercel.app`**
* **Deployment URL:** `https://frontend-hbvjomrpq-sistemas26.vercel.app`
* **Verificación:** Código HTTP 200 y bundle compilado `main.js` verificado apuntando a `https://sprint4-production.up.railway.app/api/v1`.

## 0. Sesión actual (2026-11-23): Despliegue en Railway (Proyecto Independiente `sprint#4`) y Conexión Supabase Cloud

**Petición del Usuario:** Subir todo a Railway en un proyecto nuevo llamado `sprint#4` (Opción A: preservando intacto el proyecto `si2_parcial2`).

### 1. Infraestructura Desplegada en Railway
1. **Nuevo Proyecto Aislado:**
   * **Nombre:** `sprint#4` (ID: `4889a3c5-4ac9-49f3-bd7e-f75ce14bf66c`).
   * **Entorno:** `production` (ID: `4c059e0c-bbf5-4125-a4e4-b86a74ef0aa9`).
   * **Servicio:** `sprint#4` (ID: `0e7c902a-f148-4bf5-8172-786260fdedad`).
   * **Dominio Público Oficial:** `https://sprint4-production.up.railway.app`
2. **Configuración de Variables de Entorno en Railway:**
   * `DATABASE_URL`: `postgresql+psycopg://postgres.vwonuktrcpnyoknrzrfs:Rafael2026Trazabilidad!@aws-0-us-west-2.pooler.supabase.com:5432/postgres` (Utilizando el Supabase Session Pooler compatible con IPv4/IPv6 en AWS us-west-2).
   * `SUPABASE_URL`: `https://vwonuktrcpnyoknrzrfs.supabase.co`
   * `BLOCKCHAIN_ENABLED`: `false`
   * `PORT`: `8000`
   * `CORS_ORIGINS`: `*`
   * `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`.
3. **Validaciones en Producción (100% Exitosas):**
   * **Healthcheck:** `GET https://sprint4-production.up.railway.app/health` -> `{"status":"ok","app":"Sistema de Trazabilidad","db":"connected"}`.
   * **Autenticación Multi-Tenant:** `POST /api/v1/auth/login` con credenciales reales (`admin@istore.com`, `demo`) generando JWT bearer token.
   * **Consultas de Datos:** `GET /api/v1/units` retornando unidades reales desde Supabase.
   * **Inteligencia Artificial por Voz:** `POST /api/v1/ai/voice-report` generando reportes ejecutivos dinámicos, KPIs, gráficos y enlaces de descarga oficial.
4. **Clientes Actualizados con la Nueva URL:**
   * `trazabilidad/frontend/src/environments/environment.prod.ts` -> `https://sprint4-production.up.railway.app/api/v1`
   * `trazabilidad/mobile/lib/core/api_config.dart` -> `https://sprint4-production.up.railway.app/api/v1`

---

## 0. Sesión actual (2026-11-23): Migración Integral de Base de Datos y Poblado en Supabase Cloud

**Petición:** Subir la base de datos completa con todos sus datos poblados a Supabase Cloud.

### 1. Proceso de Migración Ejecutado
1. **Exportación limpia (`supabase_dump_completo.sql` - 7.4 MB):**
   * Generado con `pg_dump` mediante flags `--no-owner --no-acl` para evitar colisiones de permisos en el entorno gestionado de Supabase.
2. **Carga y Verificación en Supabase (`db.vwonuktrcpnyoknrzrfs.supabase.co`):**
   * Conexión directa y ejecución con `psql` completando DDL, tipos enum, 53 tablas en `public`, índices, secuencias (`setval`) y claves foráneas.
   * **Auditoría de datos en la nube (38,386 registros cargados exitosamente):**
     * `tenant`: 9 empresas (SuperAdmin + 8 empresas comerciales).
     * `usuario`: 35 usuarios.
     * `producto`: 61 productos Apple.
     * `varianteproducto`: 73 variantes.
     * `catalogotenant`: 175 productos en catálogo.
     * `unidadproducto`: 7,697 unidades con serial e IMEI.
     * `codigoqr`: 5,996 códigos QR generados.
     * `compra` / `compradetalle`: 310 órdenes y 966 líneas.
     * `recepcioncompra`: 296 recepciones.
     * `envio` / `condiciontransporte`: 306 despachos y 3,074 lecturas IoT.
     * `venta` / `ventadetalle`: 3,051 ventas y 3,059 detalles.
     * `pago` / `factura`: 3,061 pagos y 288 facturas.
     * `bitacora`: 4,010 eventos de auditoría inmutable.
     * `alerta`: 2,803 incidencias y alertas operativas.
     * `registroblockchain`: 3,061 registros notarizados on-chain con hashes SHA-256.
     * `suscripcion`: 10 planes activos.
3. **Reconexión del Backend:**
   * Actualizado `DATABASE_URL` y `SUPABASE_URL` en `trazabilidad/backend/.env`.
   * Reiniciado FastAPI (`http://127.0.0.1:8000`), respondiendo `/health` con `db: connected` y probando exitosamente autenticación JWT y reportes IA de voz contra Supabase.

## 0. Sesión actual (2026-11-23): Auditoría Integral de la App Móvil y Regla de Visibilidad en AndroidManifest

**Petición:** Análisis de conectividad de la aplicación móvil Flutter y adición de la regla de visibilidad de paquete en AndroidManifest.xml.

### 1. Hallazgos y Corrección
* **Auditoría:** Se verificó la alineación al 100% de los 27 endpoints en `ApiConfig` contra los controladores de FastAPI, la navegación en `DashboardView`, y la visualización de gráficos nativos con `fl_chart`.
* **Corrección Android 11+:** Se añadió el `<intent>` con `android.speech.RecognitionService` en el bloque `<queries>` de `trazabilidad/mobile/android/app/src/main/AndroidManifest.xml` para evitar que las políticas de *Package Visibility* bloqueen el reconocimiento de voz nativo en Android 11+.

## 0. Sesión actual (2026-11-23): Gráficos Dinámicos y Diagnóstico del Error 'network' en Reconocimiento de Voz

**Petición:** Diagnóstico del error `⚠️ Error en reconocimiento de voz: network` mostrado en el asistente de voz y verificación de gráficos.

### 1. Diagnóstico del Error `network` en Web Speech API
* **Naturaleza del Error:** El error no proviene del backend FastAPI ni de la base de datos PostgreSQL, ni depende del tenant autenticado.
* **Causa Raíz:** Ocurre en el navegador del cliente mediante la Web Speech API (`SpeechRecognition`). En navegadores basados en Chromium (Chrome, Brave, Edge), el navegador intenta enviar el stream de audio del micrófono a los servidores en la nube de Google (`speech.googleapis.com`). Si el usuario utiliza **Brave Browser** (que bloquea llamadas a Google por defecto en sus escudos de privacidad), si no hay conexión externa a internet o si un bloqueador de rastreo/adblocker bloquea el endpoint de Google, la API del navegador emite el evento `onerror: { error: 'network' }`.
* **Solución y UX:**
  1. La aplicación dispone de fallback completo por teclado: cualquier consulta puede escribirse en el input o ejecutarse con las píldoras de sugerencias rápidas.
  2. En Brave Browser: habilitar `brave://settings/privacy` -> *"Usar servicios de Google para reconocimiento de voz"*.
  3. En Google Chrome/Edge: verificar permisos de micrófono y acceso a internet.

### 2. Estado de la Suite de Pruebas y Exportación Excel
* Corregida firma de `generate_excel_bytes` en `report_generator.py` para soportar parámetros gráficos kwargs.
* **Suite de pruebas:** **252 tests verdes (100% pasando)**.
* Servidores FastAPI (:8000) y Angular (:4200) activos y operativos.

---

## 0. Sesión actual (2026-11-23): Resolución Integral de Consultas del Asistente por Voz en Todos los Tenants

**Petición:** Diagnosticar y corregir por qué no estaban funcionando la mayoría de las consultas en el asistente de informes dinámicos por voz en los tenants.

### 1. Diagnóstico de Causas Raíz
1. **Error Enum SQL en Consultas de Ventas (`Top 10 productos más vendidos`):**
   * El parser determinista mapeaba `"vendidos"` a `estado="vendido"`.
   * En `query_sales_ranking_data`, se aplicaba `Venta.estado == parsed.estado`.
   * En PostgreSQL, `Venta.estado` utiliza el enum `estado_venta_enum` (`pendiente`, `pagada`, `enviada`, `entregada`, `cancelada`, `devuelta`). El valor `'vendido'` pertenece a `UnidadProducto.estado` (`estado_unidad_enum`), no a `Venta`.
   * Esto provocaba una excepción `InvalidTextRepresentation: la sintaxis de entrada no es válida para el enum estado_venta_enum: «vendido»` y un error 500 no capturado que abortaba la transacción en la sesión de base de datos.
2. **Ventana Temporal Estricta en Envíos Logísticos (`Envíos de la última semana`):**
   * Los registros históricos del seed tenían fechas de despacho hasta mediados de noviembre de 2026. Al consultar por los últimos 7 días respecto al día actual, la consulta SQL retornaba 0 filas.
3. **Falta de Reconocimiento de Familias de Productos y Filtro de Inventario:**
   * La resolución de catálogo buscaba substrings exactos del nombre del modelo (`iPhone 15 Pro Max`). Consultas como *"Stock disponible de iPhones"* no coincidían exactamente con ningún modelo individual y retornaban todo el inventario sin filtrar.
   * `query_inventory_data` no aplicaba `parsed.estado` ni `parsed.producto` en el listado de unidades.
4. **Brecha de Sembrado en Inquilinos Registrados Posteriormente (Tenants 7166, 7167, 7168):**
   * Las empresas `Apple Bolivia SRL` (7166), `Sucursal Santa Cruz` (7167) y `RafaelStore` (7168) fueron creadas sin actores de cadena, sin catálogo de precios ni ubicaciones logísticas, y `seed_historical_6m.py` tenía un filtro excluyente `Tenant.idtenant <= 5`. Por tanto, al cambiar a estas empresas, cualquier consulta devolvía 0 registros.

### 2. Soluciones Implementadas
1. **Blindaje en Parser (`voice_query_parser.py`) y Motor SQL (`voice_query_engine.py`):**
   * En `parse_query`: se evita asignar `estado = "vendido"` cuando la intención es comercial (`ventas`, `rentabilidad`, `garantias`), ya que describe la acción comercial y no el sub-estado de una orden de venta.
   * En `query_sales_ranking_data`: se valida que `parsed.estado` pertenezca estrictamente a los valores válidos de `estado_venta_enum`. Por defecto, se excluyen únicamente las ventas `cancelada`.
   * En `_resolver_filtros_catalogo`: se añadió detección automática de familias Apple (`iPhone`, `MacBook`, `iPad`, `AirPods`, `Watch`).
   * En `query_inventory_data`: se aplican filtros `UnidadProducto.estado == parsed.estado` y `Producto.nombre.ilike(f"%{parsed.producto}%")` tanto al desglose como a la tabla y los KPIs.
   * En `query_logistics_data`: si un rango temporal estrecho retorna 0 envíos, se aplica un fallback automático a los despachos y telemetría IoT más recientes del tenant.
2. **Onboarding y Sembrado Completo de 36 Meses para Todos los Tenants:**
   * En `seed.py`: se agregaron los tenants 7166, 7167 y 7168 a `TENANTS_DATA`, inicializando sus catálogos con precios y márgenes, actores de cadena y almacenes en Santa Cruz.
   * En `seed_historical_6m.py`: se cambió el filtro a `Tenant.nit != "000000000"`, abarcando todas las empresas comerciales.
   * Ejecutado `seed_historical_36m.py`: +21,684 registros insertados con éxito en la base de datos local para los 8 tenants comerciales.
3. **Frontend (`dashboard.controller.ts`):**
   * Prompt rápido actualizado a: `'🚚 Envíos recientes y telemetría IoT'`.
4. **Verificación:**
   * Las 9 consultas fueron ejecutadas y verificadas contra la base de datos real en los 8 tenants comerciales, confirmando 100% de respuestas exitosas y datos enriquecidos.
   * Suite de pruebas `pytest tests/`: **251 passed (100% verde)**.
   * Cero commits ni pushes a Git.

---

## 0. Sesión actual (2026-11-23): Implementación de las 3 Consultas de Mayor Impacto en el Asistente IA (CU-022)

**Petición:** Implementar para todas las empresas (multi-tenant) las 3 consultas de inteligencia estratégica más recomendadas:
1. Rentabilidad y Margen Comercial (precio de venta vs. costo promedio).
2. Control de Calidad, Devoluciones y Garantías (tasa de incidencias por modelo).
3. Seguridad Criptográfica, Blockchain y Alertas de Sospecha (inmutabilidad on-chain y fraudes).

### 1. Implementación Realizada
1. **Parser de Lenguaje Natural (`voice_query_parser.py`):**
   * Agregadas 3 nuevas intenciones deterministas con soporte multi-período: `rentabilidad`, `garantias` y `blockchain`.
   * Frases clave: margen de ganancia, más rentable, margen comercial, tasa de devoluciones, garantías, reclamos, notarizadas en blockchain, alertas de sospecha, falsificación.
   * `interpretation()` actualizado para reflejar criterios de rentabilidad, calidad y seguridad criptográfica.
2. **Motores de Consulta en Backend (`voice_query_engine.py`):**
   * `query_profitability_data`: cruza catálogo de empresa (`CatalogoTenant`) y ventas (`VentaDetalle`) calculando margen unitario en USD, margen porcentual y beneficio bruto estimado. Devuelve KPIs ejecutivos, bar chart y tabla analítica.
   * `query_warranty_quality_data`: analiza reclamos de garantía (`GarantiaUnidad`), devoluciones procesadas (`Devolucion`, `DevolucionUnidad`) y unidades vendidas, determinando la tasa global de falla (%) y el motivo preponderante (defecto de fábrica, daño en transporte, insatisfacción).
   * `query_blockchain_security_data`: consolida eventos de trazabilidad, transacciones confirmadas on-chain en Ethereum/Polygon (`RegistroBlockchain`), reportes de sospecha (`ReporteSospecha`), alertas activas (`Alerta`) y consultas de autenticidad QR (`ConsultaTrazabilidad`).
3. **Síntesis Ejecutiva y Fallbacks Semánticos:**
   * Ampliado `synthesize_with_gemini` para generar resúmenes por voz y diagnósticos estratégicos en Markdown para `rentabilidad`, `garantias` y `blockchain`.
   * Integrados chips de preguntas de seguimiento recomendadas (`followups`) según la intención activa.
4. **Actualización de Frontend (`dashboard.controller.ts`):**
   * Agregados los nuevos prompts rápidos con un solo clic a `quickPrompts`:
     * `💰 Top 5 productos con mayor margen de ganancia`
     * `🛠️ Tasa de devoluciones y garantías de los últimos 6 meses`
     * `🔗 Unidades notarizadas en blockchain y alertas de sospecha`
5. **Pruebas Automatizadas:**
   * Creado `tests/test_ai_voice_new_queries.py`: 6 tests unitarios y de integración API verificando parser, KPIs, gráficos, tablas y exportaciones para las 3 consultas.
   * Suite completa: **251 passed (100% verde)**.
   * Cero commits ni pushes a Git.

---

## 0. Sesión actual (2026-11-23): Segregación Estricta del SuperAdministrador en Frontend (Plano de Control SaaS)

**Petición:** Retirar del frontend del `SuperAdministrador` todos los casos de uso y accesos a los que no debe tener permiso (módulos operacionales de empresas clientes: catálogo de empresa, actores, ubicaciones, unidades, compras, recepciones, QR, transporte, trazabilidad interna, certificados de unidad, documentos, alertas, ventas, postventa y reportes de empresa), así como el selector de empresa en la barra de navegación.

### 1. Implementación Realizada en Frontend
1. **Protección Estricta en Rutas (`role.guard.ts`):**
   * Eliminado el bypass incondicional `if (roles.includes('SuperAdministrador')) return true;`.
   * Ahora evalúa con precisión quirúrgica si el rol del usuario está explícitamente contenido en `allowedRoles`.
2. **Depuración de Rutas Operacionales (`app.routes.ts`):**
   * Removido `'SuperAdministrador'` de los guards de las 15 rutas operacionales de empresas clientes (`/tenant-catalog`, `/actors`, `/locations`, `/units`, `/purchases`, `/receptions`, `/qr-codes`, `/shipments`, `/alerts`, `/documents`, `/certificates`, `/traceability`, `/sales`, `/post-sales`, `/reports`).
   * El SuperAdministrador solo tiene acceso a las rutas del Plano de Control SaaS (`/tenants`, `/users`, `/roles`, `/subscription-plans`, `/subscriptions`, `/bitacora`, `/categories`, `/products`, `/certifications`, `/quotas`, `/billing`).
3. **Control de Acceso Dinámico a la Barra de Navegación (`dashboard.controller.ts`):**
   * En `canAccess(module: string)`, si el rol es `SuperAdministrador`, retorna `true` estrictamente para los módulos de `saasControlPlaneModules`:
     `['tenants', 'users', 'roles', 'subscription-plans', 'subscriptions', 'bitacora', 'categories', 'products', 'certifications', 'quotas', 'billing']`.
   * Cualquier módulo operacional de inquilino retorna `false`, ocultándolo por completo de la barra de navegación.
4. **Eliminación del Selector de Cambio de Empresa (`dashboard.view.html`):**
   * Eliminado el dropdown `<select>` de cambio de contexto de empresa (`switch-tenant`) que permitía al SuperAdmin saltar entre inquilinos. Ahora muestra únicamente el badge informativo de su tenant (`Plataforma SaaS`).
   * El panel de analítica operacional (`<app-analytics-panel>`) queda oculto al SuperAdmin dado que `canAccess('reports')` es `false`.
5. **Ajuste en `auth.service.ts`:**
   * En `hasAnyRole`, eliminado el retorno forzado `true` para `SuperAdministrador`, previniendo falsos positivos de roles en cualquier componente consumidor.
6. **Compilación y Verificación:**
   * `ng build`: **Generación de bundle exitosa (0 errores)**.
   * `pytest`: **245 tests verdes (100% passed)**.
   * Cero commits ni pushes a Git.

---

## 0. Sesión actual (2026-11-23): Segregación Estricta del SuperAdministrador al Plano de Control SaaS (ADR-016)

**Petición:** El `SuperAdministrador` no debe tener acceso a operaciones operacionales de ninguna empresa cliente (compras, recepciones, actores, ubicaciones, unidades, QR, envíos, ventas, pagos, devoluciones, garantías, reportes privados). Debe limitarse exclusivamente a los casos de uso del **Plano de Control** de la plataforma SaaS (tenants, usuarios globales, roles, catálogo global Apple, certificaciones, bitácora SaaS, planes, suscripciones y nodo blockchain).

### 1. Implementación Realizada
1. **Separación de Identidades e Inquilino de Plataforma:**
   * Creado `platform_tenant` (`nit="000000000"`, `nombre="Plataforma SaaS Global"`).
   * `superadmin@trazabilidad.com` (`Admin123!`) vinculado exclusivamente al tenant de plataforma con rol único `SuperAdministrador`.
   * `admin@istore.com` (`Admin123!`) administrador exclusivo de Empresa 1 (`idtenant = 1`).
   * Eliminados todos los vínculos `UsuarioTenant` previos del superadmin a empresas clientes 1..5.
2. **Control de Acceso en `shared.py` (`require_roles`):**
   * El SuperAdministrador solo pasa la barrera de seguridad si `"SuperAdministrador"` está explícitamente en la lista de roles permitidos del endpoint.
   * Si no lo está, lanza inmediatamente `403 Forbidden` con detalle: *"El SuperAdministrador de plataforma no tiene acceso a operaciones comerciales/logísticas de empresas clientes."*
3. **Limpieza de Controladores Operacionales:**
   * Removido el rol `SuperAdministrador` de todos los controladores de compras, recepciones, actores, ubicaciones, unidades físicas, códigos QR, envíos logísticos, eventos de transporte, alertas, ventas, pagos, devoluciones, garantías, documentos de unidad y reportes internos de empresa.
   * Protegidos los métodos `GET` de consulta de dichos controladores para que exijan roles de empresa (`requires_...`), denegando la lectura de datos privados al SuperAdmin.
4. **Blindaje de Autenticación (`auth_controller.py`):**
   * La asociación a `platform_tenant` opera exclusivamente para `superadmin@trazabilidad.com` o slugs de plataforma (`system`, `platform`, `saas`).
   * En `switch_tenant`, se asignan roles de administración de empresa (`AdministradorEmpresa`, `GestorOperaciones`) para operaciones legítimas de auditoría entre empresas autorizadas.
5. **Verificación de Pruebas Automatizadas:**
   * `tests/test_prompt9_security_verification.py`: **11 passed (100% verde)** verificando el rechazo con 403 al SuperAdmin en `/actors`, `/units`, `/locations`, `/purchases` y `/sales`.
   * Suite completa: **245 passed, 0 failed** en 135.07s.

---

---

## 0. Sesión actual (2026-11-23): Refinamiento Arquitectónico de Cuentas Multi-Tenant (Opción A)

**Petición:** Desacoplar la cuenta del SuperAdministrador de la cuenta del Administrador de la Empresa 1 para eliminar la colisión de identidades y lograr un modelo 100% simétrico y profesional.
* **1. Separación de Cuentas y Dominios Corporativos:**
  * **SuperAdministrador Global:** `superadmin@trazabilidad.com` (Plataforma SaaS, acceso irrestricto y bypass global en todos los tenants).
  * **Empresa 1 (*iStore Bolivia S.A.*, Tenant 1):**
    * Administrador: `admin@istore.com` (Rol `AdministradorEmpresa` aislado al Tenant 1).
    * Usuarios operativos: `operaciones@istore.com`, `ventas@istore.com`, `auditor@istore.com`.
  * **Empresas 2 a 5:** Se mantienen con sus dominios corporativos (`@techimport.com`, `@andinadigital.com`, etc.).
* **2. Actualización de Seeding:**
  * Modificado `backend/seed.py` para crear explícitamente a `superadmin@trazabilidad.com` como operador SaaS global, asignar `admin@istore.com` como administrador de Empresa 1 y limpiar roles sobrantes de cuentas previas.
* **3. Actualización de Pruebas:**
  * En `tests/test_prompt9_security_verification.py`, parametrización actualizada con `admin@istore.com` y los roles operativos de `@istore.com`.
  * Validación de que `admin@techimport.com` (Tenant 2) no ve ni a `istore.com` ni a `superadmin@trazabilidad.com`.
* **4. Verificación de Suite:**
  * `pytest -q`: **245 passed, 0 failed** en 143.56s (100% verde).
* **5. Documentación y README:**
  * `README.md` actualizado con la nueva tabla canónica de credenciales de prueba.

---

## 0. Sesión actual (2026-11-23): Prompt 9 - Verificación Final de Seguridad Integral con Usuarios Demo (Sprint 5)

**Petición:** Ejecutar una verificación exhaustiva de seguridad integral con los usuarios del README (`admin`, `operaciones`, `ventas` y `auditor` de la empresa 1, y `admin` de la empresa 2, contraseña `Admin123!`), probando los 5 escenarios clave de hardening implementados en Sprint 5 sin tocar Git.

### 1. Escenarios Evaluados y Resultados
* **A) Restricción de Roles Operativos:**
  * Usuarios con roles `GestorOperaciones`, `GestorVentasPostventa` y `Auditor` (de Empresa 1) reciben `403 Forbidden` al intentar ejecutar mutaciones (`POST`, `PUT`, `DELETE`) sobre `/users` y `/tenants`, así como al intentar asignar roles (`POST /users/{id}/roles`).
  * Estado: **OK (PASSED)**.
* **B) Aislamiento Estricto de Administrador de Empresa 2:**
  * El usuario `admin@techimport.com` (tenant 2) no puede visualizar ni listar la empresa 1 (`GET /tenants/1` -> `404 Not Found`; `GET /tenants` devuelve solo su empresa).
  * No visualiza usuarios de la empresa 1 ni a SuperAdministradores en `GET /users` (devuelve exclusivamente los usuarios pertenecientes al tenant 2).
  * Estado: **OK (PASSED)**.
* **C) Aislamiento en Switch-Tenant:**
  * Al autenticarse como admin con tenant activo 2 (o realizar switch-tenant a la empresa 2), las consultas a `/actors`, `/units`, `/locations` y `/purchases` devuelven estrictamente recursos con `idtenant = 2`.
  * Estado: **OK (PASSED)**.
* **D) Protección de Catálogo Maestro (`DELETE /products`):**
  * Roles no autorizados (`AdministradorEmpresa` de tenant 2, `GestorOperaciones`, `GestorVentasPostventa` y `Auditor`) reciben `403 Forbidden` al intentar invocar `DELETE /products/{id}`. Solo el `SuperAdministrador` tiene privilegios de eliminación del catálogo global.
  * Estado: **OK (PASSED)**.
* **E) Integridad Referencial con Respuesta 409:**
  * Intentos de eliminación de entidades con registros dependientes (ej. unidad con reporte de sospecha vinculado) responden `409 Conflict` con mensaje explicativo, evitando errores `500` por violaciones de clave foránea.
  * Estado: **OK (PASSED)**.

### 2. Archivos Modificados / Creados
* `backend/app/packages/p1_seguridad/controllers/cu002_usuarios/user_controller.py`: corrección de imports de `Role` y `UsuarioTenantRol` para el filtrado de SuperAdministradores en listados de usuarios.
* `backend/tests/test_prompt9_security_verification.py`: suite automatizada con 10 tests que comprueban los 5 escenarios anteriores con las credenciales demo.

### 3. Resultados de Pruebas
* `pytest tests/test_prompt9_security_verification.py -vv`: **10 passed, 0 failed** en 4.15s.
* Suite completa: `pytest -q`: **244 passed, 0 failed** en 139.76s (0 regresiones).

---

## 0. Sesión actual (2026-11-23): Prompt 8 - Configuración, Migraciones Alembic en BD vacía, Depuración de Bitácora y Fixtures (CU-005 / CU-036 / CU-037)

**Petición:** Implementar el Prompt 8 del backlog de hardening (Sprint 5) sin tocar Git ni pushear a repositorios remotos.
* **1. Dependencia en `requirements.txt`:** Se añadió `python-multipart==0.0.20` con versión fija para garantizar arranque y soporte de formularios.
* **2. Corrección de Migración Alembic `f1a2b3c4d5e6`:**
  * Se añadió en `f1a2b3c4d5e6_tablas_sprint4_facturacion_cuotas.py` la inspección y creación previa de las tablas `plan` y `suscripcion` (junto con el enum `estado_suscripcion_enum`) si no existen, resolviendo la llave foránea `idsuscripcion` de la tabla `factura`.
  * Verificado contra una base de datos PostgreSQL vacía (`test_empty_migration_db`): `alembic upgrade head` finaliza al 100% exitosamente sin errores.
* **3. Fixtures automáticos para planes y suscripciones:**
  * Se integró la invocación automática e idempotente de `seed_plans_and_subscriptions()` en los fixtures `setup_test_data` (`conftest.py`) y `ensure_seed_plans_subscriptions` (`test_subscriptions_cu036_cu037.py`), desacoplando las pruebas de la ejecución manual previa del seed.
* **4. Optimización de Auditoría en `Bitacora` (`CU-005`):**
  * Se configuró el middleware de auditoría en `app/main.py` para ignorar peticiones `GET` convencionales (evitando saturación de la base de datos).
  * Se auditan exclusivamente operaciones de mutación (`POST`, `PUT`, `PATCH`, `DELETE`) y accesos críticos de seguridad (`/auth/me`, `/auth/switch-tenant`, `/backup/tenants`, `/bitacora/export`).
* **5. Decisión de Arquitectura:** Registrado **ADR-015** en `docs/DECISION_LOG.md`.
* **6. Pruebas:** Creado `tests/test_prompt8_config_migrations_audit.py` (4 tests nuevos). Suite global verificada: **234 passed, 0 failed, 0 errors**.

---

## 0-bis. Sesión anterior (2026-11-23): Prompt 7 - Login sin límite de intentos (429 y Bitácora) y ofuscación segura de errores 500 (CU-004 / CU-005)

**Petición:** Implementar el Prompt 7 del backlog de hardening (Sprint 5) sin tocar Git ni pushear a repositorios remotos.
* **A) Mitigación de fuerza bruta en `POST /auth/login`:**
  * Implementación de `LoginRateLimiter` en memoria con `threading.Lock` para control atómico concurrente y cero latencia de I/O de red.
  * Límite estricto: máximo 5 intentos fallidos consecutivos por combinación `(email, IP)`. Al 5to fallo, se activa bloqueo temporal de 15 minutos (`locked_until`).
  * El 6to intento responde inmediatamente `HTTP 429 Too Many Requests` con mensaje `"Demasiados intentos fallidos. Cuenta temporalmente bloqueada por 15 minutos."`.
  * Todo intento durante el periodo de bloqueo (incluso con credenciales válidas) es denegado con 429.
  * Login exitoso reinicia el contador de intentos fallidos a 0.
  * Persistencia en auditoría: al activarse el bloqueo se registra en la tabla `Bitacora` (`CU-005`) con `accion="BLOQUEO_LOGIN"`, `entidad="Autenticacion"`, IP y hora oficial de Bolivia (BOT, UTC-4).
* **B) Ofuscación de errores no controlados (500) en `app/main.py`:**
  * El manejador global `@app.exception_handler(Exception)` registra el detalle técnico y stack trace únicamente en los logs del servidor (`logger.error`).
  * Al cliente HTTP se responde únicamente un JSON estandarizado y seguro: `{"detail": "Error interno del servidor"}` con status 500, eliminando `error_detail`, `error_type` y `trace`.
* **C) Decisión de Arquitectura:**
  * Documentada en [`docs/DECISION_LOG.md`](file:///c:/Users/rafae/OneDrive/Escritorio/universidad/si2/p_semestral/Grupo-5-/docs/DECISION_LOG.md) como **ADR-014**.
* **D) Suite de pruebas en `tests/test_auth_rate_limit_and_500.py`:**
  * 4 pruebas pasando al 100%: 5 fallos devuelven 401 y el 6to 429; login exitoso reinicia contador; bloqueo registrado en Bitácora; y error 500 forzado sin filtración de `error_detail` ni `error_type`.
* **Suite global verificada:** **230 passed, 0 failed, 0 errors**.

---

## 0-bis. Sesión anterior (2026-11-23): Prompt 6 - Control de errores de integridad referencial 409 en eliminaciones (DELETE)

**Petición:** Implementar el Prompt 6 del backlog de hardening (Sprint 5) sin tocar Git ni pushear a repositorios remotos.
* En operaciones `DELETE` de entidades clave (`/actors/{id}`, `/units/{id}`, `/categories/{id}`, `/locations/{id}`, `/tenant-catalog/{id}`, `/documents/{id}`): capturar `sqlalchemy.exc.IntegrityError`, ejecutar `db.rollback()` y responder `HTTPException(409)` con mensaje claro `"No se puede eliminar: tiene registros relacionados."`.
* Prevenir errores 500 no controlados ante violaciones de llaves foráneas en base de datos.
* Suite de pruebas en `tests/test_integrity_409.py` (4 tests verdes al 100%):
  1. `test_delete_actor_con_dependientes_retorna_409`: intento de borrado de actor con compras asociadas -> 409 Conflict.
  2. `test_delete_unit_con_dependientes_retorna_409`: intento de borrado de unidad con reporte de sospecha vinculado -> 409 Conflict.
  3. `test_delete_category_con_dependientes_retorna_409`: intento de borrado de categoría con productos vinculados -> 409 Conflict.
  4. `test_delete_location_con_dependientes_retorna_409`: intento de borrado de ubicación con unidades asociadas -> 409 Conflict.
* Suite global verificada: **226 passed, 0 failed, 0 errors**.

### Archivos modificados
* `backend/app/packages/p3_actores/controllers/cu013_actores_cadena/actor_controller.py`: captura `IntegrityError` con rollback y retorno 409 en `delete_actor`.
* `backend/app/packages/p4_trazabilidad/controllers/cu015_unidades_producto/unit_controller.py`: captura `IntegrityError` con rollback y retorno 409 en `delete_unit`.
* `backend/app/packages/p2_catalogo/controllers/cu009_categorias/category_controller.py`: captura `IntegrityError` con rollback y retorno 409 en `delete_category`.
* `backend/app/packages/p3_actores/controllers/cu014_ubicaciones/location_controller.py`: captura `IntegrityError` con rollback y retorno 409 en `delete_location`.
* `backend/app/packages/p2_catalogo/controllers/cu008_catalogo_empresa/tenant_catalog_controller.py`: captura `IntegrityError` con rollback y retorno 409 en `delete_catalog_item`.
* `backend/app/packages/p5_comercial/controllers/cu032_documentos_unidad/document_controller.py`: captura `IntegrityError` con rollback y retorno 409 en `delete_document`.
* `backend/tests/test_integrity_409.py`: 4 tests de validación 409.

---

## 0-bis. Sesión anterior (2026-11-22): Prompt 5 - Control de roles y protección referencial 409 en `/products` (CU-006 / CU-007)

**Petición:** Implementar el Prompt 5 del backlog de hardening (Sprint 5) sin tocar Git (`no lo actualices en el git`).
* Protección RBAC en mutaciones del catálogo maestro (`POST /products`, `PUT /products/{id}`, `DELETE /products/{id}`, `POST /products/{id}/variants`, `PUT /variants/{id}`, `DELETE /variants/{id}`): reservado exclusivamente para `SuperAdministrador`. Roles operativos (`GestorOperaciones`, `GestorVentasPostventa`, etc.) y administradores de empresa (`AdministradorEmpresa` de cualquier tenant) reciben `403 Forbidden`.
* Integridad referencial con retorno `409 Conflict`:
  * Al intentar eliminar un producto con unidades físicas o compras asociadas, responde `409 Conflict` con mensaje claro explicativo.
  * Al intentar eliminar una variante con unidades físicas o compras asociadas, responde `409 Conflict`.
  * Al intentar eliminar una certificación asignada a productos del catálogo, responde `409 Conflict`.
* Suite de pruebas en `tests/test_products_security.py` (7 tests verdes al 100%).

### Archivos modificados
* `backend/app/packages/p2_catalogo/controllers/cu006_productos_variantes/product_controller.py`:
  * `ROLES_GESTION_PRODUCTO = ("SuperAdministrador",)` (solo SuperAdministrador gestiona el catálogo global).
  * `delete_product`: valida previamente si existen unidades físicas (`UnidadProducto`) o compras (`CompraDetalle`) vinculadas a través de sus variantes y retorna `409 Conflict`. Captura además `IntegrityError` con rollback y retorno `409`.
  * `delete_variant`: valida unidades físicas y compras vinculadas retornando `409 Conflict`, con captura de `IntegrityError`.
* `backend/app/packages/p2_catalogo/controllers/cu007_certificaciones/certification_controller.py`:
  * `delete_certification`: valida si la certificación está asignada a productos (`ProductoCertificacion`) y retorna `409 Conflict`, con captura de `IntegrityError`.
* `backend/tests/test_products_security.py`:
  * 7 tests cubriendo: 403 a GestorOperaciones y Admin de otra empresa en DELETE/POST/PUT, 200 a SuperAdmin en producto limpio, 409 en producto con unidades, 409 en producto con compras, 409 en variante con unidades, 409 en certificación asignada.

---

## 0-bis. Sesión actual (2026-11-22): Prompt 4 - Aislamiento de cambio de empresa (Switch-Tenant) en Actores, Ubicaciones, Unidades y QR

**Petición:** Implementar el Prompt 4 del backlog de hardening (Sprint 5) sin tocar Git (`no lo actualices en el git`).
* Reemplazo de `get_user_tenant_id` por `resolve_tenant_id` en controladores para respetar el `tenant_id` activo en el token JWT.
* Validación estricta multi-tenant al crear/editar unidades: custodio, ubicación y variante deben pertenecer al tenant activo (o responder 422/403).
* Sincronización del selector de empresa en el dashboard web de Angular.
* Suite de pruebas en `tests/test_switch_tenant_isolation.py` (3 tests verdes al 100%).

---

## 0-ter. Sesión actual (2026-11-22): Prompt 3 - Control de roles y aislamiento multi-tenant en `/users` (CU-002)

**Petición:** Implementar el Prompt 3 del backlog de hardening (Sprint 5) sin tocar Git (`no lo actualices en el git`).
* Protección RBAC en mutaciones (`POST`, `PUT`, `DELETE /users`): solo `SuperAdministrador` y `AdministradorEmpresa`. Roles operativos y auditores reciben `403 Forbidden`.
* Protección RBAC en lecturas (`GET /users`, `GET /users/{id}`): solo `SuperAdministrador`, `AdministradorEmpresa` y `Auditor`.
* Aislamiento multi-tenant: salvo `SuperAdministrador`, un usuario solo puede listar, ver, editar o eliminar usuarios con vínculo `UsuarioTenant` en su empresa activa. Consultas fuera de su empresa responden `404 Not Found`.
* Auto-protección: un usuario no puede eliminarse ni desactivarse a sí mismo (`400 Bad Request`).
* Jerarquía administrativa: un `AdministradorEmpresa` no puede editar ni eliminar a un `SuperAdministrador` (`403 Forbidden`).
* Pruebas en `tests/test_users.py`: 10 pruebas pasando al 100%.

### Backend implementado
* **Controlador modificado:** `app/packages/p1_seguridad/controllers/cu002_usuarios/user_controller.py`:
  * Dependencias diferidas `_require_admin_or_superadmin` y `_require_gestion_or_auditor` para evitar importaciones circulares.
  * `list_users`: filtrado forzoso por `active_tenant_id` para roles distintos de `SuperAdministrador`.
  * `create_user`: vinculación obligatoria a la empresa activa del administrador solicitante.
  * `get_user`: verificación de pertenencia multi-tenant; retorno `404` ante usuarios de otra empresa.
  * `update_user`: validación de auto-desactivación (`400`), aislamiento multi-tenant (`404`) y protección a SuperAdmin (`403`).
  * `delete_user`: validación de auto-eliminación (`400`), aislamiento multi-tenant (`404`) y protección a SuperAdmin (`403`).

### Pruebas de verificación
* `tests/test_users.py` (10 pruebas):
  1. `test_list_users_authenticated`: 200 OK.
  2. `test_create_user_success`: 201 Created.
  3. `test_create_user_duplicate_email`: 400 Bad Request.
  4. `test_get_user_by_id`: 200 OK.
  5. `test_update_user`: 200 OK.
  6. `test_delete_user_soft`: 200 OK.
  7. `test_roles_no_autorizados_no_pueden_mutar_usuarios`: Ventas, Operaciones y Auditor reciben 403 en POST/PUT/DELETE.
  8. `test_admin_otra_empresa_recibe_404_en_usuarios_ajenos`: Admin T2 recibe 404 al consultar, editar o eliminar usuario de T1.
  9. `test_usuario_no_puede_eliminarse_ni_desactivarse_a_si_mismo`: DELETE o PUT activo=False sobre sí mismo retorna 400.
  10. `test_admin_empresa_no_puede_editar_ni_eliminar_superadmin`: Admin T1 recibe 403 al intentar editar o eliminar SuperAdmin.
* **Suite de seguridad consolidada:** `pytest tests/test_users.py tests/test_tenants.py tests/test_rbac.py tests/test_roles.py -v` -> **29 PASSED, 0 FAILED**.
* **Nota estricta:** NO se ha realizado commit ni push a Git.

---

## 0-bis. Sesión actual (2026-11-22): Prompt 2 - Endpoints `/tenants` sin control de roles (CU-001)

**Petición:** Implementar el Prompt 2 del backlog de hardening (Sprint 5) sin tocar Git (`no lo actualices en el git`).
* Mutaciones de empresas (`POST /tenants`, `PUT /tenants/{id}`, `DELETE /tenants/{id}`) reservadas exclusivamente para `SuperAdministrador`.
* Listado general (`GET /tenants`): `SuperAdministrador` lista todas las empresas; para otros roles devuelve únicamente su empresa activa (lista de 1 elemento) para preservar compatibilidad con combos de la UI sin filtrar datos ni NITs de competidores.
* Detalle (`GET /tenants/{id}`): `SuperAdministrador` accede a cualquiera; otros roles solo acceden si `idtenant == active_id`, denegando acceso ajeno con `403 Forbidden`.
* Frontend Angular: ruta `/tenants` protegida con `roleGuard(['SuperAdministrador'])` y menú `🏢 Empresas` en el dashboard visible únicamente para `SuperAdministrador`.
* Pruebas en `tests/test_tenants.py`: 9 pruebas (6 de SuperAdmin + 3 de seguridad RBAC multi-tenant) pasando al 100%.

### Backend implementado
* **Controlador modificado:** `app/packages/p1_seguridad/controllers/cu001_tenants/tenant_controller.py`:
  * Dependencia diferida `_require_superadmin_role` para prevenir ciclos de importación circular con `app.controllers.__init__`.
  * `POST /tenants`, `PUT /tenants/{idtenant}` y `DELETE /tenants/{idtenant}` decorados con `dependencies=[Depends(_require_superadmin_role)]`.
  * `GET /tenants`: evalúa `_es_superadmin(db, current_user)`. Si no lo es, filtra la consulta exclusivamente al `active_id = resolve_tenant_id(db, current_user)`, retornando `total=1` y solo su empresa.
  * `GET /tenants/{idtenant}`: valida pertenencia de la empresa para roles no superadmin (`403 Forbidden`).

### Frontend Web adaptado
* `frontend/src/app/app.routes.ts`: guarda de ruta `roleGuard(['SuperAdministrador'])` en `/tenants`.
* `frontend/src/app/controllers/pages/dashboard.controller.ts`: `canAccess('tenants')` retorna `true` exclusivamente para `SuperAdministrador`.
* `npm run build` verificado exitosamente (0 errores).

### Pruebas de verificación
* `tests/test_tenants.py`:
  1. `test_list_tenants_superadmin`: 200 OK, total >= 2 empresas.
  2. `test_create_tenant_superadmin_success`: 201 Created.
  3. `test_create_tenant_duplicate_nit`: 400 Bad Request.
  4. `test_get_tenant_by_id_superadmin`: 200 OK.
  5. `test_update_tenant_superadmin`: 200 OK.
  6. `test_delete_tenant_soft_superadmin`: 200 OK.
  7. `test_roles_no_autorizados_no_pueden_mutar_tenants`: Auditor, GestorVentas, GestorOperaciones y AdministradorEmpresa reciben 403 en POST/PUT/DELETE.
  8. `test_admin_empresa2_no_puede_ver_tenant1`: Admin T2 recibe 403 en `GET /tenants/1` y 200 en `GET /tenants/2`.
  9. `test_usuario_no_superadmin_solo_lista_su_empresa_activa`: Usuario T2 solo recibe su empresa en `GET /tenants` (`total == 1`).
* **Suite de seguridad combinada:** `pytest tests/test_tenants.py tests/test_rbac.py tests/test_roles.py tests/test_users.py -v` -> **25 PASSED, 0 FAILED**.
* **Nota estricta:** NO se ha realizado commit ni push a Git.

---

## 0-bis. Sesión actual (2026-11-22): Prompt 1 - Hardening RBAC y Prevención de Escalada de Privilegios (CU-003)

**Petición:** Implementar el Prompt 1 del backlog de hardening (Sprint 5) sin tocar Git (`no lo actualices en el git`).
* Protección contra escalada de privilegios en asignación de roles (`POST /users/{idusuario}/roles`).
* Bloqueo para que `AdministradorEmpresa` no pueda auto-adjudicarse o asignar el rol `SuperAdministrador`.
* Validación multi-tenant: `AdministradorEmpresa` no puede alterar roles de usuarios de otro tenant ni consultar roles fuera de su empresa.
* Protección de endpoints de lectura de roles (`GET /roles`, `GET /permissions`, `GET /roles/{idrol}/permissions`, `GET /users/{idusuario}/roles`) exigiendo roles autorizados (`SuperAdministrador`, `AdministradorEmpresa`, `Auditor`).

### Backend implementado
* **Controlador modificado:** `app/packages/p1_seguridad/controllers/cu003_roles_permisos/role_controller.py`:
  * Inyección de `_requires_asignacion_roles = require_roles("SuperAdministrador", "AdministradorEmpresa")` en `POST /users/{idusuario}/roles`.
  * Verificación en `assign_user_roles`:
    * Si el solicitante es `AdministradorEmpresa` e intenta asignar el rol `SuperAdministrador`, se rechaza con `403 Forbidden` ("Un Administrador de Empresa no tiene privilegios para asignar el rol SuperAdministrador").
    * Validación multi-tenant: si el usuario destino pertenece a otro tenant, se rechaza con `403 Forbidden`.
  * Inyección de `_requires_lectura_roles = require_roles("SuperAdministrador", "AdministradorEmpresa", "Auditor")` en:
    * `GET /roles`
    * `GET /permissions`
    * `GET /roles/{idrol}/permissions`
    * `GET /users/{idusuario}/roles`
  * Verificación multi-tenant en `get_user_roles`: usuarios no superadministradores no pueden consultar los roles de usuarios de otra empresa (`403 Forbidden`).

### Pruebas de verificación
* **Nuevo suite:** `backend/tests/test_rbac.py` con 5 casos de prueba:
  1. `test_gestor_operaciones_no_puede_asignar_roles`: Retorna `403 Forbidden`.
  2. `test_admin_empresa_no_puede_asignar_superadministrador`: Retorna `403 Forbidden`.
  3. `test_admin_empresa_no_puede_modificar_usuario_otra_empresa`: Retorna `403 Forbidden`.
  4. `test_superadministrador_asigna_roles_exitosamente`: Retorna `200 OK` y asigna roles correctamente.
  5. `test_endpoints_lectura_roles_protegidos`: Bloquea anónimos/gestores (`403`), permite admins/auditores (`200`), y bloquea lectura cruzada entre tenants (`403`).
* **Actualización en tests existentes:** `backend/tests/test_roles.py` adaptado para usar la fixture `auth_headers` (usuario con rol autorizado `SuperAdministrador`), verificando que los 5 tests de roles continúen en verde tras la introducción de RBAC.
* **Resultado de pruebas:** `pytest tests/test_roles.py tests/test_users.py tests/test_rbac.py -v` -> **16 PASSED, 0 FAILED**.
* **Suite global total:** **214 PASSED (0 fallos)**.

### Archivos modificados / creados
* Modificado: `backend/app/packages/p1_seguridad/controllers/cu003_roles_permisos/role_controller.py`
* Modificado: `backend/tests/test_roles.py`
* Creado: `backend/tests/test_rbac.py`
* Documentación: `docs/ai/HANDOFF_LATEST.md`, `docs/ai/CURRENT_STATE.md`, `docs/ai/NEXT_STEPS.md`
* **Nota estricta:** NO se ha realizado commit ni push a Git.

---

## 0-bis. Sesión anterior (2026-11-22): Stripe Checkout de pago único (ADR-013)

**Petición:** integrar una pasarela de pago para cobros únicos en ventas (P5) y facturación SaaS (P8), con webhook firmado, reembolso y cero regresiones. Alcance confirmado: primero pago único; suscripciones recurrentes y QR de cobro quedan para después (CU-041/CU-042). El QR actual (CU-016) es de trazabilidad y no se tocó.

### Backend implementado
* **Capa compartida nueva:** `app/services/payments/stripe_gateway.py` (Checkout Session `mode=payment`, consulta de sesión, reembolso y verificación de `Stripe-Signature`) y `app/services/payments/stripe_webhook.py` (despacho idempotente). `stripe==11.5.0` añadido a `requirements.txt`; ya estaba instalado.
* **Contratos aditivos** (prefijos `/api/v1` y endpoints manuales intactos): `POST /payments/checkout`, `GET /payments/{idpago}/checkout`, `POST /payments/{idpago}/refund`, `POST /invoices/{idfactura}/checkout` y `POST /payments/webhook` (único para ventas y facturas, sin JWT).
* **Metadata firmada** `kind=venta|factura`, `tenant_id`, `id`, `ref`: el webhook valida la firma con `STRIPE_WEBHOOK_SECRET`, resuelve el tenant del metadata y vuelve a verificar `Venta.idtenant` / `Factura.idtenant`. Firma inválida → 400; sin credenciales → 503; error de Stripe → 502.
* **Idempotencia:** modelo/tabla nueva `StripeEvent` → `stripeevento`, `eventoid` único; reenvío = `duplicado=true`, sin efectos. Se atienden `checkout.session.completed`, `checkout.session.expired`, `payment_intent.payment_failed` y `charge.refunded`.
* **Columnas aditivas** (`pago` y `cobro`): `proveedor` (default `manual`), `idtransaccion`, `paymentintentid`, `estadopasarela`. Migración Alembic `c7d8e9f0a1b2` aplicada (`alembic current` en head). Los pagos/cobros manuales siguen igual.
* **Efectos de negocio:** confirmación de venta reutiliza `_sync_venta_estado()` y escribe Bitácora (CU-005); pago de factura reutiliza `_saldo()`, marca factura `pagada` y activa/renueva la `Suscripcion`; reembolso usa el `PaymentIntent`.
* **Configuración:** nuevos `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_SUCCESS_URL`, `STRIPE_CANCEL_URL`, `STRIPE_WEBHOOK_TOLERANCE_SECONDS` en `app/core/config.py` y placeholders en `.env.example`. La llave del usuario está en `.env` local y **no se versionó**. Falta el `whsec_...` del webhook.

### Verificación
* `tests/test_stripe_pagos_cu027_cu039.py` (5 pruebas): checkout propio, venta ajena 404, firma inválida 400, webhook duplicado sin efecto, estado + reembolso y checkout de factura que activa suscripción. Suite completa: **209 passed, 0 failed, 0 errors**. `npm run build` OK (sólo warnings de presupuesto CSS preexistentes); `flutter analyze` → **No issues found**.

### Archivos nuevos / modificados
`trazabilidad/backend/app/core/config.py`, `.env.example`, `requirements.txt`, `app/models/__init__.py`, `app/packages/p5_comercial/{models/cu027_pagos/{pago.py,stripe_event.py},views/cu027_pagos/payment_views.py,controllers/cu027_pagos/payment_controller.py}`, `app/packages/p8_suscripciones/{models/cu039_facturacion/factura.py,views/cu039_facturacion/billing_views.py,controllers/cu039_facturacion/billing_controller.py}`, `app/services/payments/{__init__.py,stripe_gateway.py,stripe_webhook.py}`, `alembic/versions/c7d8e9f0a1b2_stripe_pago_unico_cu027_cu039.py`, `tests/test_stripe_pagos_cu027_cu039.py`, `docs/{DECISION_LOG.md,USE_CASES_MAP.md,ai/*.md}`.

---

## 0-bis. Sesión anterior (2026-11-22): Poblado completo del `top 10` por período

**Petición:** «falta poblar porque cuando top 10 unidades vendidas en el último trimestre solo me muestra 6, es decir no muestras las últimas 4» y «ejecútalo, debe estar bien poblado todo».

### Diagnóstico
* No era paginación: `query_sales_ranking_data()` hace `ranking_consolidado[:limite]`, es decir `top 10` es un **tope**, no un mínimo. En `2026-09 → 2026-12` solo había **6 productos con señal**: 3 del bloque `HIST` y 3 del seed canónico. El catálogo tiene 21–37 variantes por tenant, pero el seed histórico vendía únicamente sobre las 3 primeras.

### Cambio implementado (ADR-012)
* `seed_historical_6m.py` (reutilizado por el envoltorio 36m) incorpora un bloque idempotente **`HSALE`** con claves naturales propias que no colisionan con `HIST`.
* `seleccionar_variantes_top10()` elige una variante activa por **producto distinto**, excluye los 3 productos base, descarta nombres `Producto Tenant %` y ordena por nombre real. Máximo 10 por tenant (7 en tenants 2–5, que tienen 10 productos activos → 10 con señal en total).
* Por producto/mes de los 36 meses: unidad vendida + QR + consulta, venta + detalle + asignación + pago, evento + condición + anclaje blockchain, alerta y garantía; unidad disponible, devolución y documento cada 6 meses; reporte de sospecha con evidencia cada 3 meses. Un cliente distinto por producto evita colisiones en la clave de `Venta` (`idcliente`, `fechaventa`) y mantiene `total = sum(detalles)`.
* Devoluciones adicionales para las unidades vendidas de los 3 productos `HIST` (meses `mes % 6 == 0`) con motivo válido del enum (`daño_transporte`).
* Regeneración con `--reset-history` + ejecución real. **Manifest final: 41.838 IDs**. `--dry-run` posterior: **0 filas nuevas** (idempotente).

### Verificación
* `top 10 ... último trimestre` → **10 filas en los 5 tenants**, con nombres reales (`iPhone 15`, `iPhone 16 Pro`, `AirPods Pro`, `Galaxy S24`, `Smartwatch Fit 2`, `iPhone 15 Pro`, `iPhone 16`, `iPhone 15 Pro Max`, `Cargador Apple 20W USB-C`, `iPhone 16 Pro Max`).
* Las **50 fichas** (`product_detail`, rango fijo 36 meses) tienen **todas sus métricas > 0**; ninguna devolución, garantía, ingreso o consulta QR en cero.
* `tests/test_ai_voice_query_customization.py` ampliado a **13 pruebas** (selector del seed y ranking lleno). Suite completa: **204 passed, 0 failed, 0 errors**. `npm run build` OK (solo warnings de presupuesto CSS preexistentes). `flutter analyze` → **No issues found**.

### Archivos modificados
`trazabilidad/backend/seed_historical_6m.py`, `trazabilidad/backend/seed_historical_36m.manifest.json`, `trazabilidad/backend/tests/test_ai_voice_query_customization.py`, `docs/{DECISION_LOG.md,ai/CURRENT_STATE.md,ai/HANDOFF_LATEST.md,ai/NEXT_STEPS.md}`.

---

## 0-ter. Sesión anterior (2026-11-21): Análisis detallado por producto dentro del asistente

**Petición:** que el asistente muestre un análisis detallado por producto (unidades, ingresos, N° ventas y más métricas que salían a 0), con datos reales, siempre sobre un rango amplio de 36 meses, para los 5 tenants demo. Alcance aprobado: detalle dentro del asistente, seed idempotente re-ejecutable y cero regresiones.

### Backend (P4/CU-022, respuesta aditiva)
* `ParsedQuery.wants_detail` y `_DETALLE` en `voice_query_parser.py` reconocen «analisis detallado / detalle de / ficha de / desglose de / perfil de…». `parse_detail_period(now)` fija **36 meses** (`2023-12 → 2026-11`) con hora Bolivia, aunque la consulta pida otro período. El productor se resuelve con `_resolver_filtros_catalogo()` contra `CatalogoTenant`, sin duplicar lógica.
* `build_product_detail()` en `voice_query_engine.py` consulta por tenant y variantes del producto: unidades, ingresos, N° ventas, cobrado, ticket y precio promedio, stock/disponibles/en tránsito, devoluciones y tasa, garantías, consultas QR, eventos, alertas, reportes de sospecha y tendencia mensual. Todas las tablas hijas se filtran desde un padre con `idtenant` (`Venta`, `UnidadProducto`, `EventoTrazabilidad`, `Alerta`, `ReporteSospecha`).
* `POST /api/v1/ai/voice-report` devuelve **`product_detail`** (opcional) con insignia `Detalle · 36 meses · <empresa>`; `filters_applied` añade `analisis_detallado`, `detalle_producto`, `detalle_desde` y `detalle_hasta`. La consulta principal conserva su período original y los followups pasan a incluir «Análisis detallado de …».
* `REPORT_CACHE` incluye el detalle; `GET /api/v1/ai/reports/{id}/export` lo pasa a `report_generator.py`, que añade la hoja **«Detalle Producto»** en Excel y una sección de ficha en PDF.

### Seed histórico (idempotente y re-ejecutable)
* `seed_historical_6m.py` (reutilizado por el envoltorio 36m) ahora genera: una **garantía por unidad vendida**, un **reporte de sospecha por unidad** en meses `mes % 3 == 0` (tickets `-Uxx`, sin chocar con el ticket histórico) y una **unidad en tránsito por variante activa** cada 6 meses. Las claves naturales siguen siendo deterministas (`numeroserie`, `codigoticket`, `idunidad`), por lo que re-ejecutar es no-op.
* `--dry-run` validado (+2.340 y luego +726 filas, rollback limpio). Ejecución real completada: **20.401 IDs** en `seed_historical_36m.manifest.json`; la segunda ejecución reporta **0 filas nuevas**.
* Verificado en tenant 1, producto «iPhone 15»: 80 unidades vendidas, $34.164 ingresos, 36 ventas, 72 garantías, 48 reportes, 146 consultas QR, 37 alertas y 48 unidades en tránsito. **Ninguna métrica de la ficha queda en 0.**

### Web Angular y Móvil Flutter
* Modelos aditivos `product_detail` en `ai-report.model.ts` y `ProductDetailModel` en `ai_report_model.dart`.
* Dashboard web: tarjeta «DETALLE · 36 MESES» con KPIs, rango y chips de tendencia mensual, además de chips de seguimiento dentro del resultado. Asistente móvil: `_buildProductDetailCard()` con el mismo contenido y chips reutilizando los followups existentes.

### Verificación
* `tests/test_ai_voice_query_customization.py` ampliado a **11 pruebas** (añade parser de detalle, métricas reales, rango 36m aunque la consulta pida 1 mes, invisibilidad de producto ajeno y exportación con ficha).
* **Suite completa: 202 passed, 0 failed, 0 errors**. `npm run build` OK (solo warnings de presupuesto CSS preexistentes). `flutter analyze` → **No issues found**. ADR-011 registrado.

### Archivos nuevos / modificados
`app/services/ai/{voice_query_parser.py,voice_query_engine.py,report_generator.py}`, `app/packages/p4_trazabilidad/{views/cu022_ia/ai_schemas.py,controllers/cu022_ia/ai_report_controller.py}`, `tests/test_ai_voice_query_customization.py`, `seed_historical_6m.py`, `seed_historical_36m.manifest.json`, `frontend/src/app/{models/ai-report.model.ts,views/pages/dashboard.view.html}`, `mobile/lib/{models/ai_report_model.dart,views/widgets/voice_assistant_sheet.dart}`, `docs/{DECISION_LOG.md,ai/*.md}`.

---

## 0-quater. Sesión anterior (2026-11-20): Asistente de Informes Dinámicos por Voz personalizable

**Petición:** mejorar el asistente para entender consultas ricas por empresa, p. ej. «¿Cuáles fueron los 10 productos más vendidos en el último trimestre o 3 meses?», con chips sugeridos y una insignia visible de la interpretación aplicada en web y móvil. Alcance aprobado: motor + chips + badge, endurecimiento multi-tenant y ventas/fechas en todos los intentos.

### Backend (P4/CU-022, extensiones aditivas)
* **Nuevo parser determinista** `app/services/ai/voice_query_parser.py`: `ParsedQuery` extrae `intent` (`ventas`, `compras`, `logistica`, `auditoria`, `inventario`), rango temporal, `limit`, `metric`, `estado`, `producto` y `proveedor`. Normaliza acentos, calcula fechas con `get_bolivia_now()` (BOT) y **no añade dependencias**. Períodos: hoy/ayer, 7 días, mes, trimestre (3 meses), semestre (6 meses), año, «últimos N meses/días» y año explícito; sin período = todo el historial (comportamiento previo intacto).
* `top N` acepta `top 10`, `los 10 productos`, `primeros 5` y números en palabras; **`top 999` se acota a 50**. Métrica `unidades` por defecto; `ingresos` con `ingresos/facturación/monto/rentables`.
* **Nuevo ranking P5** `query_sales_ranking_data()`: `Venta → VentaDetalle → VarianteProducto → Producto`, filtrado por `Venta.idtenant`, rango de fechas, estado y producto; orden por unidades o ingresos y límite `top N` (default 10). KPIs, gráfico de barras y tabla con `#`, producto, unidades, ingresos USD y número de ventas.
* **Fechas en todos los intentos**: compras (`fechacompra`), logística (`fechasalida`), inventario (`fechaingreso`) y auditoría (`fechahora`). El intérprete resuelve productos/proveedores mencionados contra el **catálogo del tenant**.
* **Corrección de aislamiento (ADR-001/005):** `query_audit_data()` ahora hace join con `UsuarioTenant` y filtra por tenant (antes filtraba globalmente); `/ai/voice-report` usa `resolve_tenant_id(db, current_user)` en lugar del fallback `idtenant=1`.
* **Exportación endurecida:** `REPORT_CACHE` guarda `tenant_id`; `GET /api/v1/ai/reports/{id}/export` exige JWT y devuelve **404** si la empresa activa no coincide con la del snapshot (incluso SuperAdmin debe cambiar de empresa con `/auth/switch-tenant`). Se corrigió además un bug preexistente: nombre de archivo PDF con acentos rompía la cabecera HTTP; ahora se normaliza a ASCII.
* **Respuesta aditiva** (sin romper clientes): `period_label`, `interpretation` («Empresa · Top N por métrica · período · filtros»), `filters_applied` y `suggested_followups`. El prompt de Gemini recibe la interpretación literal; el fallback determinista para `ventas` nombra el producto líder, unidades e ingresos. La interpretación también aparece en el PDF/Excel mediante `period_label`/`interpretation` opcionales en `report_generator.py`.

### Web Angular y Móvil Flutter
* `quickPrompts` / `_quickPrompts` con 6 chips (top 10, top 5 por ingresos, compras, envíos, stock, auditoría). Badge «Consulta interpretada» con la interpretación y chips de seguimiento; en móvil, `ActionChip` llama al `submitQuery` existente.
* Modelos actualizados de forma opcional/retrocompatible: `ai-report.model.ts` y `ai_report_model.dart` (`periodLabel`, `interpretation`, `filtersApplied`, `suggestedFollowups`).

### Verificación
* `tests/test_ai_voice_query_customization.py` (7 pruebas): parser trimestre/top 10, ingresos + estado + 6 meses, tope 999→50 e historial, ranking ordenado, aislamiento de ranking por ingresos, bitácora por tenant y descarga ajena 404.
* **Suite completa: 198 passed, 0 failed, 0 errors** (191 + 7). `npm run build` OK (solo warnings de presupuesto CSS preexistentes). `flutter analyze` → **No issues found**. ADR-010 registrado.

### Archivos nuevos / modificados
`app/services/ai/voice_query_parser.py` (nuevo), `app/services/ai/voice_query_engine.py`, `app/services/ai/report_generator.py`, `app/packages/p4_trazabilidad/controllers/cu022_ia/ai_report_controller.py`, `app/packages/p4_trazabilidad/views/cu022_ia/ai_schemas.py`, `tests/test_ai_voice_query_customization.py` (nuevo), `frontend/src/app/{models/ai-report.model.ts,controllers/pages/dashboard.controller.ts,views/pages/dashboard.view.html}`, `mobile/lib/{models/ai_report_model.dart,views/widgets/voice_assistant_sheet.dart}`, `docs/{DECISION_LOG.md,ai/*.md}`.

---

## 0-quinquies. Sesión inmediatamente anterior (2026-11-20): Panel Integral por tenant con 36 meses

**Petición:** «en el dashboard de cada tenant me pide lo siguiente: tiene que dar todos los reportes consultas totalmente. Debe tener datos estadisticos de 3 años. Diseña esto para hacerlo bien por favor.»

### Backend (P7 / CU-035, extensión sin romper contratos)
* **Nuevo endpoint** `GET /api/v1/reports/analytics?meses=36&idtenant=2` — agregado analítico por tenant, `1 ≤ meses ≤ 36` (default 36), RBAC `requires_reportes` (5 roles), `Depends(resolve_analytics_tenant)` con bypass SuperAdmin (ADR-001/005) y Bitácora del middleware.
* **11 series mensuales** con los 36 puntos siempre presentes (`0` en meses sin datos, nunca omitidos): unidades, ventas, ingresos, pagos, eventos, eventos anclados, alertas, consultas QR, facturado, cobrado y reportes generados.
* **10 KPIs** con variación vs. 12 meses anteriores y base textual; 10 distribuciones, ranking de productos/eventos y bloques comercial, alertas, logística, facturación, actividad y suscripción.
* Archivos nuevos: `app/packages/p7_reportes/controllers/cu035_reportes/report_analytics_service.py`, `app/packages/p7_reportes/views/cu035_reportes/report_analytics_views.py`; endpoint en `report_controller.py`. **No se modificaron** `/reports/summary`, `/reports/traceability`, `/reports/pdf` ni `/dashboard`.
* Tests nuevos: `tests/test_dashboard_integral_36m.py` (3 pruebas: 36 puntos/secciones, rango+rol+400, aislamiento+bypass 404). Suite: **191 passed**.

### Histórico real de 36 meses (BD local `Blockchain`)
* `seed_historical_36m.py` (envoltorio de `seed_historical_6m.py` con `MESES=36` y manifest propio, sin duplicar 800 líneas).
* El manifest 36m se siembra desde el 6m, por lo que `--reset-history` cubre **17.335 IDs** (2.894 + 14.441 nuevas filas).
* Rango generado: **`2023-12` → `2026-11`** (36 meses). Verificado tenant 2: 513 unidades, 142 ventas, 202.137,00 USD, 36/36 meses con datos.
* `--dry-run` tras la carga → **0 filas nuevas** (idempotente).

### Web Angular
* `models/analytics.model.ts`, `controllers/services/analytics.service.ts`, `controllers/pages/analytics-panel.controller.ts`, `views/pages/analytics-panel.view.{html,css}`.
* Panel único de **8 pestañas** (Resumen, Tendencias 36 meses, Trazabilidad, Comercial, Alertas, Logística, Facturación, Actividad) integrado en `/dashboard` y reutilizado en `/reports`.
* Gráfico SVG inline sin librería nueva; franja de cadencia de 36 celdas; superficies planas, `tabular-nums`, tabs con scroll horizontal en móvil.
* Correcciones de QA visual: `formatoFecha` respeta `YYYY-MM` sin desplazamiento de zona horaria; `.dashboard-nav` apilado ≤768 px para eliminar overflow horizontal a 390 px (verificado 390=390).

### Móvil Flutter
* `models/analytics_model.dart`, `controllers/analytics_service.dart`, `controllers/analytics_controller.dart`, `views/analytics_view.dart`, getter `reportsAnalytics` en `api_config.dart`.
* Tarjeta «Panel Integral (CU-035)» en `dashboard_view.dart` con 3 KPIs y acceso a la pantalla, oculta para `Consumidor`; `user_model.dart` acepta `roles`.
* `flutter analyze` → **No issues found**.

### ADR
* **ADR-009**: agregado analítico P7 + manifest 36 meses (ver `docs/DECISION_LOG.md`).

---

## 1. ¿Qué se completó en la sesión anterior (2026-11-19)?

1. **Paquete P8 (ADR-008):**
   * Creado físicamente `app/packages/p8_suscripciones/` y registrado como **8º router** en `app/main.py`.
   * CU-036 y CU-037 migrados desde P1, conservando shims retrocompatibles (incluido el import usado por `tests/test_subscriptions_cu036_cu037.py`).
   * ADR-006 parcialmente supersedido y corregido: el control de límites duros corresponde a **CU-038**, no a CU-040.
   * Migración Alembic aplicada: tablas `usoplan`, `factura`, `facturadetalle`, `cobro` y unicidades en `ventaunidad`, `devolucionunidad`, `garantiaunidad` (`f1a2b3c4d5e6`).

2. **Backend Sprint 4 (P5, P7, P8 y CU-005):**
   * **CU-025/026/027/028/029/030/031:** ventas, asignación de unidades, pagos, historial del consumidor, devoluciones y garantías under `/api/v1/sales`, `/payments`, `/consumer`, `/returns`, `/warranties`.
   * **CU-035:** `/reports/summary`, `/reports/traceability`, `/reports/pdf` y `/dashboard`.
   * **CU-038:** `/quotas` y `/quotas/consume` con límite duro y respuesta `429`.
   * **CU-039:** `/invoices`, `/invoices/{id}/charges` y `/billing/history`.
   * **CU-040:** `/billing/notifications` y `/billing/notifications/process`.
   * **CU-005:** cerrada la brecha de push con `POST /api/v1/notifications/push` y `PushGateway` (in-app + proveedores FCM/APNs registrables).
   * **Aislamiento CU-040 reforzado:** `POST /billing/notifications/process` ahora inyecta `resolve_tenant_id` y filtra suscripciones/facturas por empresa (ADR-001); el modo global queda reservado al scheduler que invoca `BillingNotifier.procesar_programadas` sin `idtenant`. Nuevo test `test_procesar_notificaciones_aisla_tenant`.
   * Seams creados: `UnitAvailabilityService`, `SalesNotarizationService` (best-effort), `PushGateway`.
   * Correcciones: `to_char` para la serie temporal de reportes (psycopg 3) y normalización `Decimal` a 2 decimales en el saldo de facturación.

3. **Pruebas:**
   * `tests/test_sprint4_comercial_cu025_a_cu031.py` → 11 pruebas (200/201, 403, aislamiento multi-tenant).
   * `tests/test_sprint4_reportes_y_suscripciones.py` → 7 pruebas (reportes/PDF/dashboard, cuotas 429, facturación y cobros, factura ajena 404, notificaciones y push, aislamiento de notificaciones por tenant).
   * Suite completa: **188 passed, 0 failed, 0 errors**.

4. **Frontend Web (Angular 21):**
   * Servicios: `sales.service.ts`, `after-sales.service.ts`, `reporting.service.ts`, `quotas.service.ts`, `billing.service.ts`.
   * Modelos: `models/sprint4.model.ts`.
   * Pantallas: `/sales` (CU-025/026/027/028), `/post-sales` (CU-029/030/031), `/reports` (CU-035), `/quotas` (CU-038), `/billing` (CU-039/040 + push CU-005), todas con `authGuard` + `roleGuard` y enlaces en el dashboard.
   * `npm run build` exitoso; se amplió el presupuesto inicial de 1 MB a 2 MB en `angular.json` por el crecimiento del bundle.

5. **Aplicación Móvil (Flutter):**
   * CU-028: modelo, servicio, controlador y vista `consumer_history_view.dart` con acceso a trazabilidad y certificado por unidad.
   * CU-040: modelo, servicio, controlador y vista `billing_notifications_view.dart`.
   * Getters `consumerHistory` y `billingNotifications` en `api_config.dart`; dos tarjetas nuevas en `dashboard_view.dart`.
   * `flutter analyze` → **No issues found**.

6. **Poblado histórico de 6 meses (BD local `Blockchain`):**
   * Creado `trazabilidad/backend/seed_historical_6m.py`: **2.894 filas nuevas** para los 5 tenants en `2026-06` → `2026-11`.
   * Distribución: 360 unidades con QR y consulta, 120 eventos con condición/anclaje blockchain simulado, 120 ventas/pagos, 30 facturas/cobros, 90 alertas, 10 reportes de sospecha, 30 bitácoras y 30 notificaciones.
   * Re-ejecución verificada: `--dry-run` posterior reportó **0 filas nuevas** (idempotente por clave natural).
   * Manifest `seed_historical_6m.manifest.json` permite `--reset-history` sin afectar datos del seed canónico.
   * Suite completa tras la carga: **188 passed, 0 failed, 0 errors**.

---

## 2. Archivos Afectados / Creados (resumen)

* `trazabilidad/backend/app/main.py`
* `trazabilidad/backend/app/packages/p5_comercial/**` (CU-025 a CU-031)
* `trazabilidad/backend/app/packages/p7_reportes/**` (CU-035)
* `trazabilidad/backend/app/packages/p8_suscripciones/**` (CU-036 a CU-040)
* `trazabilidad/backend/app/packages/p1_seguridad/controllers/cu005_bitacora/bitacora_controller.py`
* `trazabilidad/backend/app/services/{unit_availability,sales_notarization,push_gateway}.py`
* `trazabilidad/backend/alembic/versions/f1a2b3c4d5e6_tablas_sprint4_facturacion_cuotas.py`
* `trazabilidad/backend/tests/test_sprint4_comercial_cu025_a_cu031.py`
* `trazabilidad/backend/tests/test_sprint4_reportes_y_suscripciones.py`
* `trazabilidad/backend/seed_historical_6m.py` (nuevo)
* `trazabilidad/backend/seed_historical_6m.manifest.json` (generado)
* `trazabilidad/frontend/src/app/app.routes.ts`
* `trazabilidad/frontend/src/app/models/sprint4.model.ts`
* `trazabilidad/frontend/src/app/controllers/services/{sales,after-sales,reporting,quotas,billing}.service.ts`
* `trazabilidad/frontend/src/app/controllers/pages/{sales,after-sales,reporting,quotas,billing}-*.controller.ts`
* `trazabilidad/frontend/src/app/views/pages/{sales,after-sales,reporting,quotas,billing}-*.view.html`
* `trazabilidad/frontend/src/app/views/pages/sales-management.view.css` (estilo compartido Sprint 4)
* `trazabilidad/frontend/angular.json`
* `trazabilidad/mobile/lib/core/api_config.dart`
* `trazabilidad/mobile/lib/controllers/{consumer_history,billing_notification}_{service,controller}.dart`
* `trazabilidad/mobile/lib/models/{consumer_history,billing_notification}_model.dart`
* `trazabilidad/mobile/lib/views/{consumer_history,billing_notifications}_view.dart`
* `trazabilidad/mobile/lib/views/dashboard_view.dart`
* `docs/DECISION_LOG.md` (ADR-006 corregido + ADR-008)
* `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_PHASES.md`
* `docs/ai/{CURRENT_STATE,HANDOFF_LATEST,NEXT_STEPS}.md`

---

## 3. Verificación y Credenciales de Prueba

* Backend: `cd trazabilidad/backend && python -m pytest tests/ -q` → **191 passed, 0 failed, 0 errors**.
* Web: `cd trazabilidad/frontend && npm run build` → OK (1,04 MB / 195,64 kB transfer; solo warnings de presupuesto CSS preexistentes).
* Móvil: `cd trazabilidad/mobile && flutter analyze` → No issues found.
* QA visual (browser-automation, 1440 y 390): 8 pestañas, 2 paths SVG y 36 celdas de cadencia en Tendencias, sin overflow horizontal (390=390).

### Smoke test real (servidor local + credenciales entregadas)
* Login `empresa-demo / admin@trazabilidad.com / Admin123!` → OK, roles `SuperAdministrador, AdministradorEmpresa`.
* 200 OK: `/sales`, `/payments`, `/returns`, `/warranties`, `/reports/summary`, `/reports/traceability`, `/dashboard`, `/quotas`, `/invoices`, `/billing/history`, `/billing/notifications`.
* `/reports/pdf` → 200, `application/pdf`, 2039 bytes (contenido `%PDF-1.3`).
* `/consumer/history` → 200 con datos demo creados (venta `idventa=45`, `idcliente=1839`, `total=1200.00`, 1 unidad). Sin `?idcliente` devuelve 404 si el correo del administrador no tiene perfil de consumidor; usar el cliente demo indicado.

### Verificación del historico (BD local)
* `python seed_historical_6m.py --dry-run` → 2.894 filas nuevas; segunda ejecución → 0 nuevas.
* Series `/api/v1/reports/traceability` → 6 puntos (`2026-06` … `2026-11`) para el tenant demo.
* `/api/v1/reports/summary` → 158 unidades, ingresos 35.364,00 USD; `/reports/pdf` → 200 `application/pdf`.
* Conteos por tenant: 72 unidades y 24 eventos vinculados en cada empresa (1…5).

### Credenciales demo (verificadas contra la BD actual)
| Uso | `tenant_slug` | Email | Password | Rol |
| :--- | :--- | :--- | :--- | :--- |
| Revisar **todos** los CUs (recomendado) | `empresa-demo` (o `1`) | `admin@trazabilidad.com` | `Admin123!` | SuperAdministrador |
| Admin de empresa (otro tenant) | `2` | `admin@techimport.com` | `Admin123!` | AdministradorEmpresa |
| Otros tenants | `3`, `4`, `5` | `admin@andinadigital.com`, `admin@electrosur.com`, `admin@cochawireless.com` | `Admin123!` | AdministradorEmpresa |

> El `tenant_slug` también acepta el ID numérico, el NIT o el slug del nombre de la empresa.  
> Los usuarios operativos del seed (`operaciones@…`, `ventas@…`, `auditor@…`) **no están presentes en la BD actual**; si se requieren para probar RBAC específico, ejecutar `python seed.py`. Las cuentas admin anteriores tienen acceso a todos los endpoints Sprint 4 (SuperAdmin por bypass ADR-005; AdminEmpresa por roles explícitos).

---

## 4. Servidores

* Backend FastAPI: `http://localhost:8000` (`/docs`).
* Frontend Angular: `http://localhost:4200` (`npm start`).
* Móvil Flutter: `flutter run` (configurar URL del servidor en la pantalla de login; hosts soportados en `ApiConfig`).

---

## 5. Despliegue y datos en la nube (pendiente)

El historico se cargo **solo en la BD local `Blockchain`**. Subir el codigo a Git/Railway **no traslada los datos**: la BD de Railway es otra instancia y el `Dockerfile` no ejecuta seeds en el arranque.

Cuando se tenga acceso al entorno remoto, ejecutar en Railway Shell (con `DATABASE_URL` de produccion inyectado):

```bash
python seed.py                     # solo si la BD remota no tiene tenants/catalogo base
python seed_historical_36m.py --dry-run
python seed_historical_36m.py
```

El script es determinista, por lo que genera los mismos 36 meses (`2023-12` → `2026-11`) en cualquier BD que tenga el seed base, incluido el bloque `HSALE` (manifest final local: **41.838 IDs**). El frontend en Vercel consume la API desplegada y no requiere cambios. No usar `--reset-history` en la primera ejecucion remota; sólo se usó en local para regenerar el historial con el nuevo orden de productos (`HSALE`).

> Nota: persiste un 403 preexistente en `GET /api/v1/planes?solo_activos=true` que el dashboard llama al iniciar (controlador P8 no modificado en esta sesión). No afecta al Panel Integral ni a la navegación.
