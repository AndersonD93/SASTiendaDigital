# Reglas de negocio — u1-tenants (TenantComponent)

> Fase: Construction / Functional Design (Bolt 1). Unidad: `u1-tenants`.
> El bloque YAML es la **fuente de verdad**; la tabla resumen se deriva de él.
> Formato de id: `BR{grupo}.{seq}`. Grupos: BR1 (ciclo de vida/activación), BR2 (publicación), BR3 (subdominio), BR4 (tributario), BR5 (suscripción), BR6 (auditoría/autorización), BR7 (configuración básica), BR8 (registro coordinado).

## Fuente de verdad (source-of-truth)

```yaml
rules:
  # --- BR1: ciclo de vida / activación ---
  - id: BR1.1
    statement: "Una tienda recién creada queda en activationState=pending_activation."
    category: constraint
    applies_to: Store
    trigger: "createStore (registro)"
    logic: "AL crear la Store, ESTABLECER activationState=pending_activation; la identidad Owner/Admin puede autenticarse y configurar, pero la tienda no puede publicar ni operar comercialmente."
    violation_behaviour: "rechazar la creación si se intenta un estado inicial distinto."
    source: FR1.6 / AC1.1.4

  - id: BR1.2
    statement: "Solo el super-admin transiciona la activación del tenant."
    category: authorization
    applies_to: Store.activationState
    trigger: "activate | suspend | reactivate"
    logic: "SI el contexto no es super_admin, ENTONCES rechazar (403) la transición de activationState."
    violation_behaviour: "403 (envelope de error uniforme)."
    source: US1.4 / US7.2 / AC2.1.5

  - id: BR1.3
    statement: "Transiciones de activación válidas: pending_activation→active; active→suspended; suspended→active."
    category: constraint
    applies_to: Store.activationState
    trigger: "activate | suspend | reactivate"
    logic: "PERMITIR solo las transiciones del conjunto {pending_activation->active, active->suspended, suspended->active}; cualquier otra es inválida (incluye pending_activation->suspended, que no está permitida)."
    violation_behaviour: "409 conflicto de estado (envelope uniforme)."
    source: US1.4 / US7.2

  - id: BR1.4
    statement: "La activación habilita la operación y arranca el cronómetro de publicación (<15 min)."
    category: policy
    applies_to: Store
    trigger: "activate"
    logic: "AL pasar a active, HABILITAR la operación del Owner/Admin y PERSISTIR activatedAt; el criterio de 'publicar en <15 min' (NFR9.1) se mide desde activatedAt (punto de observación). El umbral exacto y su medición se afinan en NFR Design."
    violation_behaviour: "n/a (regla de habilitación)."
    source: AC1.4.1 / NFR9.1 / review-01 (F-Minor BR1.4)

  - id: BR1.5
    statement: "La reactivación conserva el publicationState previo."
    category: constraint
    applies_to: Store
    trigger: "reactivate (suspended->active)"
    logic: "AL reactivar, NO modificar publicationState: una tienda que estaba unpublished sigue unpublished; una que estaba published vuelve a operar públicamente."
    violation_behaviour: "n/a."
    source: Q1 (decisión) / US7.2

  # --- BR2: publicación ---
  - id: BR2.1
    statement: "La publicación es una acción explícita del Owner/Admin; no es consecuencia automática de la activación."
    category: constraint
    applies_to: Store.publicationState
    trigger: "publish"
    logic: "El cambio a published requiere una acción explícita de publicación; activar la tienda NO la publica."
    violation_behaviour: "n/a."
    source: US3.2 / Q2

  - id: BR2.2
    statement: "Solo se puede publicar una tienda active."
    category: validation
    applies_to: Store.publicationState
    trigger: "publish"
    logic: "SI activationState != active, ENTONCES rechazar la transición a published."
    violation_behaviour: "409/422 (no publicable por estado)."
    source: US3.2 / AC3.2.1 / Q2

  - id: BR2.3
    statement: "Requisitos de contenido mínimo para publicar los compone la capa de coordinación."
    category: policy
    applies_to: "publish (flujo)"
    trigger: "publish"
    logic: "ANTES de pedir a u1 el cambio a published, u7-admin verifica por contrato: ≥1 categoría válida, ≥1 producto activo con disponibilidad de inventario, y configuración tributaria aplicable (BR4.4). u1 valida al menos que la tienda esté active (BR2.2)."
    violation_behaviour: "la coordinación devuelve qué falta y no solicita la publicación (AC3.2.2)."
    source: US3.2 / AC3.2.1 / AC3.2.2 / Q2

  - id: BR2.4
    statement: "Una tienda suspendida no opera públicamente aunque conserve published."
    category: constraint
    applies_to: Store
    trigger: "lectura pública / resolución por subdominio"
    logic: "SI activationState=suspended, ENTONCES el storefront no expone la tienda como operativa y muestra un aviso coherente, independientemente de publicationState. Para que el consumidor público pueda aplicar esta regla, u1 expone por C2 (getStore) y C9 (lectura pública) tanto activationState como un indicador operativo derivado operational = (activationState=active AND publicationState=published); el consumidor usa operational para decidir si opera la tienda y activationState para el aviso coherente."
    violation_behaviour: "no exponer catálogo/checkout operativo (lo aplica el consumidor público con activationState + operational que u1 expone por C2/C9)."
    source: AC1.3.2 / US7.2 / Q2 / review-01 (F-Minor BR2.4)

  # --- BR3: subdominio ---
  - id: BR3.1
    statement: "El subdominio se genera automáticamente a partir del nombre (slug normalizado)."
    category: calculation
    applies_to: Store.subdomain
    trigger: "createStore"
    logic: "DERIVAR un slug del name: minúsculas, alfanumérico y guiones, sin espacios/acentos/caracteres especiales, longitud 3..63, sin palabras reservadas."
    violation_behaviour: "si el slug base es inválido tras normalizar, generar un candidato alternativo válido."
    source: AC1.1.2 / Q3

  - id: BR3.2
    statement: "La asignación del subdominio es una reserva atómica con unicidad global garantizada."
    category: constraint
    applies_to: Store.subdomain
    trigger: "createStore"
    logic: "RESERVAR el subdominio con una operación atómica 'crear solo si no existe' sobre la clave de unicidad; ante concurrencia, exactamente una solicitud obtiene un subdominio dado."
    violation_behaviour: "si la clave ya existe, tratar como colisión (BR3.3)."
    source: AC1.1.3 / Q4

  - id: BR3.3
    statement: "Ante colisión de subdominio, se genera un candidato alternativo con sufijo y se reintenta."
    category: policy
    applies_to: Store.subdomain
    trigger: "colisión en la reserva atómica"
    logic: "SI la reserva falla por colisión, GENERAR un candidato con sufijo incremental (slug, slug-2, slug-3, ...) y reintentar hasta N veces; SI se agotan los reintentos, devolver un error controlado que permita reintentar el registro."
    violation_behaviour: "error controlado (envelope uniforme) tras agotar reintentos."
    source: AC1.1.3 / Q3 / Q4

  - id: BR3.4
    statement: "El subdominio es inmutable tras la creación."
    category: constraint
    applies_to: Store.subdomain
    trigger: "updateStore / cambio de name"
    logic: "Cambiar el name comercial NO modifica el subdominio ya asignado; el subdominio no se actualiza automáticamente ni se permite cambiarlo en el MVP."
    violation_behaviour: "rechazar cualquier intento de modificar subdomain."
    source: Q3

  # --- BR4: tributario ---
  - id: BR4.1
    statement: "Resolución del impuesto por línea en cascada producto→categoría, sin acumulación."
    category: calculation
    applies_to: "resolución tributaria (C2)"
    trigger: "getTaxConfig / cálculo de impuesto de línea"
    logic: "PARA una línea de producto: (1) SI existe TaxConfig scope=product para ese productId, USAR esa; (2) SI NO, SI existe TaxConfig scope=category para su categoría, USAR esa; nunca sumar ambos niveles."
    violation_behaviour: "n/a (regla de resolución)."
    source: AC5.2.3 / AC5.2.4 / Q5

  - id: BR4.2
    statement: "La exención es explícita y produce tasa efectiva 0%."
    category: calculation
    applies_to: TaxConfig
    trigger: "resolución tributaria"
    logic: "SI la TaxConfig aplicable tiene isExempt=true, ENTONCES la tasa efectiva es 0%, independientemente de ratePercent."
    violation_behaviour: "n/a."
    source: AC5.2.4 / Q5

  - id: BR4.3
    statement: "No existe tasa tributaria implícita por defecto."
    category: constraint
    applies_to: "resolución tributaria"
    trigger: "resolución tributaria sin regla aplicable"
    logic: "SI no hay TaxConfig de producto ni de categoría aplicable, NO asumir 0% ni ninguna tasa implícita; es un error de configuración (BR4.4)."
    violation_behaviour: "marcar error de configuración; no calcular con una tasa inventada."
    source: Q6

  - id: BR4.4
    statement: "La ausencia de regla tributaria aplicable bloquea publicación y checkout."
    category: validation
    applies_to: "publish / checkout (precondición tributaria)"
    trigger: "publish | checkout"
    logic: "SI algún producto publicable/comprable carece de TaxConfig aplicable (propia o de su categoría), ENTONCES impedir la publicación inicial y el checkout hasta que el Owner/Admin complete la configuración; identificar los productos/categorías sin regla y devolver un error claro."
    violation_behaviour: "409/422 con detalle de qué falta; no publicar ni procesar checkout."
    source: Q6 / US3.2

  - id: BR4.5
    statement: "Unicidad de la regla tributaria por objetivo."
    category: constraint
    applies_to: TaxConfig
    trigger: "crear/actualizar TaxConfig"
    logic: "A lo sumo una TaxConfig por (storeId, scope, scopeRef); una segunda para el mismo objetivo actualiza en lugar de duplicar."
    violation_behaviour: "409 conflicto / upsert según diseño."
    source: Q5 / entities.md

  # --- BR5: suscripción ---
  - id: BR5.1
    statement: "Plan y estado de pago los registra solo el super-admin."
    category: authorization
    applies_to: Subscription
    trigger: "registrar/actualizar plan o paymentStatus"
    logic: "SI el contexto no es super_admin, ENTONCES rechazar (403) la lectura y escritura de Subscription."
    violation_behaviour: "403."
    source: US1.3 / AC1.3.1

  - id: BR5.2
    statement: "La suscripción es visible solo para el super-admin."
    category: authorization
    applies_to: Subscription
    trigger: "consulta de Subscription"
    logic: "NO exponer plan/paymentStatus en storefront ni interfaces públicas; solo el super_admin los consulta."
    violation_behaviour: "no incluir en respuestas públicas; 403 para otros roles."
    source: AC1.3.1

  - id: BR5.3
    statement: "paymentStatus=overdue no suspende automáticamente."
    category: policy
    applies_to: "Subscription.paymentStatus / Store.activationState"
    trigger: "registrar paymentStatus=overdue"
    logic: "Registrar overdue NO cambia activationState; la suspensión es una decisión manual separada del super-admin (BR1.2/BR1.3)."
    violation_behaviour: "n/a."
    source: AC1.3.2 / Q7

  - id: BR5.4
    statement: "plan pertenece al catálogo fijo {free, basic, pro}."
    category: validation
    applies_to: Subscription.plan
    trigger: "registrar/actualizar plan"
    logic: "SI plan no está en {free, basic, pro}, ENTONCES rechazar."
    violation_behaviour: "422."
    source: Q7

  # --- BR6: auditoría / autorización en el límite ---
  - id: BR6.1
    statement: "Toda operación global del super-admin se audita."
    category: policy
    applies_to: "operaciones de ciclo de vida de u1 (crear/activar/suspender/reactivar, plan/estado de pago)"
    trigger: "cualquier operación global del super-admin"
    logic: "REGISTRAR un evento de auditoría con: identidad del super-admin, acción, storeId, timestamp, valor anterior→nuevo (cuando aplique) y resultado."
    violation_behaviour: "la operación no se considera completa sin su registro de auditoría."
    source: US2.4 / AC2.1.5 / Q8 / team.md (soporte auditado)

  - id: BR6.2
    statement: "La auditoría no registra secretos ni PII innecesaria y es resistente a manipulación."
    category: constraint
    applies_to: "registro de auditoría"
    trigger: "escritura de auditoría"
    logic: "NO incluir contraseñas, credenciales, secretos ni datos personales innecesarios; el registro debe ser trazable y protegido contra modificaciones no autorizadas."
    violation_behaviour: "rechazar/no persistir un registro que incumpla."
    source: project.md (NEVER PII/secretos en logs) / Q8

  - id: BR6.3
    statement: "u1 confía en el contexto de autorización resuelto en el límite (ADR-008)."
    category: authorization
    applies_to: "todas las operaciones de u1"
    trigger: "entrada de cualquier operación"
    logic: "u1 valida en su límite que el contexto (resuelto por u2-auth) tenga el rol requerido (super_admin u owner_admin según la operación) y el tenantId; NO re-implementa autenticación ni llama a u2 para autorizar; tenantId del contexto, nunca del cuerpo."
    violation_behaviour: "401/403 según corresponda."
    source: ADR-008 / AC2.1.3 / team.md (boundary validation)

  # --- BR7: configuración básica ---
  - id: BR7.1
    statement: "Validaciones de dominio de la configuración básica en backend."
    category: validation
    applies_to: Store
    trigger: "createStore / updateStore"
    logic: "VALIDAR: name requerido (1..120); currency requerido y de un conjunto ISO-4217 soportado (COP prioritario); contact con formato válido según tipo; logoRef como referencia a object-store (no binario); brandColors en formato de color válido. Las validaciones corren en backend, no solo en la UI."
    violation_behaviour: "400/422 con detalle por campo (envelope uniforme)."
    source: US1.2 / AC1.2.1 / AC1.2.2 / Q9

  - id: BR7.2
    statement: "La moneda es inmutable una vez la tienda tiene órdenes."
    category: constraint
    applies_to: Store.currency
    trigger: "updateStore (cambio de currency)"
    logic: "u1 NO consulta a u5-orders (no existe contrato u1->u5 y el grafo es acíclico con Tenant como raíz). La señal 'la tienda tiene >=1 orden' la aporta la capa de coordinación (u7-admin / borde), que la resuelve consultando a u5-orders por su contrato y la pasa a u1 como un hecho ya resuelto (p. ej. una bandera hasOrders en la solicitud de updateStore). SI esa señal indica que la tienda tiene órdenes, ENTONCES u1 rechaza el cambio de currency; si no, lo permite. Mientras la coordinación no provea la señal, u1 adopta el valor seguro (tratar como 'tiene órdenes' y bloquear el cambio) para no corromper el snapshot."
    violation_behaviour: "409 conflicto (moneda bloqueada por existencia de órdenes)."
    source: AC5.2.5 / Q9 / review-01 (F-Major BR7.2)

  # --- BR8: registro coordinado tienda↔identidad ---
  - id: BR8.1
    statement: "u1 crea la Store pero no crea identidades."
    category: constraint
    applies_to: "createStore"
    trigger: "registro"
    logic: "u1 crea la Store (storeId, subdominio reservado, activationState=pending_activation, publicationState=unpublished); la identidad Owner/Admin la crea u2-auth asociada a ese storeId. u1 NO crea identidades ni llama síncronamente a u2 para autenticar/autorizar."
    violation_behaviour: "n/a (separación de responsabilidades)."
    source: US1.1 / ADR-008 / Q10

  - id: BR8.2
    statement: "El registro tolera fallo parcial y es reintentable idempotentemente."
    category: policy
    applies_to: "flujo de registro (coordinación)"
    trigger: "fallo tras crear la Store (p. ej. falla la creación de identidad)"
    logic: "SI se creó la Store pero falló un paso posterior, la Store permanece en pending_activation sin publicar; el registro debe poder reintentarse sin crear tiendas, subdominios ni identidades duplicadas (idempotencia por clave de registro/subdominio). La limpieza/recuperación de registros incompletos es responsabilidad de la capa de coordinación."
    violation_behaviour: "no dejar tiendas duplicadas ni subdominios huérfanos; reintento idempotente."
    source: Q10
```

## Resumen de reglas (derivado)

| ID | Categoría | Enunciado | Fuente |
|---|---|---|---|
| BR1.1 | constraint | Tienda nueva → `pending_activation` | AC1.1.4 |
| BR1.2 | authorization | Solo super-admin transiciona la activación | US1.4/US7.2 |
| BR1.3 | constraint | Transiciones válidas de activación | US1.4/US7.2 |
| BR1.4 | policy | Activar habilita operación + cronómetro <15 min | AC1.4.1/NFR9.1 |
| BR1.5 | constraint | Reactivar conserva `publicationState` | Q1 |
| BR2.1 | constraint | Publicar es acción explícita del Owner | US3.2 |
| BR2.2 | validation | Solo se publica si `active` | AC3.2.1 |
| BR2.3 | policy | u7-admin compone requisitos de contenido mínimo | AC3.2.2 |
| BR2.4 | constraint | Suspendida no opera aunque siga `published` | AC1.3.2 |
| BR3.1 | calculation | Subdominio autogenerado (slug) | AC1.1.2 |
| BR3.2 | constraint | Reserva atómica de subdominio (unicidad global) | AC1.1.3 |
| BR3.3 | policy | Colisión → sufijo + reintento; agotado → error | AC1.1.3 |
| BR3.4 | constraint | Subdominio inmutable | Q3 |
| BR4.1 | calculation | Cascada producto→categoría, sin acumular | AC5.2.3 |
| BR4.2 | calculation | Exención explícita → 0% | AC5.2.4 |
| BR4.3 | constraint | Sin tasa implícita por defecto | Q6 |
| BR4.4 | validation | Falta de regla tributaria bloquea publicación/checkout | Q6/US3.2 |
| BR4.5 | constraint | Unicidad de TaxConfig por objetivo | Q5 |
| BR5.1 | authorization | Solo super-admin registra plan/estado de pago | AC1.3.1 |
| BR5.2 | authorization | Suscripción visible solo al super-admin | AC1.3.1 |
| BR5.3 | policy | `overdue` no suspende automáticamente | AC1.3.2 |
| BR5.4 | validation | `plan` del catálogo fijo | Q7 |
| BR6.1 | policy | Auditoría de toda operación global del super-admin | AC2.1.5 |
| BR6.2 | constraint | Auditoría sin secretos/PII, resistente a manipulación | project.md |
| BR6.3 | authorization | Autorización resuelta en el límite (ADR-008) | ADR-008 |
| BR7.1 | validation | Validaciones de config básica en backend | AC1.2.1 |
| BR7.2 | constraint | Moneda inmutable con órdenes | AC5.2.5 |
| BR8.1 | constraint | u1 crea Store, no identidades | US1.1/ADR-008 |
| BR8.2 | policy | Registro con fallo parcial e idempotencia | Q10 |
