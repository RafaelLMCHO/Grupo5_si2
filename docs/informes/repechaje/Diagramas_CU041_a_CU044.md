# Diagramas — CU-041 a CU-044

## CU-041 — Gestionar Servicio Técnico y Reparaciones

### Diagrama de secuencia — flujo principal (registrar, avanzar y entregar)

```plantuml
@startuml
actor "Gestor" as U
participant "RepairManagementView" as V
participant "RepairController" as C
entity "OrdenServicio" as E
participant "BlockchainRegistryService" as B

U -> V: Registrar ingreso (unidad, falla, fecha estimada)
V -> C: POST /repairs
C -> E: crearOrden(idunidad, idcliente, descripcionfalla)
E --> C: orden «recibido» OS-AAAA-NNNNNN
C --> V: 201 orden registrada
U -> V: Pasar a «en diagnóstico»
V -> C: PATCH /repairs/{id}/status
C -> E: cambiarEstado("en_diagnostico")
E --> C: orden actualizada
C --> V: 200 orden
U -> V: Agregar repuesto
V -> C: POST /repairs/{id}/parts
C -> E: agregarRepuesto(descripcion, cantidad, costounitariousd)
E --> C: orden con costo recalculado
C --> V: 201 orden
U -> V: Pasar a «en reparación», «listo» y «entregado»
V -> C: PATCH /repairs/{id}/status (estado, diagnostico, fechaentrega)
C -> E: cambiarEstado("entregado")
E --> C: orden «entregado»
C -> B: anchor_hash(hash de la orden)
B --> C: txhash
C -> E: guardar payloadhash y txhash
C --> V: 200 orden entregada
@enduml
```

### Diagrama de secuencia — flujo de excepción (transición no permitida y unidad con orden abierta)

```plantuml
@startuml
actor "Gestor" as U
participant "RepairManagementView" as V
participant "RepairController" as C
entity "OrdenServicio" as E

U -> V: Registrar ingreso de una unidad con orden abierta
V -> C: POST /repairs
C -> E: buscarOrdenAbierta(idunidad)
E --> C: orden abierta existente
C --> V: 409 La unidad ya tiene una orden de servicio abierta
U -> V: Pasar de «recibido» a «listo»
V -> C: PATCH /repairs/{id}/status (estado = "listo")
C -> E: validarTransicion("recibido", "listo")
E --> C: transición no permitida
C --> V: 409 No se puede pasar de 'recibido' a 'listo'
@enduml
```

### Diagrama de estado

```plantuml
@startuml
[*] --> recibido : POST /repairs
recibido --> en_diagnostico : PATCH status
recibido --> rechazado : PATCH status
en_diagnostico --> en_reparacion : PATCH status (con diagnóstico)
en_diagnostico --> rechazado : PATCH status
en_reparacion --> listo : PATCH status
listo --> entregado : PATCH status (con fecha de entrega)
entregado --> [*]
rechazado --> [*]
@enduml
```

### Diagrama de comunicación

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

### Análisis de clases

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

---

## CU-042 — Consultar Scorecard de Proveedores y Transportistas

### Diagrama de secuencia — flujo principal (ranking y detalle)

```plantuml
@startuml
actor "Usuario" as U
participant "ScorecardView" as V
participant "ScorecardController" as C
entity "ActorCadena" as A
participant "ScorecardService" as S

U -> V: Abrir Proveedores con rango de fechas
V -> C: GET /reports/scorecard/providers?desde&hasta
C -> A: listarActores(tipo = PROVEEDOR_EEUU, q)
A --> C: proveedores de la empresa
C -> S: metricasProveedores(consulta agregada de compras y recepciones)
S --> C: métricas por proveedor
C -> S: puntaje y semáforo de cada proveedor
S --> C: items ordenados por puntaje
C --> V: 200 ranking con registros_excluidos
U -> V: Seleccionar un proveedor
V -> C: GET /reports/scorecard/providers/{idactor}
C -> A: listarActores(idactor)
A --> C: proveedor
C -> S: métricas totales y por mes
S --> C: métricas y tendencia
C --> V: 200 detalle con tendencia mensual
@enduml
```

### Diagrama de secuencia — flujo de excepción (rango inválido y actor inexistente)

```plantuml
@startuml
actor "Usuario" as U
participant "ScorecardView" as V
participant "ScorecardController" as C
entity "ActorCadena" as A

U -> V: Aplicar rango con «desde» posterior a «hasta»
V -> C: GET /reports/scorecard/carriers?desde&hasta
C --> V: 400 La fecha 'desde' no puede ser posterior a 'hasta'
U -> V: Abrir el detalle de un actor de otra empresa
V -> C: GET /reports/scorecard/carriers/{idactor}
C -> A: listarActores(idactor, idtenant)
A --> C: sin resultados
C --> V: 404 Actor no encontrado
@enduml
```

### Diagrama de estado

```plantuml
@startuml
[*] --> sin_datos : sin compras ni envíos válidos en el rango
[*] --> verde : puntaje >= 80
[*] --> amarillo : puntaje entre 60 y 79
[*] --> rojo : puntaje < 60
verde --> amarillo : el puntaje baja de 80
verde --> rojo : el puntaje baja de 60
amarillo --> verde : el puntaje sube a 80 o más
amarillo --> rojo : el puntaje baja de 60
rojo --> amarillo : el puntaje sube a 60 o más
rojo --> verde : el puntaje sube a 80 o más
verde --> sin_datos : no hay registros válidos
amarillo --> sin_datos : no hay registros válidos
rojo --> sin_datos : no hay registros válidos
sin_datos --> verde : aparecen registros con puntaje >= 80
sin_datos --> amarillo : aparecen registros con puntaje de 60 a 79
sin_datos --> rojo : aparecen registros con puntaje < 60
@enduml
```

### Diagrama de comunicación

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

### Análisis de clases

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

---

## CU-043 — Transferir Propiedad de un Dispositivo

### Diagrama de secuencia — flujo principal (generar código y aceptar)

```plantuml
@startuml
actor "Propietario" as P
actor "Receptor" as R
participant "TransfersView" as V
participant "TransferController" as C
entity "TransferenciaPropiedad" as T
entity "PropietarioUnidad" as O
participant "BlockchainRegistryService" as B

P -> V: Elegir dispositivo y generar código
V -> C: POST /transfers
C -> T: iniciarTransferencia(idunidad, nota)
T --> C: transferencia «pendiente» (código, vencimiento 72 h)
C --> V: 201 código para compartir
P -> R: Compartir el código
R -> V: Ingresar el código
V -> C: GET /transfers/by-code/{codigo}
C -> T: consultarPorCodigo(codigo, idtenant)
T --> C: vista previa de la unidad
C --> V: 200 vista previa
R -> V: Aceptar
V -> C: POST /transfers/accept
C -> T: aceptar(codigo)
T -> O: cerrar período vigente y abrir el del receptor
O --> T: nuevo propietario vigente
T --> C: transferencia «aceptada»
C -> B: anchor_hash(hash de la transferencia)
B --> C: txhash
C --> V: 200 transferencia aceptada
@enduml
```

### Diagrama de secuencia — flujo de excepción (código vencido y unidad bloqueada)

```plantuml
@startuml
actor "Receptor" as R
actor "Propietario" as P
participant "TransfersView" as V
participant "TransferController" as C
entity "TransferenciaPropiedad" as T

R -> V: Aceptar con un código vencido
V -> C: POST /transfers/accept
C -> T: aceptar(codigo)
T --> C: fechavencimiento anterior a la fecha actual
C -> T: marcar «vencida»
C --> V: 410 El código de transferencia venció
P -> V: Generar código de una unidad con reparación abierta
V -> C: POST /transfers
C -> T: validarUnidadTransferible(unidad)
T --> C: reparación abierta o reporte de robo activo
C --> V: 409 La unidad no se puede transferir
@enduml
```

### Diagrama de estado

```plantuml
@startuml
[*] --> pendiente : POST /transfers
pendiente --> aceptada : POST /transfers/accept
pendiente --> rechazada : POST /transfers/{id}/reject
pendiente --> cancelada : POST /transfers/{id}/cancel
pendiente --> vencida : pasan 72 horas sin respuesta
aceptada --> [*]
rechazada --> [*]
cancelada --> [*]
vencida --> [*]
@enduml
```

### Diagrama de comunicación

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

### Análisis de clases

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

---

## CU-044 — Gestionar Dispositivos Robados o Perdidos

### Diagrama de secuencia — flujo principal (reportar, bloquear y resolver)

```plantuml
@startuml
actor "Gestor" as U
participant "StolenDeviceManagementView" as V
participant "StolenDeviceController" as C
entity "ReporteRobo" as E
participant "PushGateway" as N

U -> V: Registrar reporte (tipo, fecha, unidad o IMEI)
V -> C: POST /stolen-devices
C -> E: crearReporte(tipo, fechahecho, idunidad, imei, numeroserie)
E --> C: reporte «activo»
C -> N: notificar a Administradores y Gestores de Operaciones
C --> V: 201 reporte registrado
U -> V: Resolver como «recuperado» con observación
V -> C: PATCH /stolen-devices/{id}/resolve
C -> E: resolver(estado, observacion)
E --> C: reporte «recuperado» con fecha y usuario
C --> V: 200 reporte resuelto
@enduml
```

### Diagrama de secuencia — flujo de excepción (duplicado activo y venta bloqueada)

```plantuml
@startuml
actor "Gestor" as U
participant "StolenDeviceManagementView" as V
participant "StolenDeviceController" as C
entity "ReporteRobo" as E
participant "SaleController" as S

U -> V: Registrar un reporte de un equipo con reporte activo
V -> C: POST /stolen-devices
C -> E: buscarReporteActivo(idunidad, imei, numeroserie)
E --> C: reporte activo existente
C --> V: 409 Este dispositivo ya tiene un reporte activo
U -> S: Vender una unidad con reporte activo
S -> E: unidadTieneReporteActivo(unidad)
E --> S: verdadero
S --> U: 409 La unidad está reportada como robada o perdida
@enduml
```

### Diagrama de estado

```plantuml
@startuml
[*] --> activo : POST /stolen-devices
activo --> recuperado : PATCH resolve (estado = recuperado)
activo --> descartado : PATCH resolve (estado = descartado)
recuperado --> [*]
descartado --> [*]
@enduml
```

### Diagrama de comunicación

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

## Diagrama de datos de las cinco tablas nuevas

```plantuml
@startuml
entity tenant { * idtenant : int <<PK>> }
entity usuario { * idusuario : int <<PK>> }
entity actorcadena { * idactor : int <<PK>> }
entity unidadproducto { * idunidad : int <<PK>> }
entity garantiaunidad { * idgarantia : int <<PK>> }
entity venta { * idventa : int <<PK>> }

entity ordenservicio {
  * idorden : serial <<PK>>
  --
  * idtenant : int <<FK>>
  * idunidad : int <<FK>>
  idgarantia : int <<FK>>
  idcliente : int <<FK>>
  * codigoorden : varchar(30)
  * fechaingreso : timestamp
  fechaestimada : timestamp
  fechaentrega : timestamp
  * estado : varchar(20)
  * descripcionfalla : text
  diagnostico : text
  * costousd : numeric(10,2)
  * cubiertagarantia : boolean
  txhash : varchar(100)
  payloadhash : varchar(100)
  * idusuario : int <<FK>>
  * creadoen : timestamp
  * actualizadoen : timestamp
}

entity ordenserviciorepuesto {
  * idrepuesto : serial <<PK>>
  --
  * idorden : int <<FK>>
  * descripcion : varchar(150)
  numeroserierepuesto : varchar(100)
  * cantidad : int
  * costounitariousd : numeric(10,2)
}

entity transferenciapropiedad {
  * idtransferencia : serial <<PK>>
  --
  * idtenant : int <<FK>>
  * idunidad : int <<FK>>
  * idcedente : int <<FK>>
  idreceptor : int <<FK>>
  * codigo : varchar(12)
  * estado : varchar(15)
  * fechasolicitud : timestamp
  * fechavencimiento : timestamp
  fecharespuesta : timestamp
  nota : varchar(200)
  txhash : varchar(100)
  payloadhash : varchar(100)
  * idusuario : int <<FK>>
  * creadoen : timestamp
}

entity propietariounidad {
  * idpropietario : serial <<PK>>
  --
  * idtenant : int <<FK>>
  * idunidad : int <<FK>>
  * idcliente : int <<FK>>
  * desde : timestamp
  hasta : timestamp
  * origen : varchar(15)
  idventa : int <<FK>>
  idtransferencia : int <<FK>>
}

entity reporterobo {
  * idreporte : serial <<PK>>
  --
  * idtenant : int <<FK>>
  idunidad : int <<FK>>
  imei : varchar(50)
  numeroserie : varchar(100)
  * tipo : varchar(10)
  * estado : varchar(12)
  * fechahecho : date
  lugar : varchar(150)
  descripcion : text
  numerodenuncia : varchar(50)
  * idusuarioreporta : int <<FK>>
  * fechareporte : timestamp
  fecharesolucion : timestamp
  observacionresolucion : varchar(300)
  idusuarioresuelve : int <<FK>>
}

tenant ||--o{ ordenservicio
tenant ||--o{ transferenciapropiedad
tenant ||--o{ propietariounidad
tenant ||--o{ reporterobo
unidadproducto ||--o{ ordenservicio
unidadproducto ||--o{ transferenciapropiedad
unidadproducto ||--o{ propietariounidad
unidadproducto |o--o{ reporterobo
garantiaunidad |o--o{ ordenservicio
actorcadena |o--o{ ordenservicio : cliente
actorcadena ||--o{ transferenciapropiedad : cedente
actorcadena |o--o{ transferenciapropiedad : receptor
actorcadena ||--o{ propietariounidad : cliente
usuario ||--o{ ordenservicio
usuario ||--o{ transferenciapropiedad
usuario ||--o{ reporterobo : reporta
usuario |o--o{ reporterobo : resuelve
venta |o--o{ propietariounidad
transferenciapropiedad |o--o{ propietariounidad
ordenservicio ||--o{ ordenserviciorepuesto
@enduml
```
