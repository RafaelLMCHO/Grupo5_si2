# Actualización del documento oficial — CU-041 a CU-044

## 3.5. Funciones del Producto (Describir características de funcionalidad)

### **Módulo de Servicio Técnico**

|  |  |  |
| :-: | :-: | :-: |
| **Función** | **Descripción** | **Actor** |
| **Registro de Orden de Servicio** | Recepción de una unidad vendida en servicio técnico, con falla reportada, fecha estimada de entrega y cliente propietario. La orden recibe un código correlativo por empresa y año (OS-AAAA-NNNNNN) y se vincula automáticamente a la garantía vigente de la unidad. | Gestor de Operaciones, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Seguimiento del Estado de la Reparación** | Avance de la orden por los estados recibido, en diagnóstico, en reparación, listo y entregado, o su rechazo hasta el diagnóstico. Cada cambio respeta el orden del flujo y exige el diagnóstico y la fecha de entrega cuando corresponde. | Gestor de Operaciones, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Registro de Repuestos y Costo** | Alta y baja de repuestos usados con descripción, número de serie del repuesto, cantidad y costo unitario. El costo al cliente se recalcula como la suma de los repuestos y queda en cero cuando la garantía cubre la reparación. | Gestor de Operaciones, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Anclaje de la Reparación Entregada** | Registro en blockchain del hash de la orden al entregar el equipo y publicación del evento «reparación» en la línea de tiempo de la unidad. | Sistema (automático) |
| **Consulta de Historial de Reparaciones** | Listado de órdenes con filtros por estado, garantía, fechas, código, número de serie o IMEI, e historial de reparaciones por unidad. | Administrador de Empresa, Gestor de Operaciones, Gestor de Ventas y Postventa, Auditor |
| **Consulta de Mis Reparaciones** | Visualización de las órdenes de servicio del consumidor con su estado, repuestos, costo y hash de registro, y aviso cuando el equipo está listo. | Consumidor Registrado |

### **Módulo de Evaluación de Proveedores y Transportistas**

|  |  |  |
| :-: | :-: | :-: |
| **Función** | **Descripción** | **Actor** |
| **Ranking de Proveedores** | Puntaje de 0 a 100 por proveedor según porcentaje de recepciones parciales, porcentaje de compras con al menos una recepción rechazada y días promedio entre compra y recepción, con semáforo verde, amarillo o rojo en un rango de fechas. | Administrador de Empresa, Gestor de Operaciones, Auditor |
| **Ranking de Transportistas** | Puntaje de 0 a 100 por transportista según porcentaje de entregas a tiempo, retraso promedio en días e incidentes por envío (alertas de temperatura, humedad o vibración dentro de la ventana de cada envío). | Administrador de Empresa, Gestor de Operaciones, Auditor |
| **Detalle y Tendencia del Actor** | Desglose del puntaje, indicador de registros excluidos por datos inválidos y evolución mensual del puntaje del proveedor o transportista. | Administrador de Empresa, Gestor de Operaciones, Auditor |

### **Módulo de Transferencia de Propiedad**

|  |  |  |
| :-: | :-: | :-: |
| **Función** | **Descripción** | **Actor** |
| **Inicio de Transferencia** | Generación de un código de un solo uso de 10 caracteres con vigencia de 72 horas para ceder una unidad vendida. El propietario actual la inicia desde la app móvil o un gestor la inicia en su nombre. | Consumidor Registrado, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Aceptación o Rechazo con Código** | El receptor consulta una vista previa de la unidad con el código y la acepta o la rechaza. La aceptación cierra al propietario anterior y abre al nuevo en una sola operación. | Consumidor Registrado |
| **Cancelación de Transferencia** | Anulación de una transferencia pendiente por el propietario que cede la unidad o por un gestor. | Consumidor Registrado, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Historial de Propietarios** | Cronología de propietarios de una unidad con fecha de inicio y fin, origen (venta o transferencia) y hash de la transferencia. | Administrador de Empresa, Gestor de Operaciones, Gestor de Ventas y Postventa, Auditor |
| **Mis Dispositivos** | Listado de las unidades que el consumidor posee hoy y puede transferir. | Consumidor Registrado |
| **Anclaje de la Transferencia** | Registro en blockchain del hash de la transferencia aceptada y publicación del evento «transferencia» en la línea de tiempo de la unidad. | Sistema (automático) |

### **Módulo de Dispositivos Robados o Perdidos**

|  |  |  |
| :-: | :-: | :-: |
| **Función** | **Descripción** | **Actor** |
| **Registro de Reporte de Robo o Pérdida** | Registro de un reporte por unidad, IMEI o número de serie, con tipo, fecha del hecho, lugar, descripción y número de denuncia. No se admiten dos reportes activos del mismo equipo. | Gestor de Operaciones, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Resolución de Reporte** | Cierre de un reporte activo como recuperado o descartado con una observación obligatoria, con registro del usuario y la fecha. | Gestor de Operaciones, Gestor de Ventas y Postventa, Administrador de Empresa |
| **Verificación de Dispositivo Reportado** | Consulta interna que indica si un equipo tiene un reporte activo en la empresa. | Administrador de Empresa, Gestor de Operaciones, Gestor de Ventas y Postventa, Auditor |
| **Bloqueo de Venta y Transferencia** | Rechazo automático de la venta y de la transferencia de una unidad con reporte activo, y notificación a los administradores y gestores de operaciones al registrarse el reporte. | Sistema (automático) |
| **Alerta en Verificación Pública** | Indicación de «dispositivo reportado» en la consulta pública de autenticidad, con tipo y fecha del reporte, sin datos internos de la denuncia. | Consumidor, Público general |

---

## 3.6. Product Backlog

**SPRINT 5 – Repechaje: servicio técnico, scorecard, transferencia de propiedad y dispositivos robados o perdidos**

**Objetivo**: se ampliará la plataforma con la gestión de servicio técnico y reparaciones, el scorecard de proveedores y transportistas, la transferencia de propiedad entre consumidores con historial de propietarios y el control de dispositivos robados o perdidos, integrados con las ventas, la trazabilidad pública y el anclaje en blockchain.

| **SPRINT 5** |  |  |  |  |  |
| :-: | :-: | :-: | :-: | :-: | :-: |
| **ID** | **ROL** | **Características / Funcionalidad** | **Prioridad** | **Tiempo estimado** | **Plataforma** |
| T072 | Development Team (Backend) | Implementación de gestión de servicio técnico y reparaciones con anclaje en blockchain (API REST) | Media | 6h | Backend |
| T073 | Development Team (Fullstack) | Interfaz de gestión de servicio técnico y reparaciones (UI Angular y app móvil) | Media | 7h | Fullstack |
| T074 | Development Team (Backend) | Implementación del scorecard de proveedores y transportistas (API REST) | Media | 5h | Backend |
| T075 | Development Team (Frontend) | Interfaz del scorecard de proveedores y transportistas (UI Angular) | Media | 5h | Web |
| T076 | Development Team (Backend) | Implementación de transferencia de propiedad e historial de propietarios (API REST) | Media | 6h | Backend |
| T077 | Development Team (Fullstack) | Interfaz de transferencia de propiedad e historial de propietarios (UI Angular y app móvil) | Media | 7h | Fullstack |
| T078 | Development Team (Backend) | Implementación de gestión de dispositivos robados o perdidos con bloqueo de venta y transferencia (API REST) | Media | 4h | Backend |
| T079 | Development Team (Frontend) | Interfaz de gestión de dispositivos robados o perdidos (UI Angular) | Media | 5h | Web |

**Casos de uso cubiertos:**

●     **CU-041:** Gestionar Servicio Técnico y Reparaciones

●     **CU-042:** Consultar Scorecard de Proveedores y Transportistas

●     **CU-043:** Transferir Propiedad de un Dispositivo

●     **CU-044:** Gestionar Dispositivos Robados o Perdidos

---

## 3.7. Requisitos Funcionales

| **REQUISITOS FUNCIONALES** |  |  |  |  |
| :-: | :-: | :-: | :-: | :-: |
| **ID** | **Funcionalidad** | **Descripción** | **Plataforma** | **Prioridad** |
| **RF-37** | Gestión de servicio técnico y reparaciones | El sistema debe permitir registrar el ingreso de una unidad vendida a servicio técnico, avanzar la orden por los estados recibido, en diagnóstico, en reparación, listo y entregado, rechazarla hasta el diagnóstico, registrar los repuestos utilizados y calcular el costo al cliente, que debe ser cero cuando la garantía vigente de la unidad cubre la reparación. | Ambas | **Media** |
| **RF-38** | Registro de reparaciones en blockchain | El sistema debe registrar en blockchain el hash de cada orden de servicio entregada y mostrar la reparación como evento de la línea de tiempo de la unidad, sin impedir la entrega cuando la red no esté disponible. | Backend / Blockchain | **Media** |
| **RF-39** | Scorecard de proveedores y transportistas | El sistema debe calcular un puntaje de 0 a 100 con semáforo para cada proveedor y transportista en un rango de fechas, a partir de las recepciones, compras y envíos de la empresa, y mostrar el ranking, el desglose por indicador y la tendencia mensual. | Web / Backend | **Media** |
| **RF-40** | Transferencia de propiedad de dispositivos | El sistema debe permitir que el propietario actual de una unidad vendida, o un gestor en su nombre, genere un código de un solo uso con vigencia limitada, y que otro consumidor de la misma empresa la acepte o la rechace con ese código, registrando el cambio de propietario y su hash en blockchain. | Ambas | **Media** |
| **RF-41** | Historial de propietarios | El sistema debe conservar y presentar el historial cronológico de propietarios de cada unidad, con fecha de inicio y fin y el origen de cada propiedad (venta o transferencia). | Ambas | **Media** |
| **RF-42** | Registro de dispositivos robados o perdidos | El sistema debe permitir registrar el robo o la pérdida de un dispositivo identificado por unidad, IMEI o número de serie, consultar los reportes con filtros y resolverlos como recuperado o descartado con una observación. | Web | **Media** |
| **RF-43** | Bloqueo de dispositivos reportados | El sistema debe impedir la venta y la transferencia de una unidad con un reporte activo de robo o pérdida y notificar a los responsables de la empresa al registrarse el reporte. | Backend | **Media** |
| **RF-44** | Alerta de dispositivo reportado en la verificación pública | El sistema debe indicar en la consulta pública de autenticidad que el dispositivo tiene un reporte activo de robo o pérdida, mostrando únicamente su tipo y fecha. | Ambas | **Media** |

---

## 3.8. Requisitos no funcionales

| **REQUISITOS NO FUNCIONALES** |  |  |  |  |  |  |  |  |  |  |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| **ID** | **Requisito no funcional** | **Vers.** | **Actores** | **Objetivo asociado** | **Requisitos asociados** | **Descripción** | **Importancia** | **Urgencia** | **Estabilidad** | **Comentarios** |
| **RNF-24** | Aislamiento multi-tenant: Servicio técnico, transferencias, reportes y scorecard | 1 | Todos | Evitar que los datos de servicio técnico, propiedad y reportes de una empresa sean visibles para otra | RF-37, RF-39, RF-40, RF-42 | Todas las consultas y operaciones de los casos de uso CU-041 a CU-044 deben filtrar por la empresa del usuario autenticado; el código de una transferencia solo debe poder resolverse dentro de la empresa del receptor. | Vital | Inmediata | Alta | Complementa a RNF-13. Verificado con usuarios de dos empresas en las pruebas automatizadas. |
| **RNF-25** | Auditabilidad: Registro de operaciones de los nuevos módulos | 1 | Auditor, Super Administrador | Dejar constancia del usuario y la empresa en cada operación de escritura | RF-37, RF-40, RF-42 | Toda operación de alta, modificación o eliminación de órdenes de servicio, transferencias y reportes debe quedar registrada en la bitácora con el usuario, la empresa, la acción y la fecha. | Alta | Media | Alta | Lo cubre el registro global de operaciones de escritura bajo /api/v1 (RF-05). |
| **RNF-26** | Rendimiento: Consultas agregadas del scorecard | 1 | Administrador de Empresa, Gestor de Operaciones, Auditor | Calcular el ranking sin consultas repetidas por actor | RF-39 | El cálculo del scorecard debe resolverse con un número constante de consultas agregadas, independiente de la cantidad de proveedores y transportistas, y mantener el tiempo de respuesta definido en RNF-01. | Alta | Media | Alta | Verificado con una prueba que cuenta las consultas ejecutadas. |
| **RNF-27** | Consistencia: Anclaje en blockchain sin bloqueo de la operación | 1 | Gestor de Operaciones, Consumidor Registrado | Completar la operación de negocio aunque la red blockchain no responda | RF-38, RF-40 | La entrega de una reparación y la aceptación de una transferencia deben confirmarse en la base de datos aunque el registro en blockchain falle; en ese caso el hash de la transacción queda vacío para su sincronización posterior. | Alta | Media | Media | Complementa a RNF-17 y RNF-19. |
| **RNF-28** | Integridad: Aceptación atómica y código de un solo uso | 1 | Consumidor Registrado | Evitar propietarios duplicados y reutilización del código | RF-40, RF-41 | La aceptación de una transferencia debe cerrar al propietario anterior y abrir al nuevo en una sola transacción, con bloqueo de la unidad, un único propietario vigente por unidad y revalidación de las condiciones de bloqueo al aceptar. | Vital | Alta | Alta | Una restricción única parcial en base de datos impide dos propietarios vigentes. |
| **RNF-29** | Privacidad: Datos expuestos por reportes y transferencias | 1 | Consumidor Registrado, Auditor | Proteger los datos personales y los datos de denuncia | RF-40, RF-41, RF-44 | La consulta pública solo debe exponer el tipo y la fecha del reporte de robo o pérdida; el Auditor debe ver los nombres de los propietarios enmascarados y el código de transferencia solo debe ser visible para quien cede la unidad y para los gestores. | Alta | Media | Alta | Complementa a RNF-14. |

---

## 3.9. Lista de casos de uso (web y móvil)

| **ID** | **Caso de uso** | **Sprint** | **Web** | **Móvil** | **Prioridad** |
| :-: | :-: | :-: | :-: | :-: | :-: |
| **CU-041** | Gestionar Servicio Técnico y Reparaciones | 5 — repechaje | ✓ | ✓ | Media |
| **CU-042** | Consultar Scorecard de Proveedores y Transportistas | 5 — repechaje | ✓ | — | Media |
| **CU-043** | Transferir Propiedad de un Dispositivo | 5 — repechaje | ✓ | ✓ | Media |
| **CU-044** | Gestionar Dispositivos Robados o Perdidos | 5 — repechaje | ✓ | — | Media |

---

## 3.10. Paquetes y casos de Uso

### **3.10.4. P4 - Inventario y Trazabilidad (Núcleo)**

●     **CU-044:** Gestionar Dispositivos Robados o Perdidos

### **3.10.5. P5 - Comercialización (Ventas y Postventa)**

●     **CU-041:** Gestionar Servicio Técnico y Reparaciones

●     **CU-043:** Transferir Propiedad de un Dispositivo

### **3.10.7. P7 - Reportes y Administración**

●     **CU-042:** Consultar Scorecard de Proveedores y Transportistas

---

## Historias de usuario (tarjetas 3C, Planning Póker, prototipos)

**CU-041: Gestionar Servicio Técnico y Reparaciones**

| Gestión de Servicio Técnico y Reparaciones |  |
| :-: | :-: |
| **T072 / T073****(CU-041)** | Estas tareas consisten en implementar los endpoints y las pantallas (Angular y aplicación móvil) para registrar el ingreso de una unidad vendida a servicio técnico, avanzar la orden por sus estados, registrar los repuestos y el costo, anclar la reparación entregada en blockchain y consultar las reparaciones propias del consumidor. |
| Media | **13 Story Points** |
| Criterios de Aceptación:a) El Gestor de Operaciones, el Gestor de Ventas y Postventa y el Administrador de Empresa podrán registrar una orden con POST /repairs para una unidad vendida de su empresa; el sistema generará el código OS-AAAA-NNNNNN, vinculará la garantía vigente y rechazará con 409 una unidad que ya tenga una orden abierta.b) La orden avanzará con PATCH /repairs/{id}/status por los estados recibido, en_diagnostico, en_reparacion, listo y entregado, podrá rechazarse hasta el diagnóstico, exigirá diagnóstico y fecha de entrega cuando corresponda, y rechazará con 409 cualquier transición no permitida.c) Los repuestos se agregarán con POST /repairs/{id}/parts y se quitarán con DELETE /repairs/{id}/parts/{idrepuesto}; el costo al cliente será la suma de los repuestos y quedará en cero cuando la garantía cubra la reparación.d) Al entregar la orden el sistema anclará su hash en blockchain y mostrará la reparación como evento en la trazabilidad de la unidad; si el anclaje falla, la entrega se mantendrá.e) El listado GET /repairs admitirá filtros por estado, garantía, fechas y búsqueda por código, serie o IMEI, y GET /units/{id}/repairs devolverá el historial de la unidad; el Consumidor consultará sus órdenes con GET /repairs/mine y recibirá un aviso cuando el equipo esté listo.f) Cada empresa solo visualizará sus propias órdenes y el backend rechazará con 403 los roles no autorizados.g) La funcionalidad será validada con las pruebas del archivo test_cu041_reparaciones.py (15 pruebas). |
| **Autor:** | **Rios Benavides Beimar** |

**CU-042: Consultar Scorecard de Proveedores y Transportistas**

| Scorecard de Proveedores y Transportistas |  |
| :-: | :-: |
| **T074 / T075****(CU-042)** | Estas tareas consisten en implementar los endpoints de cálculo y la pantalla (Angular) que muestra el ranking de proveedores y transportistas con su puntaje, semáforo, desglose por indicador y tendencia mensual. |
| Media | **8 Story Points** |
| Criterios de Aceptación:a) El Administrador de Empresa, el Gestor de Operaciones y el Auditor podrán consultar el ranking con GET /reports/scorecard/providers y GET /reports/scorecard/carriers, con rango de fechas (12 meses por defecto, máximo 36) y búsqueda por nombre.b) El puntaje del proveedor combinará el porcentaje de recepciones parciales, el porcentaje de compras con al menos una recepción rechazada y los días promedio entre compra y recepción; el del transportista combinará el porcentaje de entregas a tiempo, el retraso promedio y los incidentes por envío.c) Cada actor tendrá un semáforo (verde desde 80, amarillo de 60 a 79, rojo bajo 60, sin datos si no hay base de cálculo) y el ranking colocará al final a los actores sin datos.d) GET /reports/scorecard/{tipo}/{idactor} devolverá el detalle con la tendencia mensual y el número de registros excluidos por fechas inválidas.e) La pantalla mostrará las fórmulas aplicadas, el desglose del puntaje y la tendencia en un gráfico.f) El cálculo se resolverá con consultas agregadas sin repetir consultas por actor, y cada empresa solo verá sus propios proveedores y transportistas.g) La funcionalidad será validada con las pruebas del archivo test_cu042_scorecard.py (17 pruebas). |
| **Autor:** | **Rios Benavides Beimar** |

**CU-043: Transferir Propiedad de un Dispositivo**

| Transferencia de Propiedad de un Dispositivo |  |
| :-: | :-: |
| **T076 / T077****(CU-043)** | Estas tareas consisten en implementar los endpoints y las pantallas (Angular y aplicación móvil) para generar un código de transferencia, aceptarlo o rechazarlo, cancelar transferencias pendientes y consultar el historial de propietarios de una unidad. |
| Media | **13 Story Points** |
| Criterios de Aceptación:a) El propietario actual (Consumidor) o un gestor en su nombre iniciarán la transferencia con POST /transfers; el sistema generará un código de 10 caracteres válido por 72 horas y rechazará con 409 una unidad no vendida, con transferencia pendiente, con reparación o devolución abierta o con reporte de robo o pérdida activo.b) El receptor consultará la vista previa con GET /transfers/by-code/{codigo} y aceptará con POST /transfers/accept; el código solo se resolverá dentro de la empresa del receptor (404 en otro caso) y se rechazará con 410 si venció y con 409 si ya fue usado.c) La aceptación cerrará al propietario anterior y abrirá al nuevo en una sola operación, anclará el hash de la transferencia en blockchain y mostrará el evento en la trazabilidad de la unidad.d) El receptor podrá rechazar con POST /transfers/{id}/reject y el cedente o un gestor podrán cancelar con POST /transfers/{id}/cancel.e) GET /transfers listará las transferencias con paginación y filtros, GET /transfers/my-devices las unidades del consumidor y GET /units/{id}/owners el historial de propietarios; el Auditor verá los nombres enmascarados.f) Cada empresa solo accederá a sus propias transferencias y el backend rechazará con 403 los roles no autorizados.g) La funcionalidad será validada con las pruebas del archivo test_cu043_transferencias.py (24 pruebas) y test_repechaje_integracion.py (14 pruebas). |
| **Autor:** | **Montaño Roca Rafael** |

**CU-044: Gestionar Dispositivos Robados o Perdidos**

| Gestión de Dispositivos Robados o Perdidos |  |
| :-: | :-: |
| **T078 / T079****(CU-044)** | Estas tareas consisten en implementar los endpoints y la pantalla (Angular) para registrar y resolver reportes de robo o pérdida, bloquear la venta y la transferencia de los equipos reportados y mostrar la alerta en la verificación pública. |
| Media | **8 Story Points** |
| Criterios de Aceptación:a) El Gestor de Operaciones, el Gestor de Ventas y Postventa y el Administrador de Empresa registrarán un reporte con POST /stolen-devices indicando la unidad, el IMEI o el número de serie, el tipo (robo o pérdida) y la fecha del hecho, que no podrá ser futura; el sistema rechazará con 409 un segundo reporte activo del mismo equipo.b) Al registrarse el reporte se notificará a los administradores y gestores de operaciones de la empresa.c) GET /stolen-devices listará los reportes con paginación y filtros por estado, tipo y búsqueda, GET /stolen-devices/{id} devolverá el detalle y GET /stolen-devices/check indicará si un equipo tiene un reporte activo.d) PATCH /stolen-devices/{id}/resolve cerrará el reporte como recuperado o descartado con una observación obligatoria y rechazará con 409 un reporte ya resuelto.e) Mientras exista un reporte activo, la venta y la transferencia de la unidad serán rechazadas con 409, y la consulta pública /trace mostrará únicamente el tipo y la fecha del reporte.f) Cada empresa solo visualizará sus propios reportes y el backend rechazará con 403 los roles no autorizados.g) La funcionalidad será validada con las pruebas del archivo test_cu044_dispositivos_reportados.py (14 pruebas). |
| **Autor:** | **Montaño Roca Rafael** |

---

## Sprint Backlog (Sprint 5 — Repechaje)

|  |  |  |  |  |  |  |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| **Sprint Backlog** |  |  |  |  |  |  |
| **Número de Sprint: 5 (repechaje)** |  |  |  |  |  |  |
| **Objetivo: Completar la gestión de servicio técnico y reparaciones, el scorecard de proveedores y transportistas, la transferencia de propiedad con historial de propietarios y el control de dispositivos robados o perdidos, con su integración en las ventas, la trazabilidad pública y el anclaje en blockchain.** |  |  |  |  |  |  |
| **ID** | **Tarea** | **Tipo** | **Estimación (horas)** | **Responsable** | **Estado** | **Prioridad** |
| T072 | Implementación de gestión de servicio técnico y reparaciones con anclaje en blockchain (API REST) | Implementación | 6h | Development Team (Backend)Rios Benavides Beimar | Completo | Media |
| T073 | Interfaz de gestión de servicio técnico y reparaciones (UI Angular y app móvil) | Implementación | 7h | Development Team (Fullstack)Rios Benavides Beimar | Completo | Media |
| T074 | Implementación del scorecard de proveedores y transportistas (API REST) | Implementación | 5h | Development Team (Backend)Rios Benavides Beimar | Completo | Media |
| T075 | Interfaz del scorecard de proveedores y transportistas (UI Angular) | Implementación | 5h | Development Team (Frontend)Rios Benavides Beimar | Completo | Media |
| T076 | Implementación de transferencia de propiedad e historial de propietarios (API REST) | Implementación | 6h | Development Team (Backend)Montaño Roca Rafael | Completo | Media |
| T077 | Interfaz de transferencia de propiedad e historial de propietarios (UI Angular y app móvil) | Implementación | 7h | Development Team (Fullstack)Montaño Roca Rafael | Completo | Media |
| T078 | Implementación de gestión de dispositivos robados o perdidos con bloqueo de venta y transferencia (API REST) | Implementación | 4h | Development Team (Backend)Montaño Roca Rafael | Completo | Media |
| T079 | Interfaz de gestión de dispositivos robados o perdidos (UI Angular) | Implementación | 5h | Development Team (Frontend)Montaño Roca Rafael | Completo | Media |

---

## 5.2.1.2 Diseño de datos

Las cinco tablas nuevas se crean con la migración Alembic `e2f3a4b5c6d7`. Los estados se almacenan como VARCHAR con restricción CHECK. Todas las tablas incluyen la columna `idtenant`, relacionada con `tenant`, para el aislamiento por empresa.

### Tabla ordenservicio (CU-041)

| Columna | Tipo | Nulo | Clave / Restricción | Descripción |
| :- | :- | :-: | :- | :- |
| idorden | SERIAL | No | PK | Identificador de la orden de servicio. |
| idtenant | INTEGER | No | FK → tenant.idtenant | Empresa propietaria de la orden. |
| idunidad | INTEGER | No | FK → unidadproducto.idunidad | Unidad recibida en servicio técnico. |
| idgarantia | INTEGER | Sí | FK → garantiaunidad.idgarantia | Garantía vigente que cubre la reparación. |
| idcliente | INTEGER | Sí | FK → actorcadena.idactor | Cliente propietario de la unidad al ingresar. |
| codigoorden | VARCHAR(30) | No | UNIQUE (idtenant, codigoorden) | Código correlativo OS-AAAA-NNNNNN por empresa y año. |
| fechaingreso | TIMESTAMP | No |  | Fecha y hora de recepción del equipo. |
| fechaestimada | TIMESTAMP | Sí |  | Fecha estimada de entrega. |
| fechaentrega | TIMESTAMP | Sí |  | Fecha y hora de entrega al cliente. |
| estado | VARCHAR(20) | No | CHECK ck_ordenservicio_estado | recibido, en_diagnostico, en_reparacion, listo, entregado o rechazado. |
| descripcionfalla | TEXT | No |  | Falla reportada por el cliente. |
| diagnostico | TEXT | Sí |  | Diagnóstico técnico. |
| costousd | NUMERIC(10,2) | No |  | Costo al cliente en dólares; cero si la cubre la garantía. |
| cubiertagarantia | BOOLEAN | No |  | Indica si la garantía cubre la reparación. |
| txhash | VARCHAR(100) | Sí |  | Hash de la transacción de anclaje en blockchain. |
| payloadhash | VARCHAR(100) | Sí |  | Hash SHA-256 de los datos anclados. |
| idusuario | INTEGER | No | FK → usuario.idusuario | Usuario que registró la orden. |
| creadoen | TIMESTAMP | No |  | Fecha de creación del registro. |
| actualizadoen | TIMESTAMP | No |  | Fecha de la última modificación. |

### Tabla ordenserviciorepuesto (CU-041)

| Columna | Tipo | Nulo | Clave / Restricción | Descripción |
| :- | :- | :-: | :- | :- |
| idrepuesto | SERIAL | No | PK | Identificador del repuesto. |
| idorden | INTEGER | No | FK → ordenservicio.idorden (ON DELETE CASCADE) | Orden a la que pertenece el repuesto. |
| descripcion | VARCHAR(150) | No |  | Descripción del repuesto. |
| numeroserierepuesto | VARCHAR(100) | Sí |  | Número de serie del repuesto instalado. |
| cantidad | INTEGER | No | CHECK cantidad > 0 | Cantidad utilizada. |
| costounitariousd | NUMERIC(10,2) | No | CHECK costounitariousd >= 0 | Costo unitario en dólares. |

### Tabla transferenciapropiedad (CU-043)

| Columna | Tipo | Nulo | Clave / Restricción | Descripción |
| :- | :- | :-: | :- | :- |
| idtransferencia | SERIAL | No | PK | Identificador de la transferencia. |
| idtenant | INTEGER | No | FK → tenant.idtenant | Empresa de la unidad transferida. |
| idunidad | INTEGER | No | FK → unidadproducto.idunidad | Unidad que cambia de propietario. |
| idcedente | INTEGER | No | FK → actorcadena.idactor | Propietario que cede la unidad. |
| idreceptor | INTEGER | Sí | FK → actorcadena.idactor | Cliente que acepta o rechaza la transferencia. |
| codigo | VARCHAR(12) | No | UNIQUE | Código de un solo uso de 10 caracteres. |
| estado | VARCHAR(15) | No | CHECK ck_transferenciapropiedad_estado | pendiente, aceptada, rechazada, cancelada o vencida. |
| fechasolicitud | TIMESTAMP | No |  | Fecha de generación del código. |
| fechavencimiento | TIMESTAMP | No |  | Fecha límite de validez (72 horas). |
| fecharespuesta | TIMESTAMP | Sí |  | Fecha de aceptación, rechazo o cancelación. |
| nota | VARCHAR(200) | Sí |  | Nota opcional del cedente. |
| txhash | VARCHAR(100) | Sí |  | Hash de la transacción de anclaje en blockchain. |
| payloadhash | VARCHAR(100) | Sí |  | Hash SHA-256 de los datos anclados. |
| idusuario | INTEGER | No | FK → usuario.idusuario | Usuario que inició la transferencia. |
| creadoen | TIMESTAMP | No |  | Fecha de creación del registro. |

### Tabla propietariounidad (CU-043)

| Columna | Tipo | Nulo | Clave / Restricción | Descripción |
| :- | :- | :-: | :- | :- |
| idpropietario | SERIAL | No | PK | Identificador del período de propiedad. |
| idtenant | INTEGER | No | FK → tenant.idtenant | Empresa de la unidad. |
| idunidad | INTEGER | No | FK → unidadproducto.idunidad; UNIQUE parcial (idunidad) WHERE hasta IS NULL | Unidad cuya propiedad se registra. |
| idcliente | INTEGER | No | FK → actorcadena.idactor | Cliente propietario durante el período. |
| desde | TIMESTAMP | No |  | Inicio de la propiedad. |
| hasta | TIMESTAMP | Sí |  | Fin de la propiedad; nulo en el propietario actual. |
| origen | VARCHAR(15) | No | CHECK ck_propietariounidad_origen | venta o transferencia. |
| idventa | INTEGER | Sí | FK → venta.idventa | Venta que originó la propiedad. |
| idtransferencia | INTEGER | Sí | FK → transferenciapropiedad.idtransferencia | Transferencia que originó la propiedad. |

### Tabla reporterobo (CU-044)

| Columna | Tipo | Nulo | Clave / Restricción | Descripción |
| :- | :- | :-: | :- | :- |
| idreporte | SERIAL | No | PK | Identificador del reporte. |
| idtenant | INTEGER | No | FK → tenant.idtenant | Empresa que registra el reporte. |
| idunidad | INTEGER | Sí | FK → unidadproducto.idunidad | Unidad registrada reportada. |
| imei | VARCHAR(50) | Sí |  | IMEI del equipo reportado. |
| numeroserie | VARCHAR(100) | Sí |  | Número de serie del equipo reportado. |
| tipo | VARCHAR(10) | No | CHECK ck_reporterobo_tipo | robo o perdida. |
| estado | VARCHAR(12) | No | CHECK ck_reporterobo_estado | activo, recuperado o descartado. |
| fechahecho | DATE | No |  | Fecha del robo o la pérdida. |
| lugar | VARCHAR(150) | Sí |  | Lugar del hecho. |
| descripcion | TEXT | Sí |  | Descripción de lo ocurrido. |
| numerodenuncia | VARCHAR(50) | Sí |  | Número de denuncia policial. |
| idusuarioreporta | INTEGER | No | FK → usuario.idusuario | Usuario que registró el reporte. |
| fechareporte | TIMESTAMP | No |  | Fecha y hora del registro. |
| fecharesolucion | TIMESTAMP | Sí |  | Fecha y hora de la resolución. |
| observacionresolucion | VARCHAR(300) | Sí |  | Observación al resolver. |
| idusuarioresuelve | INTEGER | Sí | FK → usuario.idusuario | Usuario que resolvió el reporte. |

Restricción adicional: `ck_reporterobo_identificador` exige al menos uno de idunidad, imei o numeroserie.

### Relaciones

| Tabla origen | Cardinalidad | Tabla destino | Clave |
| :- | :-: | :- | :- |
| tenant | 1 — 0..* | ordenservicio | idtenant |
| tenant | 1 — 0..* | transferenciapropiedad | idtenant |
| tenant | 1 — 0..* | propietariounidad | idtenant |
| tenant | 1 — 0..* | reporterobo | idtenant |
| unidadproducto | 1 — 0..* | ordenservicio | idunidad |
| unidadproducto | 1 — 0..* | transferenciapropiedad | idunidad |
| unidadproducto | 1 — 0..* | propietariounidad | idunidad (un solo registro con hasta nulo) |
| unidadproducto | 0..1 — 0..* | reporterobo | idunidad |
| garantiaunidad | 0..1 — 0..* | ordenservicio | idgarantia |
| actorcadena (cliente) | 0..1 — 0..* | ordenservicio | idcliente |
| actorcadena (cedente) | 1 — 0..* | transferenciapropiedad | idcedente |
| actorcadena (receptor) | 0..1 — 0..* | transferenciapropiedad | idreceptor |
| actorcadena | 1 — 0..* | propietariounidad | idcliente |
| usuario | 1 — 0..* | ordenservicio | idusuario |
| usuario | 1 — 0..* | transferenciapropiedad | idusuario |
| usuario (reporta) | 1 — 0..* | reporterobo | idusuarioreporta |
| usuario (resuelve) | 0..1 — 0..* | reporterobo | idusuarioresuelve |
| venta | 0..1 — 0..* | propietariounidad | idventa |
| transferenciapropiedad | 0..1 — 0..* | propietariounidad | idtransferencia |
| ordenservicio | 1 — 0..* | ordenserviciorepuesto | idorden |

### DDL final

```sql
-- Nombre: ordenservicio
-- Breve descripción: Órdenes de servicio técnico / reparación de una unidad vendida (CU-041).
CREATE TABLE ordenservicio (
	idorden SERIAL NOT NULL, 
	idtenant INTEGER NOT NULL, 
	idunidad INTEGER NOT NULL, 
	idgarantia INTEGER, 
	idcliente INTEGER, 
	codigoorden VARCHAR(30) NOT NULL, 
	fechaingreso TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	fechaestimada TIMESTAMP WITHOUT TIME ZONE, 
	fechaentrega TIMESTAMP WITHOUT TIME ZONE, 
	estado VARCHAR(20) NOT NULL, 
	descripcionfalla TEXT NOT NULL, 
	diagnostico TEXT, 
	costousd NUMERIC(10, 2) NOT NULL, 
	cubiertagarantia BOOLEAN NOT NULL, 
	txhash VARCHAR(100), 
	payloadhash VARCHAR(100), 
	idusuario INTEGER NOT NULL, 
	creadoen TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	actualizadoen TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (idorden), 
	CONSTRAINT uq_ordenservicio_tenant_codigo UNIQUE (idtenant, codigoorden), 
	CONSTRAINT ck_ordenservicio_estado CHECK (estado IN ('recibido','en_diagnostico','en_reparacion','listo','entregado','rechazado')), 
	FOREIGN KEY(idtenant) REFERENCES tenant (idtenant), 
	FOREIGN KEY(idunidad) REFERENCES unidadproducto (idunidad), 
	FOREIGN KEY(idgarantia) REFERENCES garantiaunidad (idgarantia), 
	FOREIGN KEY(idcliente) REFERENCES actorcadena (idactor), 
	FOREIGN KEY(idusuario) REFERENCES usuario (idusuario)
);
CREATE INDEX ix_ordenservicio_estado ON ordenservicio (estado);
CREATE INDEX ix_ordenservicio_idtenant ON ordenservicio (idtenant);
CREATE INDEX ix_ordenservicio_idunidad ON ordenservicio (idunidad);

-- Nombre: ordenserviciorepuesto
-- Breve descripción: Repuestos usados en una orden de servicio (CU-041).
CREATE TABLE ordenserviciorepuesto (
	idrepuesto SERIAL NOT NULL, 
	idorden INTEGER NOT NULL, 
	descripcion VARCHAR(150) NOT NULL, 
	numeroserierepuesto VARCHAR(100), 
	cantidad INTEGER NOT NULL, 
	costounitariousd NUMERIC(10, 2) NOT NULL, 
	PRIMARY KEY (idrepuesto), 
	CONSTRAINT ck_ordenserviciorepuesto_cantidad CHECK (cantidad > 0), 
	CONSTRAINT ck_ordenserviciorepuesto_costo CHECK (costounitariousd >= 0), 
	FOREIGN KEY(idorden) REFERENCES ordenservicio (idorden) ON DELETE CASCADE
);
CREATE INDEX ix_ordenserviciorepuesto_idorden ON ordenserviciorepuesto (idorden);

-- Nombre: transferenciapropiedad
-- Breve descripción: Transferencia de propiedad de una unidad con código de un solo uso y vencimiento (CU-043).
CREATE TABLE transferenciapropiedad (
	idtransferencia SERIAL NOT NULL, 
	idtenant INTEGER NOT NULL, 
	idunidad INTEGER NOT NULL, 
	idcedente INTEGER NOT NULL, 
	idreceptor INTEGER, 
	codigo VARCHAR(12) NOT NULL, 
	estado VARCHAR(15) NOT NULL, 
	fechasolicitud TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	fechavencimiento TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	fecharespuesta TIMESTAMP WITHOUT TIME ZONE, 
	nota VARCHAR(200), 
	txhash VARCHAR(100), 
	payloadhash VARCHAR(100), 
	idusuario INTEGER NOT NULL, 
	creadoen TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (idtransferencia), 
	CONSTRAINT ck_transferenciapropiedad_estado CHECK (estado IN ('pendiente','aceptada','rechazada','cancelada','vencida')), 
	FOREIGN KEY(idtenant) REFERENCES tenant (idtenant), 
	FOREIGN KEY(idunidad) REFERENCES unidadproducto (idunidad), 
	FOREIGN KEY(idcedente) REFERENCES actorcadena (idactor), 
	FOREIGN KEY(idreceptor) REFERENCES actorcadena (idactor), 
	FOREIGN KEY(idusuario) REFERENCES usuario (idusuario)
);
CREATE UNIQUE INDEX ix_transferenciapropiedad_codigo ON transferenciapropiedad (codigo);
CREATE INDEX ix_transferenciapropiedad_estado ON transferenciapropiedad (estado);
CREATE INDEX ix_transferenciapropiedad_idtenant ON transferenciapropiedad (idtenant);
CREATE INDEX ix_transferenciapropiedad_idunidad ON transferenciapropiedad (idunidad);

-- Nombre: propietariounidad
-- Breve descripción: Historial de propietarios de una unidad; la fila abierta (hasta IS NULL) es el dueño actual (CU-043).
CREATE TABLE propietariounidad (
	idpropietario SERIAL NOT NULL, 
	idtenant INTEGER NOT NULL, 
	idunidad INTEGER NOT NULL, 
	idcliente INTEGER NOT NULL, 
	desde TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	hasta TIMESTAMP WITHOUT TIME ZONE, 
	origen VARCHAR(15) NOT NULL, 
	idventa INTEGER, 
	idtransferencia INTEGER, 
	PRIMARY KEY (idpropietario), 
	CONSTRAINT ck_propietariounidad_origen CHECK (origen IN ('venta','transferencia')), 
	FOREIGN KEY(idtenant) REFERENCES tenant (idtenant), 
	FOREIGN KEY(idunidad) REFERENCES unidadproducto (idunidad), 
	FOREIGN KEY(idcliente) REFERENCES actorcadena (idactor), 
	FOREIGN KEY(idventa) REFERENCES venta (idventa), 
	FOREIGN KEY(idtransferencia) REFERENCES transferenciapropiedad (idtransferencia)
);
CREATE INDEX ix_propietariounidad_idcliente ON propietariounidad (idcliente);
CREATE INDEX ix_propietariounidad_idtenant ON propietariounidad (idtenant);
CREATE INDEX ix_propietariounidad_idunidad ON propietariounidad (idunidad);
CREATE UNIQUE INDEX uq_propietariounidad_abierto ON propietariounidad (idunidad) WHERE hasta IS NULL;

-- Nombre: reporterobo
-- Breve descripción: Reportes de robo o pérdida de dispositivos; bloquean venta y transferencia mientras estén activos (CU-044).
CREATE TABLE reporterobo (
	idreporte SERIAL NOT NULL, 
	idtenant INTEGER NOT NULL, 
	idunidad INTEGER, 
	imei VARCHAR(50), 
	numeroserie VARCHAR(100), 
	tipo VARCHAR(10) NOT NULL, 
	estado VARCHAR(12) NOT NULL, 
	fechahecho DATE NOT NULL, 
	lugar VARCHAR(150), 
	descripcion TEXT, 
	numerodenuncia VARCHAR(50), 
	idusuarioreporta INTEGER NOT NULL, 
	fechareporte TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	fecharesolucion TIMESTAMP WITHOUT TIME ZONE, 
	observacionresolucion VARCHAR(300), 
	idusuarioresuelve INTEGER, 
	PRIMARY KEY (idreporte), 
	CONSTRAINT ck_reporterobo_tipo CHECK (tipo IN ('robo','perdida')), 
	CONSTRAINT ck_reporterobo_estado CHECK (estado IN ('activo','recuperado','descartado')), 
	CONSTRAINT ck_reporterobo_identificador CHECK (idunidad IS NOT NULL OR imei IS NOT NULL OR numeroserie IS NOT NULL), 
	FOREIGN KEY(idtenant) REFERENCES tenant (idtenant), 
	FOREIGN KEY(idunidad) REFERENCES unidadproducto (idunidad), 
	FOREIGN KEY(idusuarioreporta) REFERENCES usuario (idusuario), 
	FOREIGN KEY(idusuarioresuelve) REFERENCES usuario (idusuario)
);
CREATE INDEX ix_reporterobo_idtenant ON reporterobo (idtenant);
CREATE INDEX ix_reporterobo_imei ON reporterobo (imei);
CREATE INDEX ix_reporterobo_numeroserie ON reporterobo (numeroserie);
CREATE INDEX ix_reporterobo_unidad_estado ON reporterobo (idunidad, estado);
```

---

## 5.2.1.3 Diseño de la lógica de negocio

### Reglas de negocio

**CU-041 — Gestionar Servicio Técnico y Reparaciones**

- RN-041-01. Solo se recibe en servicio técnico una unidad de la empresa del usuario en estado «vendido».
- RN-041-02. Una unidad no puede tener más de una orden abierta (estados recibido, en_diagnostico, en_reparacion o listo).
- RN-041-03. El cliente de la orden es el indicado en la solicitud o, si no se indica, el propietario actual de la unidad; debe pertenecer a la empresa.
- RN-041-04. La fecha estimada de entrega no puede ser anterior a hoy.
- RN-041-05. El código de la orden tiene la forma OS-AAAA-NNNNNN, es correlativo por empresa y año y es único dentro de la empresa.
- RN-041-06. Si la unidad tiene una garantía vigente a la fecha de ingreso, la orden se vincula a ella y queda cubierta por garantía.
- RN-041-07. Las transiciones permitidas son: recibido → en_diagnostico o rechazado; en_diagnostico → en_reparacion o rechazado; en_reparacion → listo; listo → entregado. Los estados entregado y rechazado cierran la orden.
- RN-041-08. Para salir de en_diagnostico la orden debe tener diagnóstico.
- RN-041-09. Al entregar es obligatoria la fecha de entrega, que no puede ser futura ni anterior al ingreso.
- RN-041-10. El costo al cliente es cero si la garantía cubre la reparación; en caso contrario es la suma de cantidad por costo unitario de los repuestos, o el costo indicado al cambiar de estado.
- RN-041-11. Los repuestos solo se agregan o se quitan mientras la orden está abierta; la cantidad debe ser mayor que cero y el costo unitario no negativo.
- RN-041-12. Al entregar la orden se ancla su hash en blockchain; si el anclaje falla, la orden queda entregada sin hash de transacción.
- RN-041-13. Al pasar a «listo» se notifica al cliente cuando su correo corresponde a un usuario de la empresa.
- RN-041-14. El Consumidor solo consulta las órdenes cuyo cliente es el actor con su mismo correo en la empresa.
- RN-041-15. Una unidad con orden abierta no puede transferirse (CU-043).

**CU-042 — Consultar Scorecard de Proveedores y Transportistas**

- RN-042-01. El rango de consulta es de 12 meses por defecto, la fecha inicial no puede ser posterior a la final y el rango no puede superar 36 meses.
- RN-042-02. Los proveedores son los actores de tipo PROVEEDOR_EEUU y los transportistas los de tipo TRANSPORTISTA_INTERNACIONAL de la empresa.
- RN-042-03. Puntaje del proveedor = 100 − 40 × porcentaje de recepciones parciales − 30 × porcentaje de compras con al menos una recepción rechazada − min(30, max(0, días promedio entre compra y recepción − 7) × 3), acotado entre 0 y 100.
- RN-042-04. Puntaje del transportista = 100 − 50 × (1 − porcentaje de entregas a tiempo) − min(30, retraso promedio en días × 5) − min(20, incidentes por envío × 20), acotado entre 0 y 100.
- RN-042-05. Para el proveedor se consideran las compras no canceladas y con fecha no futura, y las recepciones con fecha no anterior a la compra ni futura; las compras con fecha futura y las recepciones con fechas incoherentes se cuentan como registros excluidos.
- RN-042-06. Para el transportista se consideran los envíos entregados con fechas de salida, entrega y estimada coherentes; el resto se cuenta como registros excluidos.
- RN-042-07. Un incidente es una alerta de temperatura, humedad o vibración de una unidad del envío detectada entre la salida y la entrega del envío.
- RN-042-08. Semáforo: verde desde 80, amarillo de 60 a 79, rojo por debajo de 60 y «sin datos» cuando no hay base de cálculo.
- RN-042-09. El ranking se ordena por puntaje descendente, con los actores sin datos al final y desempate por nombre.
- RN-042-10. La tendencia mensual rellena con «sin datos» los meses sin registros del rango.
- RN-042-11. El cálculo usa consultas agregadas y no depende del número de actores.
- RN-042-12. Solo consultan los roles Super Administrador, Administrador de Empresa, Gestor de Operaciones y Auditor, y solo sobre actores de su empresa.

**CU-043 — Transferir Propiedad de un Dispositivo**

- RN-043-01. Solo se transfiere una unidad en estado «vendido» que tenga un propietario registrado.
- RN-043-02. Inicia la transferencia el propietario actual (Consumidor) o un gestor en su nombre; el cedente indicado debe ser el propietario actual.
- RN-043-03. Una unidad no puede tener más de una transferencia pendiente.
- RN-043-04. No se transfiere una unidad con reporte activo de robo o pérdida, con reparación abierta o con devolución solicitada o aprobada; las condiciones se revalidan al aceptar.
- RN-043-05. El código tiene 10 caracteres de un alfabeto sin caracteres ambiguos, es único y vence a las 72 horas.
- RN-043-06. El código solo se resuelve dentro de la empresa del receptor; fuera de ella la respuesta es 404.
- RN-043-07. Una transferencia vencida responde 410 y pasa al estado «vencida»; una transferencia que ya no está pendiente responde 409, por lo que el código es de un solo uso.
- RN-043-08. El receptor no puede ser el mismo cliente que cede la unidad.
- RN-043-09. La aceptación cierra el período del propietario anterior y abre el del nuevo en una sola transacción, con la unidad bloqueada y un único propietario vigente por unidad.
- RN-043-10. Si la unidad vendida no tiene fila de propietario, se crea a partir de su venta al iniciar la transferencia; la consulta del historial no modifica datos.
- RN-043-11. Al aceptar se ancla el hash de la transferencia en blockchain; si falla, la transferencia queda aceptada sin hash de transacción.
- RN-043-12. El receptor puede rechazar y el cedente o un gestor pueden cancelar solo transferencias pendientes; el cedente no puede rechazar su propia transferencia.
- RN-043-13. El código es visible solo para el cedente y los gestores; el Auditor ve los nombres de los propietarios enmascarados.
- RN-043-14. Se notifica al cedente cuando la transferencia es aceptada o rechazada.

**CU-044 — Gestionar Dispositivos Robados o Perdidos**

- RN-044-01. Un reporte identifica el equipo por unidad, IMEI o número de serie; se exige al menos uno.
- RN-044-02. El tipo es robo o pérdida y la fecha del hecho no puede ser futura.
- RN-044-03. Si se indica una unidad, debe existir en la empresa; si se indican IMEI o serie de una unidad registrada, el reporte se enlaza a ella.
- RN-044-04. No puede haber dos reportes activos del mismo equipo (por unidad, IMEI o número de serie).
- RN-044-05. Un reporte nace en estado «activo» y solo se resuelve una vez, como «recuperado» o «descartado», con una observación de al menos 3 caracteres.
- RN-044-06. Una unidad con reporte activo no se vende (CU-025) ni se transfiere (CU-043); la respuesta es 409.
- RN-044-07. Al registrar un reporte se notifica a los Administradores de Empresa y Gestores de Operaciones; si la notificación falla, el reporte se mantiene.
- RN-044-08. La consulta pública de autenticidad muestra el aviso del reporte activo con solo el tipo y la fecha, sin lugar, descripción ni denuncia, y deja de mostrarlo al resolver el reporte.
- RN-044-09. Cada empresa solo gestiona sus propios reportes; el aviso público considera los reportes de todas las empresas.

### Diagramas de comunicación

**CU-041 — Gestionar Servicio Técnico y Reparaciones**

1. Gestor → RepairManagementView: registrar ingreso con unidad, falla y fecha estimada.
2. RepairManagementView → RepairController: POST /repairs.
3. RepairController → OrdenServicio: crearOrden(idunidad, idcliente, descripcionfalla, fechaestimada).
4. OrdenServicio → RepairController: orden en estado «recibido» con código OS-AAAA-NNNNNN.
5. RepairController → RepairManagementView: orden registrada.
6. Gestor → RepairManagementView: pasar a siguiente estado con diagnóstico, costo o fecha de entrega.
7. RepairManagementView → RepairController: PATCH /repairs/{id}/status.
8. RepairController → OrdenServicio: cambiarEstado(estado, diagnostico, costousd, fechaentrega).
9. OrdenServicio → RepairController: orden actualizada con hash de anclaje al entregar.
10. RepairController → RepairManagementView: orden con el nuevo estado.
11. Gestor → RepairManagementView: agregar o quitar repuesto.
12. RepairManagementView → RepairController: POST /repairs/{id}/parts o DELETE /repairs/{id}/parts/{idrepuesto}.
13. RepairController → OrdenServicio: agregarRepuesto / quitarRepuesto y recálculo del costo.
14. OrdenServicio → RepairController: orden con repuestos y costo actualizados.
15. Consumidor → RepairsView (móvil): abrir «Mis Reparaciones».
16. RepairsView → RepairController: GET /repairs/mine.
17. RepairController → OrdenServicio: listarPorCliente(idcliente).
18. OrdenServicio → RepairController: órdenes del consumidor.
19. RepairController → RepairsView: lista con estado, repuestos, costo y hash.

**CU-042 — Consultar Scorecard de Proveedores y Transportistas**

1. Usuario → ScorecardView: abrir el scorecard y elegir Proveedores o Transportistas con un rango de fechas.
2. ScorecardView → ScorecardController: GET /reports/scorecard/providers o /carriers.
3. ScorecardController → ActorCadena: listarActores(tipo, q).
4. ActorCadena → ScorecardController: proveedores o transportistas de la empresa.
5. ScorecardController → ScorecardView: ranking con puntaje, semáforo, indicadores y registros excluidos.
6. Usuario → ScorecardView: seleccionar un actor.
7. ScorecardView → ScorecardController: GET /reports/scorecard/{tipo}/{idactor}.
8. ScorecardController → ActorCadena: obtenerActor(idactor).
9. ActorCadena → ScorecardController: actor y sus métricas del rango.
10. ScorecardController → ScorecardView: desglose del puntaje y tendencia mensual.

**CU-043 — Transferir Propiedad de un Dispositivo**

1. Consumidor → TransfersView (móvil): elegir uno de sus dispositivos y generar el código.
2. TransfersView → TransferController: POST /transfers.
3. TransferController → TransferenciaPropiedad: iniciarTransferencia(idunidad, nota).
4. TransferenciaPropiedad → TransferController: transferencia «pendiente» con código y vencimiento.
5. TransferController → TransfersView: código para compartir.
6. Receptor → TransfersView: ingresar el código recibido.
7. TransfersView → TransferController: GET /transfers/by-code/{codigo}.
8. TransferController → TransferenciaPropiedad: consultarPorCodigo(codigo).
9. TransferenciaPropiedad → TransferController: vista previa de la unidad.
10. Receptor → TransfersView: aceptar.
11. TransfersView → TransferController: POST /transfers/accept.
12. TransferController → TransferenciaPropiedad: aceptar(codigo) con cambio de propietario y anclaje.
13. TransferenciaPropiedad → TransferController: transferencia «aceptada» con hash.
14. TransferController → TransfersView: confirmación de la transferencia.
15. Gestor → TransferManagementView: consultar el historial de propietarios de una unidad.
16. TransferManagementView → TransferController: GET /units/{id}/owners.
17. TransferController → TransferenciaPropiedad: historialDePropietarios(idunidad).
18. TransferenciaPropiedad → TransferController: períodos de propiedad.
19. TransferController → TransferManagementView: historial cronológico.

**CU-044 — Gestionar Dispositivos Robados o Perdidos**

1. Gestor → StolenDeviceManagementView: registrar reporte con tipo, fecha y equipo.
2. StolenDeviceManagementView → StolenDeviceController: POST /stolen-devices.
3. StolenDeviceController → ReporteRobo: crearReporte(tipo, fechahecho, idunidad, imei, numeroserie).
4. ReporteRobo → StolenDeviceController: reporte «activo».
5. StolenDeviceController → StolenDeviceManagementView: reporte registrado.
6. Gestor → StolenDeviceManagementView: resolver el reporte como recuperado o descartado con observación.
7. StolenDeviceManagementView → StolenDeviceController: PATCH /stolen-devices/{id}/resolve.
8. StolenDeviceController → ReporteRobo: resolver(estado, observacion).
9. ReporteRobo → StolenDeviceController: reporte resuelto con fecha y usuario.
10. StolenDeviceController → StolenDeviceManagementView: reporte actualizado.
11. Gestor → StolenDeviceManagementView: filtrar y consultar reportes.
12. StolenDeviceManagementView → StolenDeviceController: GET /stolen-devices.
13. StolenDeviceController → ReporteRobo: listar(estado, tipo, q, desde, hasta).
14. ReporteRobo → StolenDeviceController: reportes de la empresa.
15. StolenDeviceController → StolenDeviceManagementView: lista paginada.

### Análisis de clases

**CU-041 — Gestionar Servicio Técnico y Reparaciones**

Controlador: RepairController → OrdenServicio

OrdenServicio
- +idorden: int
- +idtenant: int
- +idunidad: int
- +idgarantia: int
- +idcliente: int
- +codigoorden: string
- +fechaingreso: datetime
- +fechaestimada: datetime
- +fechaentrega: datetime
- +estado: string
- +descripcionfalla: string
- +diagnostico: string
- +costousd: decimal
- +cubiertagarantia: bool
- +txhash: string
- +payloadhash: string
- +idusuario: int
- +creadoen: datetime
- +actualizadoen: datetime

OrdenServicioRepuesto
- +idrepuesto: int
- +idorden: int
- +descripcion: string
- +numeroserierepuesto: string
- +cantidad: int
- +costounitariousd: decimal

Relaciones:
- OrdenServicio 1 — 0..* OrdenServicioRepuesto
- OrdenServicio 0..* — 1 UnidadProducto
- OrdenServicio 0..* — 0..1 GarantiaUnidad
- OrdenServicio 0..* — 0..1 ActorCadena (cliente)
- OrdenServicio 0..* — 1 User
- OrdenServicio 0..* — 1 Tenant

**CU-042 — Consultar Scorecard de Proveedores y Transportistas**

Controlador: ScorecardController → ActorCadena (el cálculo lee Compra, RecepcionCompra, Envio, EnvioUnidad, EventoUnidad y Alerta sin crear entidades nuevas)

ActorCadena
- +idactor: int
- +idtenant: int
- +nombre: string
- +razonsocial: string
- +tipoactor: string

Relaciones:
- ActorCadena (proveedor) 1 — 0..* Compra
- Compra 1 — 0..* RecepcionCompra
- ActorCadena (transportista) 1 — 0..* Envio
- Envio 1 — 0..* EnvioUnidad
- EnvioUnidad 0..* — 1 UnidadProducto
- UnidadProducto 1 — 0..* EventoUnidad
- EventoUnidad 1 — 0..* Alerta

**CU-043 — Transferir Propiedad de un Dispositivo**

Controlador: TransferController → TransferenciaPropiedad

TransferenciaPropiedad
- +idtransferencia: int
- +idtenant: int
- +idunidad: int
- +idcedente: int
- +idreceptor: int
- +codigo: string
- +estado: string
- +fechasolicitud: datetime
- +fechavencimiento: datetime
- +fecharespuesta: datetime
- +nota: string
- +txhash: string
- +payloadhash: string
- +idusuario: int
- +creadoen: datetime

PropietarioUnidad
- +idpropietario: int
- +idtenant: int
- +idunidad: int
- +idcliente: int
- +desde: datetime
- +hasta: datetime
- +origen: string
- +idventa: int
- +idtransferencia: int

Relaciones:
- TransferenciaPropiedad 0..* — 1 UnidadProducto
- TransferenciaPropiedad 0..* — 1 ActorCadena (cedente)
- TransferenciaPropiedad 0..* — 0..1 ActorCadena (receptor)
- TransferenciaPropiedad 0..* — 1 User
- TransferenciaPropiedad 0..* — 1 Tenant
- TransferenciaPropiedad 0..1 — 0..* PropietarioUnidad
- PropietarioUnidad 0..* — 1 UnidadProducto
- PropietarioUnidad 0..* — 1 ActorCadena (cliente)
- PropietarioUnidad 0..* — 0..1 Venta

**CU-044 — Gestionar Dispositivos Robados o Perdidos**

Controlador: StolenDeviceController → ReporteRobo

ReporteRobo
- +idreporte: int
- +idtenant: int
- +idunidad: int
- +imei: string
- +numeroserie: string
- +tipo: string
- +estado: string
- +fechahecho: date
- +lugar: string
- +descripcion: string
- +numerodenuncia: string
- +idusuarioreporta: int
- +fechareporte: datetime
- +fecharesolucion: datetime
- +observacionresolucion: string
- +idusuarioresuelve: int

Relaciones:
- ReporteRobo 0..* — 0..1 UnidadProducto
- ReporteRobo 0..* — 1 User (reporta)
- ReporteRobo 0..* — 0..1 User (resuelve)
- ReporteRobo 0..* — 1 Tenant

---

## 5.2.2.1. Componentes y artefactos generados

### CU-041 — Gestionar Servicio Técnico y Reparaciones

| Artefacto | Ruta | Descripción |
| :- | :- | :- |
| Migración | trazabilidad/backend/alembic/versions/e2f3a4b5c6d7_tablas_repechaje_cu041_a_cu044.py | Crea las tablas ordenservicio y ordenserviciorepuesto con sus restricciones e índices. |
| Modelo | trazabilidad/backend/app/packages/p5_comercial/models/cu041_reparaciones/orden_servicio.py | Entidades OrdenServicio y OrdenServicioRepuesto. |
| Controlador | trazabilidad/backend/app/packages/p5_comercial/controllers/cu041_reparaciones/repair_controller.py | Endpoints /repairs y /units/{id}/repairs: alta, listado, detalle, cambio de estado, repuestos, historial y reparaciones del consumidor. |
| Servicio | trazabilidad/backend/app/packages/p5_comercial/controllers/cu041_reparaciones/repair_service.py | Transiciones de estado y consulta de reparación abierta de una unidad. |
| Esquemas | trazabilidad/backend/app/packages/p5_comercial/views/cu041_reparaciones/repair_views.py | Solicitudes y respuestas Pydantic de órdenes y repuestos. |
| Router | trazabilidad/backend/app/packages/p5_comercial/router.py | Registro de los routers de reparaciones en el paquete P5. |
| Servicio compartido | trazabilidad/backend/app/services/record_notarization_service.py | Anclaje del hash de la reparación entregada con el rango de eventos reservado. |
| Servicio compartido | trazabilidad/backend/app/services/unit_ownership_service.py | Obtención del propietario actual de la unidad como cliente por defecto de la orden. |
| Servicio compartido | trazabilidad/backend/app/services/blockchain/registry_service.py | Ajuste del registro de hashes para los eventos de reparación. |
| Servicio compartido | trazabilidad/backend/app/services/push_gateway.py | Aviso al cliente cuando el equipo está listo. |
| Trazabilidad pública | trazabilidad/backend/app/packages/p4_trazabilidad/controllers/cu016_codigos_qr/public_trace_controller.py | Incorpora el evento «reparacion» a la línea de tiempo de /trace. |
| Prueba | trazabilidad/backend/tests/test_cu041_reparaciones.py | 15 pruebas de la API. |
| Modelo web | trazabilidad/frontend/src/app/models/repair.model.ts | Interfaces y etiquetas de estado de la orden. |
| Servicio web | trazabilidad/frontend/src/app/controllers/services/repair.service.ts | Consumo de los endpoints /repairs. |
| Controlador web | trazabilidad/frontend/src/app/controllers/pages/repair-management.controller.ts | Lógica de la pantalla de servicio técnico. |
| Vista web | trazabilidad/frontend/src/app/views/pages/repair-management.view.html y repair-management.view.css | Listado, formulario de ingreso y detalle de la orden. |
| Línea de tiempo web | trazabilidad/frontend/src/app/controllers/pages/traceability.controller.ts y public-trace.controller.ts | Etiqueta del evento «reparación» en la trazabilidad. |
| Rutas web | trazabilidad/frontend/src/app/app.routes.ts y controllers/pages/dashboard.controller.ts | Ruta /repairs con guard de roles y acceso desde el panel. |
| Modelo móvil | trazabilidad/mobile/lib/models/repair_model.dart | Modelo de la orden de servicio. |
| Servicio móvil | trazabilidad/mobile/lib/controllers/repair_service.dart | Consumo de GET /repairs/mine. |
| Controlador móvil | trazabilidad/mobile/lib/controllers/repair_controller.dart | Estado de la pantalla Mis Reparaciones. |
| Vista móvil | trazabilidad/mobile/lib/views/repairs_view.dart | Listado y detalle de las reparaciones del consumidor. |

### CU-042 — Consultar Scorecard de Proveedores y Transportistas

| Artefacto | Ruta | Descripción |
| :- | :- | :- |
| Controlador | trazabilidad/backend/app/packages/p7_reportes/controllers/cu042_scorecard/scorecard_controller.py | Endpoints /reports/scorecard/providers, /carriers y /{tipo}/{idactor}. |
| Servicio | trazabilidad/backend/app/packages/p7_reportes/controllers/cu042_scorecard/scorecard_service.py | Fórmulas de puntaje, semáforo y consultas agregadas. |
| Esquemas | trazabilidad/backend/app/packages/p7_reportes/views/cu042_scorecard/scorecard_views.py | Respuestas del ranking, el detalle y la tendencia. |
| Router | trazabilidad/backend/app/packages/p7_reportes/router.py | Registro del router del scorecard en el paquete P7. |
| Prueba | trazabilidad/backend/tests/test_cu042_scorecard.py | 17 pruebas de la API. |
| Modelo web | trazabilidad/frontend/src/app/models/scorecard.model.ts | Interfaces y fórmulas mostradas en pantalla. |
| Servicio web | trazabilidad/frontend/src/app/controllers/services/scorecard.service.ts | Consumo de los endpoints del scorecard. |
| Controlador web | trazabilidad/frontend/src/app/controllers/pages/scorecard.controller.ts | Lógica de pestañas, filtros, detalle y gráfico. |
| Vista web | trazabilidad/frontend/src/app/views/pages/scorecard.view.html y scorecard.view.css | Ranking con semáforo, desglose y tendencia mensual. |
| Rutas web | trazabilidad/frontend/src/app/app.routes.ts y controllers/pages/dashboard.controller.ts | Ruta /scorecard con guard de roles y acceso desde el panel. |

### CU-043 — Transferir Propiedad de un Dispositivo

| Artefacto | Ruta | Descripción |
| :- | :- | :- |
| Migración | trazabilidad/backend/alembic/versions/e2f3a4b5c6d7_tablas_repechaje_cu041_a_cu044.py | Crea las tablas transferenciapropiedad y propietariounidad. |
| Modelo | trazabilidad/backend/app/packages/p5_comercial/models/cu043_transferencias/transferencia.py | Entidades TransferenciaPropiedad y PropietarioUnidad. |
| Controlador | trazabilidad/backend/app/packages/p5_comercial/controllers/cu043_transferencias/transfer_controller.py | Endpoints /transfers y /units/{id}/owners. |
| Servicio | trazabilidad/backend/app/packages/p5_comercial/controllers/cu043_transferencias/transfer_service.py | Código de transferencia, vencimiento y validación de bloqueos. |
| Esquemas | trazabilidad/backend/app/packages/p5_comercial/views/cu043_transferencias/transfer_views.py | Solicitudes y respuestas de transferencias, propietarios y dispositivos propios. |
| Servicio compartido | trazabilidad/backend/app/services/unit_ownership_service.py | Propietario actual con inicialización desde la venta. |
| Servicio compartido | trazabilidad/backend/app/services/record_notarization_service.py | Anclaje del hash de la transferencia aceptada. |
| Trazabilidad pública | trazabilidad/backend/app/packages/p4_trazabilidad/controllers/cu016_codigos_qr/public_trace_controller.py | Incorpora el evento «transferencia» a la línea de tiempo. |
| Router | trazabilidad/backend/app/packages/p5_comercial/router.py | Registro de los routers de transferencias en el paquete P5. |
| Prueba | trazabilidad/backend/tests/test_cu043_transferencias.py | 24 pruebas de la API. |
| Prueba | trazabilidad/backend/tests/test_repechaje_integracion.py | 14 pruebas de integración entre los cuatro casos de uso y de permisos por rol. |
| Modelo web | trazabilidad/frontend/src/app/models/transfer.model.ts | Interfaces de transferencias y propietarios. |
| Servicio web | trazabilidad/frontend/src/app/controllers/services/transfer.service.ts | Consumo de los endpoints /transfers y /owners. |
| Controlador web | trazabilidad/frontend/src/app/controllers/pages/transfer-management.controller.ts | Lógica de la pantalla de transferencias. |
| Vista web | trazabilidad/frontend/src/app/views/pages/transfer-management.view.html y transfer-management.view.css | Listado, nueva transferencia e historial de propietarios. |
| Rutas web | trazabilidad/frontend/src/app/app.routes.ts y controllers/pages/dashboard.controller.ts | Ruta /transfers con guard de roles y acceso desde el panel. |
| Modelo móvil | trazabilidad/mobile/lib/models/transfer_model.dart | Modelos de transferencia y dispositivo propio. |
| Servicio móvil | trazabilidad/mobile/lib/controllers/transfer_service.dart | Consumo de /transfers y /transfers/my-devices. |
| Controlador móvil | trazabilidad/mobile/lib/controllers/transfer_controller.dart | Estado de la pantalla de transferencias. |
| Vista móvil | trazabilidad/mobile/lib/views/transfers_view.dart | Pestañas Mis transferencias y Recibir. |
| Configuración móvil | trazabilidad/mobile/lib/core/api_config.dart y views/dashboard_view.dart | Rutas de la API y tarjetas del panel del consumidor. |

### CU-044 — Gestionar Dispositivos Robados o Perdidos

| Artefacto | Ruta | Descripción |
| :- | :- | :- |
| Migración | trazabilidad/backend/alembic/versions/e2f3a4b5c6d7_tablas_repechaje_cu041_a_cu044.py | Crea la tabla reporterobo. |
| Modelo | trazabilidad/backend/app/packages/p4_trazabilidad/models/cu044_dispositivos_reportados/reporte_robo.py | Entidad ReporteRobo. |
| Controlador | trazabilidad/backend/app/packages/p4_trazabilidad/controllers/cu044_dispositivos_reportados/stolen_device_controller.py | Endpoints /stolen-devices: alta, listado, detalle, verificación y resolución. |
| Servicio | trazabilidad/backend/app/packages/p4_trazabilidad/controllers/cu044_dispositivos_reportados/stolen_device_service.py | Búsqueda del reporte activo de una unidad por id, IMEI o serie. |
| Esquemas | trazabilidad/backend/app/packages/p4_trazabilidad/views/cu044_dispositivos_reportados/stolen_device_views.py | Solicitudes, respuestas y aviso público. |
| Servicio compartido | trazabilidad/backend/app/services/unit_state_service.py | Rechazo de la venta de una unidad con reporte activo. |
| Ventas | trazabilidad/backend/app/packages/p5_comercial/controllers/cu025_ventas/sale_controller.py | Validación del reporte activo al registrar y confirmar ventas. |
| Trazabilidad pública | trazabilidad/backend/app/packages/p4_trazabilidad/controllers/cu016_codigos_qr/public_trace_controller.py y views/cu016_codigos_qr/public_trace_views.py | Campo alerta_robo con tipo y fecha en /trace. |
| Notificaciones | trazabilidad/backend/app/services/push_gateway.py | Aviso a administradores y gestores de operaciones por rol. |
| Router | trazabilidad/backend/app/packages/p4_trazabilidad/router.py | Registro del router de reportes en el paquete P4. |
| Prueba | trazabilidad/backend/tests/test_cu044_dispositivos_reportados.py | 14 pruebas de la API. |
| Prueba | trazabilidad/backend/tests/test_migracion_repechaje.py | 7 pruebas de la migración de las cinco tablas. |
| Modelo web | trazabilidad/frontend/src/app/models/stolen-device.model.ts y trace.model.ts | Interfaces del reporte y del aviso de trazabilidad. |
| Servicio web | trazabilidad/frontend/src/app/controllers/services/stolen-device.service.ts | Consumo de los endpoints /stolen-devices. |
| Controlador web | trazabilidad/frontend/src/app/controllers/pages/stolen-device-management.controller.ts | Lógica de la pantalla de reportes. |
| Vista web | trazabilidad/frontend/src/app/views/pages/stolen-device-management.view.html y stolen-device-management.view.css | Listado, nuevo reporte y resolución. |
| Alerta web | trazabilidad/frontend/src/app/views/pages/public-trace.view.html y traceability.view.html | Aviso de dispositivo reportado en la verificación y la trazabilidad. |
| Rutas web | trazabilidad/frontend/src/app/app.routes.ts y controllers/pages/dashboard.controller.ts | Ruta /stolen-devices con guard de roles y acceso desde el panel. |

---

## 5.2.3.1. Plan de pruebas (criterios de aceptación)

Las pruebas de API se ejecutaron con pytest sobre PostgreSQL. Las pruebas de interfaz web se ejecutarán manualmente sobre la compilación de Angular conectada a la API local. Las pruebas de la app móvil (Flutter) se ejecutarán en emulador o dispositivo.

**Prueba de tarea T072: Implementación de gestión de servicio técnico y reparaciones con anclaje en blockchain (API REST)**

| Caso de uso | CU-041 — Gestionar Servicio Técnico y Reparaciones |
| :-: | :-: |
| **Descripción** | Verificar que el backend registre órdenes de servicio de unidades vendidas, controle el flujo de estados, calcule el costo con repuestos y garantía, ancle la reparación entregada y respete el aislamiento entre empresas y el control de roles. |
| **Precondiciones** | a) El usuario debe estar autenticado con rol autorizado (SuperAdministrador, AdministradorEmpresa, GestorOperaciones o GestorVentasPostventa). b) Debe existir una unidad vendida de la empresa, con o sin garantía. c) La API y PostgreSQL deben estar disponibles. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Enviar POST /repairs con una unidad vendida sin garantía y con una unidad con garantía vigente. | La API responde 201 con estado «recibido» y código OS-AAAA-NNNNNN; la orden con garantía vigente queda cubierta con costo 0 y la de garantía vencida no. | Satisfactorio |
| **2** | Enviar POST /repairs con una unidad que ya tiene una orden abierta y con una unidad no vendida. | La API responde 409 para la orden duplicada y 400 para la unidad no vendida. | Satisfactorio |
| **3** | Agregar un repuesto con POST /repairs/{id}/parts y quitarlo con DELETE /repairs/{id}/parts/{idrepuesto}. | El costo al cliente se recalcula con la suma de los repuestos y se mantiene en 0 en la orden cubierta por garantía. | Satisfactorio |
| **4** | Recorrer PATCH /repairs/{id}/status por en_diagnostico, en_reparacion, listo y entregado, e intentar una transición no permitida. | La orden avanza con el diagnóstico y la fecha de entrega requeridos, la entrega queda anclada con su hash y la transición inválida responde 409. | Satisfactorio |
| **5** | Entregar una orden con la red blockchain fallando y rechazar una orden después del diagnóstico. | La orden queda entregada sin hash de transacción y el rechazo solo se acepta hasta el diagnóstico. | Satisfactorio |
| **6** | Consultar GET /repairs con filtros, GET /repairs/{id}, GET /units/{id}/repairs y GET /repairs/mine con el Consumidor. | Los filtros devuelven solo los registros correspondientes y el Consumidor ve únicamente sus órdenes y recibe el aviso de equipo listo. | Satisfactorio |
| **7** | Consultar y operar con usuarios de otra empresa, con rol Auditor, con rol Consumidor y sin token. | La API responde 404 para órdenes ajenas y 403 para los roles no autorizados; el Auditor solo consulta. | Satisfactorio |
| **Responsable** | Rios Benavides Beimar |  |  |
| **Componentes evaluados** | Backend / API REST / PostgreSQL |  |  |
| **Resultado de la prueba** | Satisfactorio |  |  |

**Prueba de tarea T073: Interfaz de gestión de servicio técnico y reparaciones (UI Angular y app móvil)**

| Caso de uso | CU-041 — Gestionar Servicio Técnico y Reparaciones |
| :-: | :-: |
| **Descripción** | Comprobar que la pantalla de servicio técnico permita registrar el ingreso, avanzar la orden y gestionar repuestos, y que la app móvil muestre las reparaciones del consumidor. |
| **Precondiciones** | a) La API local y la web de Angular deben estar en ejecución. b) Deben existir unidades vendidas. c) Para la prueba móvil debe existir un emulador o dispositivo con la app y un usuario Consumidor asociado a un cliente con reparaciones. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Ingresar a la ruta /repairs con un AdministradorEmpresa. | Se muestra «Servicio Técnico y Reparaciones (CU-041)» con el listado de órdenes y los filtros por estado, garantía, fechas y búsqueda. | Pendiente |
| **2** | Presionar «+ Nueva orden», elegir una unidad vendida, ingresar la falla y presionar «Registrar ingreso». | La orden aparece en la lista con estado «Recibido» y código OS-AAAA-NNNNNN. | Pendiente |
| **3** | Abrir la orden con «Gestionar», agregar un repuesto y presionar «Pasar a «En diagnóstico»». | El repuesto se lista, el costo se actualiza y la orden cambia de estado. | Pendiente |
| **4** | Avanzar la orden con el diagnóstico hasta «Listo» y «Entregado», indicando la fecha y hora de entrega. | La orden queda entregada y muestra el hash de registro cuando la red está disponible. | Pendiente |
| **5** | Ingresar a /repairs con un GestorVentasPostventa y con un usuario sin rol autorizado. | El Gestor de Ventas y Postventa accede a la pantalla y el guard de rol redirige al panel al usuario no autorizado. | Pendiente |
| **6** | Abrir la tarjeta «Mis Reparaciones (CU-041)» en la app Flutter con un Consumidor. | La app lista las órdenes del consumidor con su estado y permite abrir el detalle con falla, repuestos, costo y fechas. | Pendiente |
| **Responsable** | Rios Benavides Beimar |  |  |
| **Componentes evaluados** | Angular / Flutter / API REST |  |  |
| **Resultado de la prueba** | Pendiente |  |  |

**Prueba de tarea T074: Implementación del scorecard de proveedores y transportistas (API REST)**

| Caso de uso | CU-042 — Consultar Scorecard de Proveedores y Transportistas |
| :-: | :-: |
| **Descripción** | Verificar que el backend calcule los puntajes de proveedores y transportistas con las fórmulas definidas, ordene el ranking, devuelva el detalle con tendencia mensual y respete el aislamiento y los roles. |
| **Precondiciones** | a) El usuario debe estar autenticado con rol autorizado (SuperAdministrador, AdministradorEmpresa, GestorOperaciones o Auditor). b) Deben existir proveedores con compras y recepciones, y transportistas con envíos entregados. c) La API y PostgreSQL deben estar disponibles. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Consultar GET /reports/scorecard/providers con compras, recepciones parciales, rechazadas y con demora. | Cada proveedor recibe el puntaje y el semáforo calculados con la fórmula, con el porcentaje de parciales, de compras rechazadas y los días promedio de recepción. | Satisfactorio |
| **2** | Consultar el ranking con actores sin compras en el rango. | El ranking se ordena por puntaje descendente y los actores sin datos quedan al final con semáforo «sin_datos». | Satisfactorio |
| **3** | Incluir compras con fecha futura y recepciones anteriores a la compra. | Esos registros no entran al cálculo y se informan en registros_excluidos. | Satisfactorio |
| **4** | Consultar GET /reports/scorecard/carriers con entregas a tiempo, con retraso y con alertas de temperatura, humedad o vibración. | El puntaje del transportista combina las entregas a tiempo, el retraso promedio y los incidentes por envío; una entrega anterior a la salida se excluye. | Satisfactorio |
| **5** | Consultar GET /reports/scorecard/providers/{idactor} y GET /reports/scorecard/carriers/{idactor}. | El detalle incluye la tendencia mensual con los meses vacíos en «sin_datos»; un actor inexistente responde 404 y un rango inválido responde 400. | Satisfactorio |
| **6** | Consultar con usuarios de otra empresa y con los roles Gestor de Ventas y Postventa y Consumidor, y sin token. | Cada empresa solo ve sus actores; los roles no autorizados reciben 403 y sin token la API responde 401/403. | Satisfactorio |
| **7** | Medir las consultas SQL ejecutadas al listar proveedores y transportistas. | El número de consultas no depende de la cantidad de actores. | Satisfactorio |
| **Responsable** | Rios Benavides Beimar |  |  |
| **Componentes evaluados** | Backend / API REST / PostgreSQL |  |  |
| **Resultado de la prueba** | Satisfactorio |  |  |

**Prueba de tarea T075: Interfaz del scorecard de proveedores y transportistas (UI Angular)**

| Caso de uso | CU-042 — Consultar Scorecard de Proveedores y Transportistas |
| :-: | :-: |
| **Descripción** | Comprobar que la pantalla del scorecard muestre el ranking con semáforo, el desglose del puntaje, las fórmulas y la tendencia mensual, y respete el acceso por rol. |
| **Precondiciones** | a) La API local y la web de Angular deben estar en ejecución. b) Deben existir proveedores y transportistas con compras, recepciones y envíos. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Ingresar a la ruta /scorecard con un AdministradorEmpresa. | Se muestra «Scorecard de Proveedores y Transportistas (CU-042)» con las pestañas Proveedores y Transportistas y el ranking con puntaje y semáforo. | Pendiente |
| **2** | Cambiar a la pestaña Transportistas y aplicar un rango con «Desde», «Hasta» y «Aplicar». | La lista se actualiza con los transportistas del rango; «Limpiar» restablece los últimos 12 meses. | Pendiente |
| **3** | Seleccionar un proveedor de la lista. | Se abre el detalle con «Desglose del puntaje», las fórmulas aplicadas, los registros excluidos y «Tendencia mensual». | Pendiente |
| **4** | Ingresar a /scorecard con un Auditor. | El Auditor accede a la pantalla en modo de consulta. | Pendiente |
| **5** | Ingresar a /scorecard con un GestorVentasPostventa. | El guard de rol redirige al panel principal. | Pendiente |
| **Responsable** | Rios Benavides Beimar |  |  |
| **Componentes evaluados** | Angular / API REST |  |  |
| **Resultado de la prueba** | Pendiente |  |  |

**Prueba de tarea T076: Implementación de transferencia de propiedad e historial de propietarios (API REST)**

| Caso de uso | CU-043 — Transferir Propiedad de un Dispositivo |
| :-: | :-: |
| **Descripción** | Verificar que el backend genere el código de transferencia, permita aceptarla, rechazarla o cancelarla, cambie el propietario de forma atómica, aplique los bloqueos de negocio y registre el historial de propietarios con aislamiento entre empresas. |
| **Precondiciones** | a) Debe existir una unidad vendida a un cliente asociado a un usuario Consumidor. b) Debe existir un segundo Consumidor de la misma empresa como receptor. c) La API y PostgreSQL deben estar disponibles. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Enviar POST /transfers con el propietario actual y, en otra prueba, con un gestor en su nombre. | La API responde 201 con estado «pendiente» y un código de 10 caracteres; el gestor y el cedente ven el código. | Satisfactorio |
| **2** | Consultar GET /transfers/by-code/{codigo} con el receptor y aceptar con POST /transfers/accept. | La vista previa muestra la unidad; la aceptación deja la transferencia «aceptada», cierra al propietario anterior y abre al nuevo, y GET /units/{id}/owners muestra dos períodos. | Satisfactorio |
| **3** | Iniciar una transferencia de una unidad no vendida, de una unidad ajena y de una unidad con transferencia pendiente. | La API responde 409 para la unidad no vendida y la transferencia pendiente, y 403 si quien inicia no es el propietario. | Satisfactorio |
| **4** | Iniciar la transferencia de una unidad con reparación abierta, con devolución abierta o con reporte de robo activo, y activar el reporte después de generar el código. | La API responde 409 y revalida el bloqueo al aceptar. | Satisfactorio |
| **5** | Aceptar un código vencido, un código ya usado, un código inexistente, un código de otra empresa y con el mismo cliente que cede la unidad. | La API responde 410 para el vencido, 409 para el ya usado y el mismo cliente, y 404 para el inexistente y el de otra empresa. | Satisfactorio |
| **6** | Rechazar con el receptor y cancelar con el cedente con POST /transfers/{id}/reject y /cancel. | Los estados pasan a «rechazada» y «cancelada» y el cedente no puede rechazar su propia transferencia. | Satisfactorio |
| **7** | Forzar un fallo en el anclaje y consultar la trazabilidad y GET /transfers/my-devices. | La transferencia queda aceptada sin hash de transacción, aparece como evento «transferencia» y el nuevo dueño ve la unidad en sus dispositivos. | Satisfactorio |
| **8** | Consultar con roles Gestor de Operaciones, Auditor y Consumidor, con usuarios de otra empresa y sin token. | El Gestor de Operaciones no accede a /transfers, el Auditor consulta sin ver códigos y con nombres enmascarados, y cada empresa solo ve sus transferencias. | Satisfactorio |
| **Responsable** | Montaño Roca Rafael |  |  |
| **Componentes evaluados** | Backend / API REST / PostgreSQL |  |  |
| **Resultado de la prueba** | Satisfactorio |  |  |

**Prueba de tarea T077: Interfaz de transferencia de propiedad e historial de propietarios (UI Angular y app móvil)**

| Caso de uso | CU-043 — Transferir Propiedad de un Dispositivo |
| :-: | :-: |
| **Descripción** | Comprobar que la pantalla web permita iniciar, cancelar y consultar transferencias y el historial de propietarios, y que la app móvil permita al consumidor generar, compartir, aceptar y rechazar códigos. |
| **Precondiciones** | a) La API local y la web de Angular deben estar en ejecución. b) Deben existir unidades vendidas con clientes. c) Para la prueba móvil debe existir un emulador o dispositivo con la app y dos usuarios Consumidor de la misma empresa asociados a clientes. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Ingresar a la ruta /transfers con un GestorVentasPostventa. | Se muestra «Transferencia de Propiedad (CU-043)» con el listado y los filtros por estado. | Pendiente |
| **2** | Presionar «+ Nueva transferencia», buscar una unidad vendida y presionar «Generar código». | La transferencia aparece como «Pendiente» con su código y la opción «Copiar». | Pendiente |
| **3** | Presionar «Cancelar» en una transferencia pendiente. | La transferencia pasa a «Cancelada». | Pendiente |
| **4** | Presionar «Historial» en una transferencia aceptada. | Se muestra el «Historial de propietarios» con las fechas y el origen de cada propiedad. | Pendiente |
| **5** | Ingresar a /transfers con un Auditor. | El Auditor consulta el listado sin código y con nombres enmascarados. | Pendiente |
| **6** | Abrir «Transferir mi dispositivo (CU-043)» en la app Flutter con el propietario, elegir un dispositivo y generar el código. | La app muestra el código con las opciones de copiar y compartir y su vencimiento. | Pendiente |
| **7** | En la pestaña Recibir de la app con el segundo Consumidor, ingresar el código y aceptar. | La app muestra la vista previa, pide confirmación y la transferencia queda aceptada; el dispositivo aparece en los dispositivos del nuevo dueño. | Pendiente |
| **Responsable** | Montaño Roca Rafael |  |  |
| **Componentes evaluados** | Angular / Flutter / API REST |  |  |
| **Resultado de la prueba** | Pendiente |  |  |

**Prueba de tarea T078: Implementación de gestión de dispositivos robados o perdidos con bloqueo de venta y transferencia (API REST)**

| Caso de uso | CU-044 — Gestionar Dispositivos Robados o Perdidos |
| :-: | :-: |
| **Descripción** | Verificar que el backend registre y resuelva reportes de robo o pérdida, evite duplicados activos, bloquee la venta y la transferencia, muestre la alerta en la trazabilidad pública y respete el aislamiento y los roles. |
| **Precondiciones** | a) El usuario debe estar autenticado con rol autorizado (SuperAdministrador, AdministradorEmpresa, GestorOperaciones o GestorVentasPostventa). b) Debe existir una unidad disponible de la empresa. c) La API y PostgreSQL deben estar disponibles. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Enviar POST /stolen-devices con una unidad, con un IMEI de una unidad registrada y con un número de serie no registrado. | La API responde 201 con estado «activo»; el reporte por IMEI se enlaza a la unidad registrada. | Satisfactorio |
| **2** | Enviar un reporte sin identificador, con tipo inválido y con fecha futura. | La API rechaza las solicitudes con 422 y 400 respectivamente y no crea el reporte. | Satisfactorio |
| **3** | Enviar un segundo reporte activo del mismo equipo por unidad y por IMEI. | La API responde 409. | Satisfactorio |
| **4** | Consultar GET /stolen-devices con filtros, GET /stolen-devices/{id} y GET /stolen-devices/check. | La lista, el detalle y la verificación devuelven los datos y el indicador de reporte activo. | Satisfactorio |
| **5** | Resolver con PATCH /stolen-devices/{id}/resolve y volver a resolver el mismo reporte. | El reporte queda «recuperado» o «descartado» con fecha y usuario, y la segunda resolución responde 409. | Satisfactorio |
| **6** | Intentar vender una unidad con reporte activo y consultar /trace de esa unidad antes y después de resolver el reporte. | La venta responde 409 y la trazabilidad muestra alerta_robo solo con tipo y fecha mientras el reporte esté activo. | Satisfactorio |
| **7** | Verificar la notificación a los administradores al registrar el reporte. | Se genera la notificación para los Administradores de Empresa y Gestores de Operaciones. | Satisfactorio |
| **8** | Consultar con usuarios de otra empresa, con rol Auditor, con rol Consumidor y sin token. | Cada empresa solo ve sus reportes; el Auditor solo consulta y el Consumidor y quien no tiene token son rechazados. | Satisfactorio |
| **Responsable** | Montaño Roca Rafael |  |  |
| **Componentes evaluados** | Backend / API REST / PostgreSQL |  |  |
| **Resultado de la prueba** | Satisfactorio |  |  |

**Prueba de tarea T079: Interfaz de gestión de dispositivos robados o perdidos (UI Angular)**

| Caso de uso | CU-044 — Gestionar Dispositivos Robados o Perdidos |
| :-: | :-: |
| **Descripción** | Comprobar que la pantalla de reportes permita registrar y resolver reportes con sus filtros, que la verificación pública muestre la alerta y que el acceso respete los roles. |
| **Precondiciones** | a) La API local y la web de Angular deben estar en ejecución. b) Deben existir unidades registradas. |

Pasos de prueba y criterios de aceptación

| **Paso** | **Acción** | **Resultado esperado** | **Estado (Satisfactorio / Fallido / Pendiente)** |
| :-: | :-: | :-: | :-: |
| **1** | Ingresar a la ruta /stolen-devices con un AdministradorEmpresa. | Se muestra «Dispositivos Robados o Perdidos (CU-044)» con el listado y los filtros por estado, tipo y búsqueda. | Pendiente |
| **2** | Presionar «+ Nuevo reporte», elegir el tipo, la fecha, «Unidad registrada» y una unidad, y presionar «Registrar reporte». | El reporte aparece en la lista con estado «Activo». | Pendiente |
| **3** | Registrar un reporte con «IMEI / Serie (no registrado)». | El reporte se registra con el IMEI o la serie ingresados. | Pendiente |
| **4** | Abrir la consulta pública de trazabilidad de la unidad reportada. | Se muestra el aviso de dispositivo reportado con el tipo y la fecha, sin lugar ni número de denuncia. | Pendiente |
| **5** | Presionar «Resolver», elegir «Recuperado», ingresar la observación y presionar «Confirmar». | El reporte pasa a «Recuperado» y la consulta pública deja de mostrar el aviso. | Pendiente |
| **6** | Ingresar a /stolen-devices con un Auditor y con un Consumidor. | El Auditor consulta sin las acciones de registro y resolución, y el guard de rol redirige al panel al Consumidor. | Pendiente |
| **Responsable** | Montaño Roca Rafael |  |  |
| **Componentes evaluados** | Angular / API REST |  |  |
| **Resultado de la prueba** | Pendiente |  |  |

---

## 5.2.3.2. Reporte de prueba

| **ID / CU** | **Tarea** | **Tipo de prueba** | **Componentes evaluados** | **Resultado registrado** |
| :-: | :-: | :-: | :-: | :-: |
| T072 (CU-041) | Implementación de gestión de servicio técnico y reparaciones con anclaje en blockchain (API REST) | Automatizada (pytest) | Backend / API REST / PostgreSQL | Satisfactorio. Evidencia: test\_cu041\_reparaciones.py (15 pruebas). |
| T073 (CU-041) | Interfaz de gestión de servicio técnico y reparaciones (UI Angular y app móvil) | Funcional (manual) | Angular / Flutter / API REST | Pendiente. Evidencia: Prueba manual en Angular (pasos 1 a 5) y en la app móvil (paso 6). |
| T074 (CU-042) | Implementación del scorecard de proveedores y transportistas (API REST) | Automatizada (pytest) | Backend / API REST / PostgreSQL | Satisfactorio. Evidencia: test\_cu042\_scorecard.py (17 pruebas). |
| T075 (CU-042) | Interfaz del scorecard de proveedores y transportistas (UI Angular) | Funcional (manual) | Angular / API REST | Pendiente. Evidencia: Prueba manual en Angular (pasos 1 a 5). |
| T076 (CU-043) | Implementación de transferencia de propiedad e historial de propietarios (API REST) | Automatizada (pytest) | Backend / API REST / PostgreSQL | Satisfactorio. Evidencia: test\_cu043\_transferencias.py (24 pruebas) y test\_repechaje\_integracion.py (14 pruebas). |
| T077 (CU-043) | Interfaz de transferencia de propiedad e historial de propietarios (UI Angular y app móvil) | Funcional (manual) | Angular / Flutter / API REST | Pendiente. Evidencia: Prueba manual en Angular (pasos 1 a 5) y en la app móvil (pasos 6 y 7). |
| T078 (CU-044) | Implementación de gestión de dispositivos robados o perdidos con bloqueo de venta y transferencia (API REST) | Automatizada (pytest) | Backend / API REST / PostgreSQL | Satisfactorio. Evidencia: test\_cu044\_dispositivos\_reportados.py (14 pruebas) y test\_migracion\_repechaje.py (7 pruebas). |
| T079 (CU-044) | Interfaz de gestión de dispositivos robados o perdidos (UI Angular) | Funcional (manual) | Angular / API REST | Pendiente. Evidencia: Prueba manual en Angular (pasos 1 a 6). |
