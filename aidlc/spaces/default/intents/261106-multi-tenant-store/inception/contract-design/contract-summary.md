# Resumen de contratos — Plataforma de tienda virtual multi-negocio

> Fase: Inception / Contract Design. Fecha: 2026-11-12. Contratos formales por frontera (inter-unidad y externa). Specs a nivel de **contrato** (operaciones clave, request/response resumidos, errores, idempotencia, contexto de tenant); los esquemas de datos detallados se fijan en Functional Design, el modelo físico en data-modelling y los umbrales numéricos en NFR Design.
> Entradas upstream: `unit-of-work.md`, `unit-of-work-dependency.md`, `components.md`, `requirements.md`, `team-practices.md`.
>
> Convenciones (team-practices): rutas REST en plural kebab-case sin verbos (acción no-CRUD como `POST /orders/{orderId}/cancel`); IDs estables (`tenantId`, `orderId`); versionado mayor en ruta (`/v1/...`) y `schemaVersion` en eventos; envelope de error uniforme; `tenant_id` resuelto en el límite (token en autenticadas, subdominio en pública), nunca del cuerpo.

## Tabla de contratos

### Contratos inter-unidad (REST síncrono, aristas de construcción del DAG)

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| C1 | u1-tenants | u2-auth | sync REST (OpenAPI) | u1-tenants |
| C2 | u1-tenants | u3-catalog | sync REST | u1-tenants |
| C3 | u2-auth | u3-catalog | sync REST | u2-auth |
| C4 | u3-catalog | u4-inventory | sync REST | u3-catalog |
| C5 | u3-catalog | u5-orders | sync REST | u3-catalog |
| C6 | u4-inventory | u5-orders | sync REST | u4-inventory |
| C7 | u5-orders | u6-payments | sync REST | u5-orders |
| C8 | u1-tenants / u2-auth / u3-catalog / u4-inventory / u5-orders / u6-payments | u7-admin | sync REST | cada proveedor |
| C9 | u1-tenants / u3-catalog / u4-inventory | u8-storefront | sync REST | cada proveedor |
| C10 | u2-auth / u7-admin | u9-frontend | sync REST | cada proveedor |

### Contratos asíncronos (eventos, AsyncAPI)

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| C11 | u6-payments | u5-orders | async event (AsyncAPI) | u6-payments |
| C12 | u5-orders | u6-payments (módulo NotificationComponent) | async event | u5-orders |
| C13 | u6-payments | u6-payments (módulo NotificationComponent) | async event | u6-payments |

### Contratos externos

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| C14 | u8-storefront (agrega u1/u3/u4/u5/u6) | External: navegador del comprador (público, por subdominio) | sync REST público (OpenAPI) | u8-storefront |
| C15 | u7-admin + u9-frontend (agrega backend) | External: Owner/Admin y staff autenticados | sync REST autenticado (OpenAPI) | u7-admin |
| C16 | u6-payments | External: webhook entrante del proveedor de pasarela | webhook HTTP firmado | u6-payments |
| C17 | u6-payments | External: pasarela (checkout alojado/tokenización, saliente) | sync REST saliente (adaptador) | u6-payments |

> Nota: los contratos inter-unidad y las APIs externas comparten endpoints de dominio; las superficies externas (C14/C15) **agregan** contratos backend que ya posee cada proveedor, sin duplicar su propiedad. Si se introduce una fachada de composición, su propiedad se documentará aparte.

---

## Specs por frontera

### C6 — u4-inventory → u5-orders: reserva de stock (crítico, R1)

```yaml
openapi: 3.0.3
info:
  title: Inventory Internal API (u4-inventory)
  version: 1.0.0
  description: Contrato interno de disponibilidad y reservas que u5-orders consume. Propietario u4-inventory.
paths:
  /v1/stock/{sku}/availability:
    get:
      operationId: getStockAvailability
      summary: Disponibilidad actual de un SKU (tenant resuelto en el límite)
      parameters:
        - { name: sku, in: path, required: true, schema: { type: string } }
      responses:
        '200': { description: Disponibilidad }
        '404': { description: SKU no encontrado }
  /v1/reservations:
    post:
      operationId: createReservation
      summary: Crear reserva atómica e idempotente para una orden (no sobreventa)
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
          description: clave de idempotencia; un reintento con la misma clave devuelve la MISMA reserva, no crea otra ni doble-reserva stock
      requestBody:
        required: true
        description: "resumen: { orderId, items: [{ sku, quantity }] }"
      responses:
        '201': { description: Reserva creada con expiresAt }
        '200': { description: "Reintento idempotente: reserva existente para esa Idempotency-Key (sin nuevo efecto)" }
        '409': { description: "Conflicto de negocio: StockInsuficiente (stock disponible < solicitado)" }
        '422': { description: Regla de negocio inválida }
  /v1/reservations/{reservationId}/confirm:
    post:
      operationId: confirmReservation
      summary: Convertir reserva en salida definitiva (idempotente; no produce salida de inventario duplicada)
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
          description: una confirmación repetida de la misma reserva es un no-op (sin doble salida de inventario)
      responses:
        '200': { description: "Confirmada (o no-op idempotente si ya estaba confirmada): salida de inventario registrada exactamente una vez" }
        '409': { description: "Conflicto: ReservaVencida (expiresAt pasado) — no se confirma" }
  /v1/reservations/{reservationId}/release:
    post:
      operationId: releaseReservation
      summary: Liberar reserva (idempotente; una reserva ya liberada no se libera dos veces)
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
          description: una liberación repetida de la misma reserva es un no-op (sin devolver stock dos veces)
      responses:
        '200': { description: Liberada (o no-op si ya estaba liberada) }
components:
  responses:
    ErrorEnvelope:
      description: "Envelope uniforme: { error: { code, message, details[] }, requestId, correlationId }"
```

> **Idempotencia y consistencia (R1):** las tres operaciones —`createReservation`, `confirmReservation`, `releaseReservation`— son idempotentes por `Idempotency-Key`/`reservationId`: no hay doble reserva, doble confirmación, doble liberación ni salida de inventario duplicada; cada efecto ocurre exactamente una vez. `StockInsuficiente` → 409 diferenciado; `ReservaVencida` → 409. `tenantId` del token/contexto, nunca del cuerpo.
> **Coordinación orden↔inventario (ver C11):** `u5-orders` debe **confirmar la reserva por este contrato ANTES** de transicionar la orden a `paid`. Si la confirmación falla porque la reserva ya venció (`ReservaVencida`, 409) cuando el pago llega aprobado, `u5-orders` **registra una excepción operativa** (no deja la orden en `paid`, no reabre automáticamente un estado terminal y **no** introduce un flujo de reembolso, fuera del MVP); la excepción queda auditada para resolución manual.

### C7 — u5-orders → u6-payments: asociación de pago a orden

```yaml
openapi: 3.0.3
info:
  title: Orders Internal API (u5-orders)
  version: 1.0.0
  description: Contrato que u6-payments consume para asociar un pago a una orden y leer su estado/snapshot.
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Estado consolidado de la orden y su snapshot (para asociar y validar el pago)
      responses:
        '200': { description: Orden con state y snapshot }
        '404': { description: Orden no encontrada }
  /v1/orders/{orderId}/payment-eligibility:
    get:
      operationId: getPaymentEligibility
      summary: Si la orden admite pago (pending_payment y reserva vigente)
      responses:
        '200': { description: "resumen: { eligible: boolean, reason, expiresAt }" }
```

> El pago referencia la orden por `orderId`. La transición de la orden ante el resultado del pago ocurre por evento (C11), no por este contrato síncrono.

### C11 — u6-payments → u5-orders: resultado de pago (evento, R2)

```yaml
asyncapi: 2.6.0
info:
  title: Payment Result Events (u6-payments)
  version: 1.0.0
channels:
  payment.result.v1:
    description: >
      Resultado CONSOLIDADO del pago de una orden, consumido idempotentemente por u5-orders.
      Distinto del resultado de cada intento individual (PaymentAttempt): el consolidado lo deriva u6-payments
      de su historial de intentos y es lo único que cruza esta frontera hacia u5-orders.
    subscribe:
      message:
        name: PaymentResult
        payload:
          type: object
          description: >
            resumen: { eventId (único), schemaVersion, occurredAt, tenantId, orderId, paymentId,
            consolidatedResult: approved|rejected|failed, attemptRef (id del PaymentAttempt que originó
            este resultado; el historial de intentos no se sobrescribe y vive en u6-payments), correlationId }.
            approved = comprobante aprobado o intento de pasarela exitoso; rejected = comprobante manual
            rechazado por el staff; failed = intento de pasarela fallido (declinación/error del proveedor).
        x-idempotency-key: eventId
        x-delivery-semantics: >
          at-least-once; el consumidor (u5-orders) deduplica por eventId; tolera duplicados, tardíos y fuera de orden.
          consolidatedResult=approved transiciona la orden a paid SOLO si: (a) la orden sigue vigente (no terminal) Y
          (b) u5-orders confirma la reserva de inventario por el contrato C6 (confirmReservation) con éxito.
          consolidatedResult=rejected y consolidatedResult=failed NO cancelan la orden ni la marcan paid: la orden
          permanece pending_payment mientras su reserva siga vigente (permite reintento/recarga de comprobante).
          Una aprobación TARDÍA cuyo pedido ya está en estado terminal (expired/cancelled/paid) NO reabre la orden
          ni retrocede el estado terminal; si llega approved pero la reserva ya venció, u5-orders no pasa a paid y
          registra una excepción operativa (ver C6), sin reembolso automático (fuera del MVP).
```

> **Intento vs. consolidado (R2, FR5.4):** cada `PaymentAttempt` (gestionado por u6-payments) conserva su propio resultado (`approved`/`rejected`/`failed`) y timestamp; **el historial no se sobrescribe**. El **estado consolidado** de `Payment` se deriva de ese historial (p. ej. `approved` solo si existe un intento aprobado) y es lo que este evento publica hacia u5-orders. Un intento posterior no borra el resultado de uno anterior; un `failed`/`rejected` previo no impide una aprobación válida posterior mientras la orden y su reserva sigan vigentes.

### C12 / C13 — eventos de orden y pago → módulo NotificationComponent (evento)

```yaml
asyncapi: 2.6.0
info:
  title: Order & Payment Notification Events
  version: 1.0.0
channels:
  order.lifecycle.v1:
    description: Eventos de ciclo de vida de la orden (creada/pagada/vencida). Productor u5-orders.
    subscribe:
      message:
        name: OrderLifecycleEvent
        payload:
          type: object
          description: "resumen: { eventId, schemaVersion, occurredAt, tenantId, orderId, type: created|paid|expired, correlationId }"
        x-idempotency-key: eventId
  payment.notification.v1:
    description: Eventos de pago que disparan notificación (comprobante pending_review, aprobado, rechazado, fallido). Productor u6-payments.
    subscribe:
      message:
        name: PaymentNotificationEvent
        payload:
          type: object
          description: "resumen: { eventId, schemaVersion, occurredAt, tenantId, orderId, paymentId, type: pending_review|approved|rejected|failed, correlationId }"
        x-idempotency-key: eventId
        x-pii: "sin datos sensibles en el payload (ni PAN/CVV ni comprobante); solo referencias"
```

> **Idempotencia de notificación (C12/C13):** el módulo de notificación (dentro de u6-payments) consume estos canales idempotentemente en **dos niveles**: (1) **deduplicación por `eventId`** — una entrega repetida del mismo evento produce una sola notificación (`NotificationLog` por `eventId`); y (2) **idempotencia a nivel de notificación por resultado de negocio** — cuando un evento de orden y uno de pago representan el **mismo** resultado de negocio (p. ej. orden `paid` y pago `approved` de la misma `orderId`), se emite **una sola** notificación al destinatario mediante una clave de negocio (`{orderId, notificationType}`), no una por cada evento. Así se evitan notificaciones duplicadas por el mismo hecho.

### C14 — API pública del storefront (externa, por subdominio)

```yaml
openapi: 3.0.3
info:
  title: Storefront Public API (u8-storefront)
  version: 1.0.0
  description: >
    API pública consumida por el navegador del comprador. La tienda (tenant) se resuelve por el SUBDOMINIO
    en el límite; el cliente nunca envía tenantId. Anónima (carrito/checkout de invitado) o autenticada (comprador con cuenta).
paths:
  /v1/catalog/products:
    get: { operationId: listPublicProducts, summary: "Catálogo público (categorías, búsqueda simple)" , responses: { '200': { description: Lista } } }
  /v1/catalog/products/{productId}:
    get: { operationId: getPublicProduct, summary: "Detalle con precio (tratamiento de impuesto) y disponibilidad", responses: { '200': { description: Producto }, '404': { description: No encontrado } } }
  /v1/cart:
    post: { operationId: upsertCart, summary: "Carrito persistente (anónimo o autenticado)", responses: { '200': { description: Carrito } } }
  /v1/checkout:
    post:
      operationId: createOrderFromCheckout
      summary: "Crea la orden en pending_payment con stock reservado y snapshot; descuento opcional"
      parameters: [ { name: Idempotency-Key, in: header, required: true, schema: { type: string } } ]
      responses:
        '201': { description: Orden creada }
        '409': { description: "Conflicto: StockInsuficiente (total o parcial) durante el checkout" }
        '422': { description: Datos de checkout inválidos / términos no aceptados }
  /v1/orders/{orderId}/transfer-proof:
    post: { operationId: uploadTransferProof, summary: "Carga de comprobante (pago pasa a pending_review)", responses: { '201': { description: Comprobante recibido } } }
  /v1/orders/{orderId}:
    get:
      operationId: getOrderStatusAuthenticated
      summary: >
        Consulta del estado de la orden SOLO para el comprador AUTENTICADO dueño de esa orden.
        La propiedad se verifica contra la identidad del token; un comprador solo ve sus propias órdenes.
      responses:
        '200': { description: "Estado de orden y pago (solo si la orden pertenece al comprador autenticado)" }
        '401': { description: "No autenticado — no se permite consulta anónima por orderId" }
        '403': { description: "Autenticado pero la orden no le pertenece" }
        '404': { description: "No encontrada (o no visible para este comprador)" }
components:
  responses:
    ErrorEnvelope: { description: "Envelope uniforme con error.code/message/details[], requestId, correlationId" }
```

> **Consulta de orden (C14):** en el MVP, consultar el estado de una orden requiere estar **autenticado** y ser su **dueño** (verificado contra el token); **NO** se permite consulta anónima basada solo en `orderId` (evita enumeración). El acceso del comprador **invitado** a su orden sin cuenta queda **sin implementar** hasta que se apruebe un mecanismo seguro: **OQ-US-1 permanece abierta** y esta etapa no añade ningún endpoint de acceso para invitados.

### C15 — API administrativa autenticada (externa)

```yaml
openapi: 3.0.3
info:
  title: Admin API (u7-admin + u9-frontend)
  version: 1.0.0
  description: >
    API autenticada para Owner/Admin y staff por rol. tenantId del token/contexto de sesión; autorización por rol
    en el límite (mínimo privilegio). Las operaciones globales del super-admin son cross-tenant explícitas y auditadas.
paths:
  /v1/admin/products:
    post: { operationId: createProduct, summary: "Alta de producto (staff catálogo / Owner-Admin)", responses: { '201': { description: Creado }, '403': { description: Rol no autorizado } } }
  /v1/admin/orders:
    get: { operationId: listOrders, summary: "Órdenes de la tienda (staff órdenes / Owner-Admin)", responses: { '200': { description: Lista } } }
  /v1/admin/payments/{paymentId}/review:
    post:
      operationId: reviewManualPayment
      summary: "Registrar la decisión del staff sobre el comprobante (Owner/Admin o staff de órdenes)"
      requestBody:
        required: true
        description: "resumen: { decision: approve|reject, reason (OBLIGATORIO si decision=reject) }"
      responses:
        '200':
          description: >
            Decisión del staff REGISTRADA en el Payment/PaymentAttempt (quién y cuándo). Este endpoint NO garantiza
            que la orden quede paid: solo confirma el registro de la decisión. La transición de la orden se procesa
            de forma asíncrona por el evento consolidado de pago (C11) — approve puede llevar la orden a paid solo
            si sigue vigente y la reserva se confirma (C6); reject deja la orden en pending_payment.
        '400': { description: "Falta el motivo obligatorio para decision=reject" }
        '403': { description: "Rol no autorizado (solo Owner/Admin o staff de órdenes)" }
        '409': { description: "Conflicto: el pago ya tiene una decisión final o la orden ya no admite revisión" }
  /v1/admin/store/payment-config:
    put: { operationId: putPaymentConfig, summary: "Config de pasarela/transferencia (SOLO Owner/Admin; credenciales por referencia a secreto)", responses: { '200': { description: Guardada }, '403': { description: Solo Owner/Admin } } }
  /v1/platform/stores:
    post:
      operationId: superAdminCreateStore
      summary: "Crear tienda (operación GLOBAL del super-admin). Cross-tenant explícita y auditada."
      x-cross-tenant: true
      x-audited: true
      responses: { '201': { description: Tienda creada y auditada }, '403': { description: Requiere super_admin } }
  /v1/platform/stores/{storeId}/activate:
    post:
      operationId: superAdminActivateStore
      summary: "Activar la cuenta del tenant (acción no-CRUD). Cross-tenant explícita y auditada."
      x-cross-tenant: true
      x-audited: true
      responses: { '200': { description: Activada y auditada }, '403': { description: Requiere super_admin } }
  /v1/platform/stores/{storeId}/suspend:
    post:
      operationId: superAdminSuspendStore
      summary: "Suspender tienda (acción no-CRUD). Cross-tenant explícita y auditada."
      x-cross-tenant: true
      x-audited: true
      responses: { '200': { description: Suspendida y auditada }, '403': { description: Requiere super_admin } }
  /v1/platform/stores/{storeId}/reactivate:
    post:
      operationId: superAdminReactivateStore
      summary: "Reactivar tienda (acción no-CRUD). Cross-tenant explícita y auditada."
      x-cross-tenant: true
      x-audited: true
      responses: { '200': { description: Reactivada y auditada }, '403': { description: Requiere super_admin } }
```

### C16 — Webhook entrante de la pasarela (externo, firmado e idempotente, R2)

```yaml
asyncapi: 2.6.0
info:
  title: Payment Gateway Inbound Webhook (u6-payments)
  version: 1.0.0
  description: >
    Endpoint HTTP que recibe notificaciones del proveedor de pasarela. Dos esquemas separados: el EXTERNO del
    proveedor (agnóstico, a confirmar con fuentes oficiales en diseño) y el INTERNO normalizado que u6 deriva.
channels:
  POST /v1/payments/gateway/webhook:
    publish:
      message:
        name: GatewayWebhookInbound
        headers:
          type: object
          description: "firma del proveedor (mecanismo oficial del proveedor) + id de evento del proveedor"
        payload:
          type: object
          description: "esquema EXTERNO del proveedor (forma dependiente del proveedor)"
        x-security: "verificación de firma OBLIGATORIA por el mecanismo oficial del proveedor antes de procesar"
        x-idempotency-key: "id de evento del proveedor"
        x-behaviour: >
          evento inválido/no verificado → no modifica estado (rechazo); duplicado → sin efecto adicional;
          se normaliza al evento interno PaymentResult (C11); respuesta HTTP y reintentos según el protocolo del proveedor.
```

### C17 — Integración saliente con la pasarela (externo, saliente)

```yaml
openapi: 3.0.3
info:
  title: Payment Gateway Outbound Adapter (u6-payments)
  version: 1.0.0
  description: >
    Adaptador genérico saliente hacia el proveedor para iniciar checkout alojado / tokenización.
    Ningún dato de tarjeta (PAN/CVV) pasa ni se persiste en la plataforma (PCI reducido). Credenciales por referencia a secreto.
paths:
  /gateway/hosted-checkout-session:
    post:
      operationId: createHostedCheckoutSession
      summary: "Inicia una sesión de checkout alojado y devuelve la URL/token del proveedor (idempotente)"
      x-provider-agnostic: true
      x-credentials: "de la tienda, por referencia a secreto (Secrets Manager/SSM); nunca en claro ni en logs"
      x-idempotency: >
        la creación de sesión usa una clave de idempotencia por intento de pago; un reintento tras un
        resultado DESCONOCIDO (timeout/pérdida de comunicación) no crea una segunda sesión ni un segundo cobro.
      responses:
        '200': { description: "Sesión creada (URL/token del proveedor)" }
        '409': { description: "Reintento idempotente: sesión ya creada para esa clave (sin nueva sesión)" }
        '502':
          description: >
            Fallo DEFINITIVO del proveedor (rechazo/error claramente reportado): el intento se marca failed.
        '504':
          description: >
            Resultado DESCONOCIDO (timeout / pérdida de comunicación): el intento NO se marca failed automáticamente;
            queda en estado 'desconocido/pendiente de reconciliación' y se resuelve por el webhook (C16) o reintento
            idempotente. Nunca se asume failed ni approved sin confirmación del proveedor.
```

> **Resultado definitivo vs. desconocido (C17):** solo un fallo reportado por el proveedor marca el intento `failed`; un timeout o pérdida de comunicación deja el intento **desconocido** (no `failed`, no `approved`) hasta que el webhook firmado (C16) o un reintento idempotente lo resuelvan. Ningún dato completo de tarjeta (PAN/CVV) se procesa ni almacena (PCI reducido).

### C1 — u1-tenants → u2-auth: estado de activación del tenant

```yaml
openapi: 3.0.3
info: { title: Tenant Activation API (u1-tenants), version: 1.0.0, description: "u2-auth lee el estado de activación del tenant (ADR-008). Propietario u1-tenants." }
paths:
  /v1/tenants/{tenantId}/activation-status:
    get:
      operationId: getTenantActivationStatus
      summary: "Estado de activación del tenant (dato que u2-auth lee al autenticar)"
      x-authorization: "servicio interno autenticado; tenantId del contexto, no del cuerpo"
      responses:
        '200': { description: "resumen: { tenantId, activationState }" }
        '404': { description: Tenant no encontrado }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C2 — u1-tenants → u3-catalog: datos de tienda y configuración tributaria

```yaml
openapi: 3.0.3
info: { title: Tenant Store & Tax API (u1-tenants), version: 1.0.0, description: "u3-catalog valida tienda activa y lee TaxConfig. Propietario u1-tenants." }
paths:
  /v1/tenants/{tenantId}/store:
    get:
      operationId: getStore
      summary: "Datos de la tienda y su estado (para validar tienda activa)"
      x-authorization: "rol autorizado; tenantId del contexto"
      responses:
        '200': { description: "resumen: { storeId, name, currency, activationState }" }
        '404': { description: No encontrada }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
  /v1/tenants/{tenantId}/tax-config:
    get:
      operationId: getTaxConfig
      summary: "Config tributaria aplicable (precedencia producto-sobre-categoría)"
      responses:
        '200': { description: "resumen: { scope, scopeRef, ratePercent, isExempt }" }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C3 — u2-auth → u3-catalog: autorización por rol

```yaml
openapi: 3.0.3
info: { title: Authorization API (u2-auth), version: 1.0.0, description: "u3-catalog (y demás) autorizan operaciones por rol. Propietario u2-auth." }
paths:
  /v1/authz/check:
    post:
      operationId: checkAuthorization
      summary: "Verifica permiso de la identidad para una acción/recurso bajo mínimo privilegio"
      requestBody: { required: true, description: "resumen: { action, resourceType }" }
      x-authorization: "tenantId e identidad del token/contexto, nunca del cuerpo"
      responses:
        '200': { description: "resumen: { allowed: boolean }" }
        '403': { description: No autorizado }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C4 — u3-catalog → u4-inventory: SKU del catálogo

```yaml
openapi: 3.0.3
info: { title: Catalog SKU API (u3-catalog), version: 1.0.0, description: "u4-inventory indexa stock por el SKU que define el catálogo. Propietario u3-catalog." }
paths:
  /v1/catalog/skus/{sku}:
    get:
      operationId: getSku
      summary: "Metadatos del SKU/variante (para asociar stock)"
      x-authorization: "rol autorizado; tenantId del contexto"
      responses:
        '200': { description: "resumen: { sku, productId, attributes }" }
        '404': { description: SKU no encontrado }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C5 — u3-catalog → u5-orders: producto/precio para el checkout

```yaml
openapi: 3.0.3
info: { title: Catalog Pricing API (u3-catalog), version: 1.0.0, description: "u5-orders lee producto/variante/precio en el checkout. Propietario u3-catalog." }
paths:
  /v1/catalog/products/{productId}:
    get:
      operationId: getProductForCheckout
      summary: "Producto, variantes y precio base (para calcular totales y snapshot)"
      x-authorization: "tenantId del contexto; catálogo de la tienda resuelta en el límite"
      responses:
        '200': { description: "resumen: { productId, variants: [{ sku, price }], taxConfigRef }" }
        '404': { description: No encontrado }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C8 — u1/u2/u3/u4/u5/u6 → u7-admin: coordinación administrativa

```yaml
openapi: 3.0.3
info:
  title: Admin Coordination Contracts (consumidos por u7-admin)
  version: 1.0.0
  description: >
    u7-admin coordina vistas/acciones consumiendo los contratos de lectura/gestión que cada unidad propietaria
    expone (u1 tiendas/plan/impuestos, u2 usuarios/roles, u3 catálogo, u4 inventario, u5 órdenes, u6 pagos).
    Cada operación concreta la posee la unidad proveedora; aquí se fija el patrón. Functional Design por unidad
    expande cada par proveedor→u7-admin a sus operaciones OpenAPI.
paths:
  /v1/{resource}:
    get:
      operationId: adminListResource
      summary: "Listado/lectura administrativa de un recurso de la unidad propietaria (products|inventory|orders|payments|stores|users)"
      x-authorization: "rol del token (owner_admin o staff según recurso); tenantId del contexto"
      responses:
        '200': { description: "Colección del recurso (forma definida por la unidad propietaria)" }
        '403': { description: Rol no autorizado }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C9 — u1/u3/u4 → u8-storefront: lectura pública

```yaml
openapi: 3.0.3
info:
  title: Storefront Read Contracts (consumidos por u8-storefront)
  version: 1.0.0
  description: "u8-storefront consume datos de tienda (u1), catálogo público (u3) y disponibilidad (u4) por contrato. Cada operación la posee su unidad proveedora."
paths:
  /v1/storefront/{tenantSubdomain}/catalog:
    get:
      operationId: getPublicCatalogForStorefront
      summary: "Catálogo público y disponibilidad de la tienda resuelta por subdominio"
      x-authorization: "público; la tienda (tenantId) se resuelve por el subdominio en el límite, no del cuerpo"
      responses:
        '200': { description: "resumen: { store, products: [{ productId, price, available }] }" }
        '404': { description: Tienda no publicada / no encontrada }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

### C10 — u2/u7 → u9-frontend: contratos administrativos para la UI

```yaml
openapi: 3.0.3
info:
  title: Admin UI Contracts (consumidos por u9-frontend)
  version: 1.0.0
  description: "u9-frontend (UI administrativa) consume autenticación/roles (u2) y los contratos de coordinación (u7-admin). No posee APIs de dominio."
paths:
  /v1/admin/session:
    get:
      operationId: getAdminSessionContext
      summary: "Contexto de sesión y permisos del usuario autenticado (para condicionar la UI por rol)"
      x-authorization: "token de sesión; tenantId e identidad del token, nunca del cuerpo"
      responses:
        '200': { description: "resumen: { userId, role, tenantId, permissions[] }" }
        '401': { description: No autenticado }
        default: { $ref: '#/components/responses/ErrorEnvelope' }
components: { responses: { ErrorEnvelope: { description: "error.code/message/details[], requestId, correlationId" } } }
```

> Todos los contratos síncronos comparten: envelope de error uniforme, mapeo HTTP de team-practices, `tenantId` resuelto en el límite (token o subdominio), versionado `/v1/`. Los **esquemas de datos detallados** (tipos, validaciones, cardinalidades) de cada payload se fijan en Functional Design por unidad; aquí se fija la **operación principal, request/response resumidos, errores, autorización y contexto de tenant** por contrato.

## Reglas de propiedad del contrato

- **El proveedor posee su spec.** La unidad que expone la API/evento es dueña de su contrato, lo versiona y lo documenta en el repo (`docs/openapi.*`, `docs/asyncapi.*`), validado en CI.
- **Cambios aditivos compatibles** (campos opcionales nuevos) no suben la mayor; los consumidores **ignoran campos desconocidos**.
- **Cambios incompatibles** (quitar/renombrar campos, cambiar tipos o semántica, cambiar reglas de procesamiento) exigen **nueva versión mayor** (`/v2/...` o `schemaVersion` siguiente) y un **período de coexistencia** acordado proveedor↔consumidores; no se retira una versión sin identificar consumidores y acordar migración.
- **Webhook:** u6-payments posee el contrato del endpoint y documenta por separado el esquema externo del proveedor y el evento interno normalizado.
- **Superficies externas (C14/C15):** agregan contratos de dominio ya poseídos por cada proveedor; no duplican propiedad. Una eventual fachada de composición documentaría su propiedad aparte.

## Open questions

| Contract | Question | Blocks |
|---|---|---|
| C14 (storefront) | OQ-US-1: mecanismo de acceso seguro del comprador **invitado** a su orden sin cuenta y sin enumeración. En el MVP NO se implementa acceso para invitados: la consulta requiere autenticación y propiedad. El mecanismo seguro se decide antes de habilitar cualquier endpoint de invitado. | diseño funcional de u5-orders / u8-storefront |
| C16/C17 (pasarela) | Proveedor de pasarela concreto y su mecanismo oficial de firma/tarifas (verificar con fuentes oficiales) | diseño de u6-payments; mapeo externo→interno del webhook |
| todos (síncronos) | Umbrales numéricos de timeout/reintentos por frontera | NFR Design |

## Sources

- [unit-of-work] / [unit-of-work-dependency] 9 unidades, 18 aristas de construcción, 3 relaciones por evento.
- [components] propiedad de entidades e interacción (ADR-005 sync/async, ADR-008 autorización en el límite).
- [requirements] FR6.4 (webhooks firmados/idempotentes), FR5.4 (estados de pago), NFR1.1 (aislamiento), NFR4.1 (PCI reducido).
- [team-practices] envelope de error, convenciones REST, contratos OpenAPI versionados, `tenant_id` transversal.
- Q1–Q7 de `contract-design-questions.md`.

## Assumptions & Open Questions

- [assumption] Specs a nivel de contrato; esquemas de datos detallados y modelo físico → Functional Design / data-modelling.
- [assumption] Contrato de pasarela agnóstico del proveedor; proveedor y tarifas → verificación con fuentes oficiales en diseño.
- [assumption] Umbrales numéricos (timeout, reintentos, ventanas) → NFR Design.
- OQ-US-1 — consulta segura de la orden del invitado: abierta; endpoint presente en C14 con el mecanismo de autorización sin resolver.
