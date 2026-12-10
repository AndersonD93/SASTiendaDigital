# Contract Design — Plan de contratos y preguntas

## Sources

- [desc] Initial description: "Contratos entre unidades y APIs; webhooks idempotentes con verificación de firma; frontend consume contratos; monorepo con specs OpenAPI versionadas."
- [scope] Workflow-selected scope: `feature`.

---

> Objetivo de esta etapa: fijar los **contratos formales** entre unidades (cada arista del DAG) y las **APIs públicas/externas**, para que las unidades se construyan en paralelo sin sorpresas de integración. Para cada frontera: qué datos cruzan, en qué forma, por qué mecanismo (REST síncrono / evento asíncrono / esquema compartido), quién es dueño del contrato y qué pasa ante error/timeout/reintento. Produce `contract-summary.md` con una tabla + un bloque de spec por frontera (OpenAPI/AsyncAPI).
>
> Punto de partida ya acordado upstream (se confirma): DAG de Units Generation (u1..u9) con 18 aristas de construcción síncronas + 3 relaciones asíncronas por evento (pago→orden, eventos→notificación); team-practices fija contratos OpenAPI versionados como fuente de verdad, envelope de error uniforme, verificación de firma + idempotencia de webhooks, `tenant_id` en el límite; el modelo físico de datos y el stack se deciden después.
>
> Responde cada pregunta en su línea `[Answer]:`. Puedes elegir una opción y matizarla; si prefieres que decida yo, dilo ahí.

## Q1. Superficie de API pública / externa

¿Cuáles son las fronteras hacia consumidores **fuera** del sistema que debemos contratar ahora?

- A. Tres superficies externas: (1) **API pública del storefront** (u8/u9 → navegador del comprador y del comercio, vía API Gateway: catálogo público, carrito, checkout, carga de comprobante, consulta de orden); (2) **Webhook entrante de la pasarela** (proveedor externo → u6-payments, con verificación de firma e idempotencia); (3) **Checkout alojado/tokenización de la pasarela** (u6 → proveedor externo, saliente). Las credenciales de pasarela y las tarifas se verifican con fuentes oficiales en diseño.
- B. Solo la API pública del storefront (tratar la pasarela como detalle interno de u6, sin contratarla aquí).
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]: A. Definir las siguientes superficies de integración externas:

API de la tienda pública: permite que el navegador del comprador interactúe con la tienda mediante los contratos correspondientes. Incluye consulta del catálogo, disponibilidad, carrito, checkout, creación de órdenes y carga de comprobantes de transferencia. La consulta posterior de órdenes de compradores invitados se mantiene sujeta a OQ-US-1 y no debe cerrarse en esta etapa.

APIs de administración autenticadas: permiten que Owner/Admin y los perfiles de staff autorizados utilicen las funciones administrativas del comercio. Incluyen gestión de catálogo, inventario, órdenes, pagos y configuraciones permitidas por rol. Las operaciones del super-admin se identificarán como operaciones globales especiales, con autorización explícita y auditoría.

Webhook entrante de la pasarela: expuesto por u6-payments para recibir notificaciones del proveedor externo. Debe contemplar verificación de autenticidad mediante el mecanismo oficial del proveedor, idempotencia y tratamiento de eventos duplicados o tardíos.

Integración saliente con la pasarela: u6-payments se comunicará con el proveedor para iniciar el checkout alojado o utilizar sus mecanismos de tokenización. Los datos completos de tarjetas no pasarán ni se almacenarán en nuestra plataforma.

Los contratos de integración deberán ser suficientemente agnósticos del proveedor para permitir incorporar o cambiar pasarelas sin modificar las fronteras de dominio. La selección del proveedor y sus tarifas se verificarán posteriormente con fuentes oficiales.

No se fijará todavía una arquitectura específica de API Gateway ni una solución de exposición pública; esto se detallará en Infrastructure Design.

## Q2. Mecanismo de integración por frontera

team-practices fija REST síncrono para consultas/comandos inmediatos y eventos para efectos desacoplados. ¿Confirmas esta asignación por tipo de frontera?

- A. **REST síncrono (OpenAPI)** para todas las aristas de construcción del DAG (u2→u1, u3→u1/u2, u4→u3, u5→u3/u4, u6→u5, u7→u1..u6, u8→u1/u3/u4, u9→u2/u7) y para la API pública del storefront; **eventos asíncronos (AsyncAPI)** para las 3 relaciones desacopladas (resultado de pago u6→u5; eventos de orden/pago→módulo de notificación); **webhook HTTP firmado** para la entrada de la pasarela. Esquema compartido: ninguno (sin acoplamiento a BD entre unidades).
- B. Preferir eventos en más fronteras (event-driven más amplio).
- C. Preferir REST en casi todo (menos eventos).
- D. No lo sé / usa A.
- X. Other (please specify)

[Answer]: A. Mantener REST síncrono mediante contratos OpenAPI para las interacciones que requieren respuesta inmediata y eventos asíncronos mediante contratos AsyncAPI para procesos desacoplados.

REST síncrono: utilizarlo en las dependencias de construcción del DAG que requieren consultas o comandos inmediatos: u2→u1, u3→u1/u2, u4→u3, u5→u3/u4, u6→u5, u7→u1..u6, u8→u1/u3/u4 y u9→u2/u7. También se utilizará para las APIs públicas y administrativas que correspondan.

Eventos asíncronos: definir contratos explícitos para el resultado del procesamiento de pagos desde u6-payments hacia u5-orders, y para los eventos de órdenes y pagos consumidos por la capacidad lógica NotificationComponent, ubicada dentro de u6-payments.

Webhook entrante: utilizar HTTP para la recepción de eventos del proveedor de pasarela por u6-payments, aplicando los controles de autenticidad e idempotencia correspondientes.

Integración saliente con pasarela: utilizar los mecanismos oficiales del proveedor para iniciar el checkout alojado o la tokenización, manteniendo aislada esta integración dentro de u6-payments.

No se compartirán tablas, estructuras internas de almacenamiento ni acceso directo a bases de datos entre unidades. Los contratos compartidos serán interfaces versionadas, no esquemas físicos compartidos.

Las relaciones asíncronas no deberán crear ciclos de llamadas síncronas ni modificar la propiedad de las entidades establecida en Domain Design.

## Q3. Propiedad del contrato (quién es dueño de cada spec)

¿Quién posee y versiona cada contrato?

- A. **El proveedor posee el contrato**: la unidad que expone la API/evento es dueña de su spec (p. ej. u4-inventory posee el contrato de reservas que u5 consume; u6-payments posee el evento de resultado de pago que u5 consume y el contrato del webhook; u1-tenants posee el contrato de TaxConfig/Store). El contrato de la API pública del storefront lo posee u8/u9 sobre los contratos backend que agrega. Todos versionados en el repo (`docs/openapi.*`, `docs/asyncapi.*`) y validados en CI.
- B. Un equipo/unidad central posee todos los contratos.
- C. El consumidor define el contrato que necesita.
- D. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. El proveedor de cada API o evento será responsable de su contrato, su documentación y su versionado.

Ejemplos:

u1-tenants será propietario de los contratos de consulta y gestión de tiendas, su estado de activación y las configuraciones tributarias que exponga.

u2-auth será propietario de los contratos de identidad, roles, permisos y asignaciones de usuarios.

u3-catalog será propietario de los contratos de productos, variantes y categorías.

u4-inventory será propietario de los contratos de disponibilidad, reservas, confirmaciones, liberaciones y movimientos de inventario.

u5-orders será propietario de los contratos de carrito, creación y consulta de órdenes y sus transiciones de estado.

u6-payments será propietario de los contratos de métodos de pago, intentos, comprobantes, revisión de pagos, integración con pasarelas y publicación de resultados de pago.

u7-admin será propietario de los contratos de coordinación y operaciones administrativas que exponga, sin asumir la propiedad de entidades de otros componentes.

u8-storefront y u9-frontend consumirán los contratos de backend correspondientes. No asumirán la propiedad de las APIs de dominio que exponen otras unidades.

El contrato del webhook entrante será responsabilidad de u6-payments como unidad que expone el endpoint y traduce el formato del proveedor a su modelo interno. Se documentará por separado el esquema externo del proveedor y el contrato interno normalizado.

La API pública y las APIs administrativas deberán tener un propietario backend explícito. Si posteriormente se introduce una capa de composición o fachada, su propiedad se documentará sin duplicar los contratos de los servicios de dominio.

Todos los contratos se mantendrán versionados en el repositorio, en ubicaciones organizadas para OpenAPI y AsyncAPI, y se validarán mediante CI.

## Q4. Versionado y política de cambios incompatibles

¿Qué política de versionado y compatibilidad fijamos?

- A. **Versionado por mayor en la ruta** (p. ej. `/v1/...`) para APIs REST y un `schemaVersion` en los eventos. **Cambios aditivos compatibles** (nuevos campos opcionales; los consumidores ignoran campos desconocidos) no rompen y no suben la mayor. **Cambios incompatibles** (quitar/renombrar campos, cambiar tipos o semántica) exigen nueva versión mayor y un período de coexistencia acordado entre proveedor y consumidor. Todo cambio de contrato se valida en CI (diff de spec).
- B. Versionado por fecha/semántico en cabecera en vez de en ruta.
- C. Sin versionado explícito en el MVP (un solo consumidor interno).
- D. No lo sé / usa A.
- X. Other (please specify)

[Answer]: A. Adoptar versionado explícito por versión mayor en las rutas de APIs REST (por ejemplo, /v1/...) y un campo schemaVersion en los eventos asíncronos.

Los cambios aditivos compatibles, como agregar campos opcionales sin alterar la semántica existente, no requerirán incrementar la versión mayor. Los consumidores deberán tolerar campos adicionales desconocidos cuando corresponda.

Los cambios incompatibles, como eliminar o renombrar campos, modificar tipos, alterar significados o cambiar reglas de procesamiento, requerirán una nueva versión mayor y un período de coexistencia acordado entre proveedor y consumidores.

Todo cambio de contrato deberá revisarse y validarse mediante CI, incluyendo detección de cambios incompatibles, actualización de ejemplos y verificación de los consumidores afectados.

Las versiones anteriores no se retirarán sin identificar previamente a sus consumidores y acordar una estrategia de migración.

## Q5. Comportamiento de error, timeout y reintento por frontera

¿Confirmas estas reglas de error/resiliencia en los contratos?

- A. **Envelope de error uniforme** en todas las APIs (`error.code`, `error.message`, `details[]`, `requestId`/`correlationId`) con el mapeo HTTP del team-practices (400/401/403/404/409/422/429). **Síncrono:** timeouts explícitos por frontera y reintentos solo en operaciones idempotentes (GET y comandos con clave de idempotencia); la reserva de stock usa clave de idempotencia para no doble-reservar. **Eventos:** `id` único por evento, procesamiento idempotente, tolerancia a duplicados/tardíos/fuera de orden, y un único efecto de negocio; estados terminales no retroceden. **Webhook de pasarela:** verificación de firma obligatoria + idempotencia por id de evento del proveedor. Los umbrales numéricos concretos (p. ej. ms de timeout) se fijan en NFR Design.
- B. Reglas de error más simples (sin envelope uniforme) en el MVP.
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. Adoptar un envelope de error uniforme para todas las APIs, con una estructura común que incluya:

error.code

error.message

error.details[]

requestId

correlationId

Mantener el mapeo HTTP definido en team-practices: 400, 401, 403, 404, 409, 422 y 429, además de los códigos correspondientes a errores internos o indisponibilidad temporal cuando aplique.

Para interacciones síncronas:

Definir timeouts por frontera y operación durante NFR Design.

Reintentar únicamente operaciones que sean seguras o idempotentes.

Utilizar claves de idempotencia en comandos que puedan generar efectos de negocio duplicados.

La creación de reservas deberá ser idempotente para evitar reservas dobles ante reintentos.

Los errores de conflicto, como stock insuficiente o reserva vencida, deberán comunicarse mediante respuestas explícitas y diferenciadas.

No realizar reintentos automáticos de comandos no idempotentes sin protección adecuada.

Para eventos asíncronos:

Cada evento tendrá un identificador único, versión de esquema y metadatos de trazabilidad.

Los consumidores deberán procesar eventos de forma idempotente.

Se deberán contemplar duplicados, eventos tardíos, fuera de orden y fallos temporales.

Los reintentos no podrán producir efectos de negocio duplicados.

Los estados terminales no podrán retroceder ni reabrirse automáticamente.

Los fallos persistentes deberán contar con un mecanismo de recuperación y revisión, cuyo detalle técnico se definirá posteriormente.

Para webhooks de pasarela:

La verificación de autenticidad mediante el mecanismo oficial del proveedor será obligatoria.

La idempotencia se garantizará utilizando el identificador único del evento del proveedor y controles adicionales cuando sean necesarios.

Los eventos inválidos no podrán modificar el estado de pagos u órdenes.

Los eventos duplicados no deberán generar efectos de negocio adicionales.

El comportamiento de respuesta HTTP y los reintentos deberán respetar el protocolo documentado por el proveedor.

Los valores numéricos de timeout, latencia, cantidad de reintentos y ventanas de recuperación se definirán en NFR Design, no en esta etapa.

## Q6. Formato y nivel de detalle de los specs

¿Qué nivel de detalle esperas en los bloques de spec de `contract-summary.md`?

- A. **Specs a nivel de contrato** (no implementación): OpenAPI con las operaciones clave por frontera (ruta, método, request/response resumidos, códigos de error) y AsyncAPI con el canal, el payload del evento y la clave de idempotencia; suficiente para construir en paralelo, con los esquemas de datos detallados (tipos, validaciones) remitidos a Functional Design. Nombres de rutas en plural kebab-case y IDs estables, según team-practices.
- B. Specs completos y exhaustivos de cada endpoint ya en esta etapa.
- C. Solo una tabla de fronteras sin bloques de spec.
- D. No lo sé / usa A.
- X. Other (please specify)

[Answer]: A. Elaborar especificaciones a nivel de contrato, suficientes para que las unidades puedan construirse e integrarse sin anticipar decisiones de implementación.

Los bloques OpenAPI deberán incluir, para cada operación relevante:

Identificador estable de operación.

Ruta y método HTTP.

Descripción de propósito y unidad propietaria.

Request y response resumidos.

Códigos de respuesta y errores esperados.

Reglas de autorización y contexto de tenant.

Requisitos de idempotencia cuando aplique.

Los bloques AsyncAPI deberán incluir:

Nombre del canal y evento.

Unidad productora y consumidores.

Propósito del evento.

Payload conceptual.

Identificador único y versión del esquema.

Metadatos de trazabilidad.

Reglas de idempotencia, duplicados y eventos tardíos.

Los contratos del webhook deberán documentar la entrada, la verificación de autenticidad y el procesamiento idempotente, manteniendo separada la estructura externa del proveedor del evento interno normalizado.

Los esquemas completos de datos, tipos detallados, validaciones, cardinalidades y modelos físicos se desarrollarán en Functional Design y data modelling.

Los nombres de rutas utilizarán plural y kebab-case, con identificadores estables, siguiendo las convenciones de team-practices.

## Q7. Resolución de `tenant_id` en los contratos

¿Cómo se refleja el aislamiento multi-tenant en los contratos?

- A. El `tenant_id`/tienda se resuelve en el **límite** (del token de sesión en APIs autenticadas; del **subdominio** en la API pública del storefront) y **nunca** se acepta como campo del cuerpo en operaciones de tenant; los contratos lo documentan así. Las operaciones globales del super-admin son un contrato aparte, explícitamente marcado como cross-tenant, autorizado y auditado.
- B. Pasar `tenant_id` como parámetro explícito en cada request.
- C. No lo sé / usa A.
- X. Other (please specify)

[Answer]:A. La resolución y validación de tenant_id se realizará en el límite de confianza de cada API, mediante el mecanismo correspondiente al tipo de operación.

APIs autenticadas de comercio: el contexto del tenant se obtendrá de la identidad y el contexto de autorización validados. El cliente no podrá seleccionar libremente otro tenant_id mediante parámetros o campos del cuerpo.

API pública de storefront: la tienda se resolverá mediante su subdominio o contexto de dominio validado. El comprador no necesitará enviar un tenant_id explícito.

Comprador invitado: la resolución del tenant se realizará a partir del contexto de la tienda. La consulta posterior de órdenes seguirá sujeta a OQ-US-1 y requerirá un mecanismo seguro que no permita enumerar órdenes de otros compradores.

Operaciones globales de super-admin: se definirán como operaciones especiales cross-tenant, con autorización global explícita, alcance controlado y auditoría.

Los contratos documentarán expresamente estas reglas. Ninguna operación deberá confiar en un tenant_id suministrado libremente por el cliente como prueba de pertenencia o autorización.

La resolución centralizada de tenant_id deberá ser coherente con TenantContext y con el invariante R3 de aislamiento multi-tenant.

## Assumptions & Open Questions

- [assumption] Los esquemas de datos detallados (tipos, validaciones, cardinalidades) y el modelo físico (claves DynamoDB, OQ2) se fijan en Functional Design / data-modelling, no aquí.
- [assumption] El proveedor de pasarela concreto y sus tarifas se verifican con fuentes oficiales en diseño (regla de equipo); el contrato del webhook se define de forma agnóstica del proveedor (verificación de firma por su mecanismo oficial).
- [assumption] Los umbrales numéricos de timeout/latencia se fijan en NFR Design, no en los contratos de esta etapa.
- OQ-US-1 — Mecanismo de consulta segura de la orden del comprador invitado: abierto; el contrato de la API pública del storefront deja el endpoint de consulta de orden como punto abierto (ver tabla de open questions del summary).

## Consolidated Summary Confirmation

Resumen de las decisiones de contratos (Q1–Q7). Confírmalo para generar `contract-summary.md`.

- **Superficies externas (Q1):** (1) API pública del storefront (anónima, por subdominio: catálogo, disponibilidad, carrito, checkout, orden, carga de comprobante; consulta de orden del invitado = OQ-US-1 abierto); (2) APIs administrativas autenticadas (Owner/Admin y staff por rol; operaciones del super-admin como cross-tenant explícitas y auditadas); (3) webhook entrante de pasarela (firma + idempotencia); (4) integración saliente con pasarela (checkout alojado/tokenización, sin datos de tarjeta en la plataforma). Agnóstico del proveedor; API Gateway concreto → Infrastructure Design.
- **Mecanismo por frontera (Q2):** REST síncrono (OpenAPI) para las 18 aristas de construcción del DAG y para las APIs públicas/administrativas; eventos asíncronos (AsyncAPI) para resultado de pago (u6→u5) y eventos orden/pago→módulo de notificación; webhook HTTP firmado para la pasarela. Sin esquema de BD compartido; las relaciones asíncronas no crean ciclos síncronos.
- **Propiedad (Q3):** el proveedor posee su spec (u1 Store/TaxConfig, u2 identidad/roles, u3 catálogo, u4 inventario/reservas, u5 carrito/órdenes, u6 pagos/webhook/resultado-de-pago). u8/u9 consumen contratos, no poseen APIs de dominio. El webhook documenta el esquema externo del proveedor y el contrato interno normalizado por separado. Versionado en el repo (OpenAPI/AsyncAPI), validado en CI.
- **Versionado (Q4):** mayor en ruta (`/v1/...`) para REST, `schemaVersion` en eventos; aditivos compatibles no suben mayor y los consumidores toleran campos desconocidos; incompatibles exigen nueva mayor + coexistencia; diff de spec en CI; no se retira una versión sin migrar a sus consumidores.
- **Error/resiliencia (Q5):** envelope de error uniforme (`error.code/message/details[]/requestId/correlationId`) con el mapeo HTTP del team-practices; síncrono con timeouts por frontera (umbrales → NFR Design) y reintentos solo idempotentes (reserva idempotente, conflictos diferenciados como `StockInsuficiente`/reserva vencida); eventos con `id` único, idempotencia, tolerancia a duplicados/tardíos/fuera de orden, sin retroceso de terminales; webhook con verificación de firma e idempotencia por id del proveedor.
- **Detalle de specs (Q6):** a nivel de contrato (operaciones clave, request/response resumidos, códigos de error, idempotencia, contexto de tenant); esquemas de datos completos → Functional Design. Rutas plural kebab-case, IDs estables.
- **`tenant_id` (Q7):** resuelto en el límite (token en autenticadas, subdominio en pública); nunca del cuerpo; invitado resuelve tienda por contexto (consulta posterior = OQ-US-1, sin enumeración); super-admin cross-tenant explícito y auditado; coherente con TenantContext/R3.

¿Esto refleja correctamente los contratos que quieres? (`Looks correct` / `Request changes`)

[Answer]: Looks correct
