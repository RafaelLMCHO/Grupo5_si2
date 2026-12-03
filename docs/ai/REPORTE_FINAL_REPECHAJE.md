# Reporte final del repechaje (CU-041 a CU-044)

> **Fecha:** 2026-12-03 · **Rama:** `repechaje-cus` · **Commit verificado:** `70e0231` (más el commit de este reporte)

## 1. Resultados de verificación

| Verificación | Resultado |
| :- | :- |
| Sincronía | `repechaje-cus` contiene P01–P13. `origin/Rafael` no tiene commits que `repechaje-cus` no incluya (0 atrás, 13 adelante). Sin cambios sin commitear salvo los archivos locales que no se versionan. |
| Base limpia (`blackclean`, vacía) | `alembic upgrade head` sin errores, un solo head (`e2f3a4b5c6d7`), `seed.py` correcto y suite completa **379 passed** sin crear tablas a mano. La base temporal se eliminó. |
| Suite sobre `blacktest` | **379 passed, 0 fallos, 0 errores**. Línea base inicial ≥ 280. |
| Pruebas anteriores | `git diff origin/Rafael -- trazabilidad/backend/tests`: sin tests eliminados ni `skip`/`xfail` nuevos. |
| Migraciones | `alembic heads` = 1; `downgrade -1` y `upgrade head` de `e2f3a4b5c6d7` sin errores. |
| Contratos OpenAPI | Frente a `origin/Rafael`: 132 → 154 rutas; **0 rutas, métodos, esquemas ni campos eliminados**; 22 rutas nuevas. Campos aditivos: `PublicTraceResponse.alerta_robo`; `VoiceReportResponse.tasa_global`, `unidades_afectadas`, `total_devoluciones`. `main.py` monta solo los 8 routers de paquete. |
| Web | `npm ci` + `npx ng build` sin errores. Un aviso de presupuesto de CSS en `certificate-management.view.css` (4.78 kB, preexistente, no es del repechaje). |
| Móvil | `flutter analyze`: **No issues found**. El proyecto no tiene carpeta `test/`. |

## 2. Casos de uso nuevos

| CU | Paquete | Endpoints | Tablas | Pantallas | Pruebas |
| :- | :-: | :- | :- | :- | :- |
| CU-041 Servicio técnico y reparaciones | P5 | `POST/GET /repairs`, `GET /repairs/mine`, `GET /repairs/{id}`, `PATCH /repairs/{id}/status`, `POST /repairs/{id}/parts`, `DELETE /repairs/{id}/parts/{idrepuesto}`, `GET /units/{id}/repairs` | `ordenservicio`, `ordenserviciorepuesto` | Web `/repairs`; móvil «Mis Reparaciones» | `test_cu041_reparaciones.py` (15) |
| CU-042 Scorecard | P7 | `GET /reports/scorecard/providers`, `/carriers`, `/{tipo}/{idactor}` | ninguna (cálculo en vivo) | Web `/scorecard` | `test_cu042_scorecard.py` (17) |
| CU-043 Transferencia de propiedad | P5 | `POST/GET /transfers`, `POST /transfers/accept`, `GET /transfers/by-code/{codigo}`, `GET /transfers/my-devices`, `GET /transfers/{id}`, `POST /transfers/{id}/reject`, `POST /transfers/{id}/cancel`, `GET /units/{id}/owners` | `transferenciapropiedad`, `propietariounidad` | Web `/transfers`; móvil «Transferir mi dispositivo» | `test_cu043_transferencias.py` (24) |
| CU-044 Robados o perdidos | P4 | `POST/GET /stolen-devices`, `GET /stolen-devices/check`, `GET /stolen-devices/{id}`, `PATCH /stolen-devices/{id}/resolve` | `reporterobo` | Web `/stolen-devices`; alerta en `/trace` | `test_cu044_dispositivos_reportados.py` (14) |

Pruebas transversales: `test_repechaje_integracion.py` (14) y `test_migracion_repechaje.py` (7).

Endpoints agregados a lo pedido originalmente: `GET /transfers/by-code/{codigo}`, `GET /transfers/my-devices` y el campo aditivo `txhash` en el historial de propietarios.

## 3. Decisiones (ADR)

ADR-017 (tablas con estados String + CHECK y dueño actual por fila abierta), ADR-018 (anclaje en blockchain sin tocar el enum de eventos), ADR-019 (scorecard calculado en vivo) y ADR-020 (identidad del consumidor por correo y aceptación solo por código dentro de la empresa), en `docs/DECISION_LOG.md`.

## 4. Documentación entregada

- `docs/informes/repechaje/Actualizacion_Documento_Oficial_CU041_a_CU044.md` y `Diagramas_CU041_a_CU044.md` (P13).
- `docs/USE_CASES_MAP.md`, `docs/ARCHITECTURE.md` y `docs/informes/database_blockhain_DDL.sql` actualizados (P12).

## 5. Pendientes y hallazgos

1. **Datos de demo** para CU-041 a CU-044: no se crearon (no hay seeds de repechaje).
2. **Migración y despliegue** de `e2f3a4b5c6d7` en Supabase/Railway/Vercel: no se hizo ni se tocó la nube.
3. **Pruebas manuales de interfaz** del documento (T073, T075, T077 y T079): en «Pendiente». Tampoco se hizo una pasada visual de las pantallas con backend y frontend levantados, porque en este entorno no hay navegador ni emulador; solo se verificó compilación y análisis estático.
4. **Integración** de `repechaje-cus` en `Rafael`/`main`: pendiente de decisión del equipo.
5. **Hallazgo preexistente (no del repechaje):** `verify_regression_prompt13.py` no se pudo ejecutar localmente. Usa ids de empresa fijos de los datos de Supabase (por ejemplo la empresa 7166 de `applebolivia.com`), que no existen en una base local; fallaría igual en cualquier base sin esos datos. Ejecutarlo requiere la base de la nube, y no se hizo.
6. **Hallazgo preexistente:** aviso de presupuesto de CSS en `certificate-management.view.css` (781 bytes sobre 4 kB, dentro del límite de 8 kB).
7. Quedan procesos locales de uvicorn en los puertos 8000, 8001 y 8002 que no se pudieron detener desde la herramienta; conviene cerrarlos a mano.
8. Horas de T072–T079 y fechas del Sprint 5 del documento: a confirmar por el equipo.
