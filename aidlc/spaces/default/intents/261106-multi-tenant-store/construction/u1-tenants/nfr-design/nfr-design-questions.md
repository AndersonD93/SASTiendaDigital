# NFR Design — Preguntas · u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants` (service, M).
> Objetivo: traducir los requisitos NFR (nfr-requirements) en **patrones de diseño concretos** (rendimiento, seguridad, escalabilidad, confiabilidad, observabilidad) y el inventario de componentes lógicos. Diseño agnóstico de implementación (patrones, no código).
> Muchas decisiones ya quedaron fijadas en nfr-requirements: stack Python + Pydantic, Lambda+API Gateway on-demand, DynamoDB on-demand, autorización en el límite (ADR-008), cifrado KMS/TLS, sin DR en MVP, observabilidad con alarma cross-tenant. Estas preguntas cubren solo lo que aún queda por decidir a nivel de patrón.
>
> **Cómo responder:** edito este archivo por ti. Escribe tu elección en `[Answer]:`. La última opción es siempre `X. Other (please specify)`.

---

## Q1 — Patrón de reserva atómica de subdominio (invariante de unicidad global)

u1-tenants debe garantizar unicidad global del subdominio bajo concurrencia (BR3.2). Sin fijar el modelo físico (eso es data-modelling), ¿qué **patrón de diseño** adoptamos?

- **A.** **Ítem de unicidad dedicado** con escritura condicional "crear-solo-si-no-existe" (`attribute_not_exists`) sobre una clave canónica del subdominio (p. ej. un registro cuya clave es el subdominio normalizado). La creación de la tienda y la reserva del subdominio se hacen en una **escritura transaccional** (TransactWriteItems) que incluye tanto el ítem Store como el ítem de unicidad, de modo que ambos tienen éxito o ninguno. Ante colisión, la condición falla → se reintenta con sufijo (BR3.3). (recomendado: patrón estándar de unicidad en DynamoDB, atómico y sin lecturas-antes-de-escribir.)
- **B.** Verificación por índice secundario global (GSI) + escritura (no estrictamente atómica; riesgo de carrera).
- **X. Other (please specify)**

[Answer]:A. Adoptar el patrón de ítem de unicidad dedicado con escritura condicional y operación transaccional.

La asignación del subdominio deberá garantizar unicidad global incluso ante solicitudes concurrentes.

El patrón lógico será:

Normalizar el subdominio candidato y obtener su representación canónica.

Crear una reserva de unicidad mediante una escritura condicional que garantice que el subdominio no exista previamente (attribute_not_exists).

Crear la entidad Store y el registro de unicidad dentro de una misma operación transaccional.

Garantizar que ambas escrituras tengan éxito o que ninguna se aplique.

Si la reserva falla por colisión, generar un nuevo candidato con sufijo diferenciador y reintentar de manera controlada.

Si se agotan los reintentos, devolver un error de negocio controlado, sin crear una tienda incompleta ni dejar una reserva huérfana.

La operación deberá ser compatible con la idempotencia del proceso de registro y distinguir una repetición de la misma solicitud de un intento de crear una tienda diferente.

El diseño físico de las claves, los índices y la implementación de la transacción se definirán en Data Modelling e Infrastructure Design. No se requiere una lectura previa de disponibilidad como garantía de unicidad.

---

## Q2 — Patrón de registro coordinado tienda↔identidad (fallo parcial, BR8.2)

El registro crea la Store (u1) y luego la identidad (u2); debe tolerar fallo parcial e ser idempotente (BR8.2). ¿Qué patrón de coordinación?

- **A.** **Saga/orquestación simple en la capa de borde** (p. ej. una función coordinadora o Step Functions si se justifica): paso 1 createStore (u1, idempotente por clave de registro), paso 2 crear identidad (u2). Si el paso 2 falla, la Store queda en `pending_activation` (estado seguro, no publicable); el registro se reintenta con la **misma clave de idempotencia**, que detecta la Store ya creada y no la duplica, y reintenta solo el paso pendiente. Sin reserva distribuida compleja (no hay dinero ni stock en juego aquí). (recomendado: coherente con BR8.2 y con la simplicidad del MVP.)
- **B.** Transacción distribuida estricta (2PC) entre u1 y u2.
- **C.** Crear ambos en un solo paso atómico (rechazado: viola propiedad de entidades y ADR-008).
- **X. Other (please specify)**

[Answer]: A. Adoptar una Saga u orquestación simple en la capa de borde, sin transacciones distribuidas estrictas.

El registro será un proceso coordinado entre u1-tenants y u2-auth, manteniendo la propiedad de las entidades en cada unidad.

Flujo lógico:

La capa de coordinación recibe la solicitud de registro y establece una clave de idempotencia estable para el proceso.

Invoca createStore en u1-tenants. La operación crea la tienda en estado pending_activation, reserva el subdominio y conserva la relación entre la clave de idempotencia y el resultado de la creación.

Invoca la operación de creación de identidad en u2-auth, asociándola al storeId generado por u1-tenants.

Cuando ambas operaciones terminan correctamente, la capa de coordinación confirma el registro.

Si la creación de identidad falla, la tienda permanece en pending_activation, sin posibilidad de publicación ni operación pública.

Cuando se reintenta el registro con la misma clave de idempotencia, la coordinación recupera el resultado previo de createStore, evita duplicar la tienda o reservar otro subdominio y continúa desde el paso pendiente.

Requisitos adicionales:

Las operaciones de creación de tienda y de identidad deben ser idempotentes.

La misma clave de idempotencia no podrá utilizarse para solicitudes con contenido incompatible.

Los fallos ambiguos, como un timeout después de que una operación pudo haberse completado, deberán resolverse consultando el resultado asociado a la clave antes de repetir la operación.

La coordinación deberá permitir identificar registros incompletos y reintentar su finalización de forma segura.

No se implementará una transacción distribuida 2PC entre unidades.

u1-tenants no creará identidades ni administrará credenciales de autenticación.

Se utilizará una función coordinadora sencilla como primera alternativa. Step Functions solo se incorporará si el diseño técnico demuestra que su capacidad de orquestación, recuperación y seguimiento justifica su costo y complejidad para el MVP.

---

## Q3 — Rendimiento: ¿caché de lecturas de estado de tienda?

Las lecturas de estado de activación (C1, consumida por u2-auth en cada autenticación) y datos de tienda (C2/C9) son frecuentes. ¿Introducimos caché en el MVP?

- **A.** **Sin caché dedicada en el MVP**: DynamoDB on-demand con lecturas por clave primaria es de baja latencia y el perfil de carga es bajo (10–50 req/s). Se deja el punto de extensión identificado (si las mediciones de NFR5 lo exigen, se añade caché —p. ej. en memoria del runtime con TTL corto, o una capa dedicada— en una iteración posterior). Evita complejidad e invalidación de caché prematura, y costo fijo. (recomendado: YAGNI; medir antes de cachear.)
- **B.** Caché desde ya (p. ej. TTL corto en memoria de la Lambda o capa dedicada) para el estado de activación.
- **X. Other (please specify)**

[Answer]: A. No incorporar una caché dedicada en el MVP.

Las consultas de estado de activación C1, datos de tienda y configuración tributaria C2, y lectura pública C9 utilizarán inicialmente acceso directo al almacenamiento mediante consultas eficientes por clave.

El diseño deberá evitar lecturas innecesarias, recuperar únicamente los atributos requeridos por cada contrato y mantener las respuestas de cada operación limitadas a la información que necesita su consumidor.

No se implementará inicialmente caché en memoria de Lambda, Redis, ElastiCache ni otra infraestructura dedicada.

Se dejará documentado el punto de extensión para introducir caché en una iteración posterior si las mediciones reales muestran que las lecturas afectan los objetivos de latencia o costo.

Si posteriormente se incorpora caché para el estado de activación, deberá contemplar invalidación o actualización inmediata ante activación y suspensión, para evitar que una tienda suspendida continúe siendo considerada activa por información desactualizada.

La decisión se basa en medir antes de optimizar y evitar complejidad de consistencia e invalidación prematura.

---

## Q4 — Seguridad: diseño de la autorización en el límite (defensa en profundidad)

u1 confía en el contexto resuelto por u2 (ADR-008). A nivel de diseño de seguridad, ¿cómo estructuramos la validación en el límite?

- **A.** **Defensa en profundidad en el handler**: (1) API Gateway valida el token/autenticación (authorizer de Cognito u otro, a fijar en Infrastructure Design); (2) el handler recibe el contexto ya resuelto (identidad, rol, `tenantId`) y lo valida con Pydantic en el límite; (3) una comprobación de autorización explícita por operación (rol requerido) antes de invocar el caso de uso; (4) el caso de uso de dominio asume el contexto ya validado y no re-valida (boundary validation). El `tenantId` nunca se toma del cuerpo. (recomendado: capas independientes, cada una falla cerrado.)
- **B.** Autorización centralizada solo en un authorizer de API Gateway, sin recomprobación por operación en el handler.
- **X. Other (please specify)**

[Answer]:A. Adoptar defensa en profundidad, separando autenticación, validación del contexto y autorización de cada operación.

El flujo lógico será:

Autenticación en la capa de entrada: API Gateway delega la validación del token a un mecanismo de autenticación autorizado, como Cognito u otro proveedor que se defina en Infrastructure Design.

Construcción del contexto confiable: el mecanismo de autorización proporciona la identidad autenticada, el rol y el tenantId correspondiente. El contexto no debe construirse a partir de valores arbitrarios enviados por el cliente.

Validación estructural: el handler valida mediante Pydantic que el contexto recibido tenga la estructura, los tipos y los atributos obligatorios esperados.

Autorización por operación: antes de invocar el caso de uso, el handler comprueba explícitamente que el rol tenga permiso para ejecutar la acción solicitada.

Aplicación del contexto al caso de uso: el caso de uso recibe un contexto de ejecución previamente validado y autorizado, y utiliza su tenantId para delimitar las operaciones sobre los datos de la tienda.

Rechazo seguro: cualquier contexto ausente, inválido, incompleto o no autorizado produce una denegación de acceso, sin continuar con la operación.

Reglas obligatorias:

El tenantId nunca se acepta como fuente de autoridad desde el cuerpo de la solicitud.

Un owner_admin solo puede operar sobre su propio tenant.

Las operaciones globales cross-tenant están reservadas al super_admin, requieren autorización explícita y deben quedar auditadas.

Los casos de uso y repositorios deben conservar el alcance del tenant en las operaciones de acceso a datos; no deben permitir que una consulta omita accidentalmente el aislamiento.

Los permisos de invocación directa de las Lambdas estarán restringidos para evitar que un consumidor pueda eludir las validaciones de la capa de entrada.

La validación Pydantic no reemplaza la autorización, y el authorizer de API Gateway no reemplaza la autorización específica de cada operación.

---

## Q5 — Confiabilidad: política de reintentos y manejo de fallos de dependencias

u1 depende de su almacén de datos (DynamoDB) y de la capa de borde. ¿Qué patrones de resiliencia diseñamos para el MVP?

- **A.** (1) **Reintentos con backoff exponencial + jitter** para errores transitorios del SDK de AWS (throttling, 5xx de servicio), con un número acotado de intentos; el SDK de AWS ya trae reintentos configurables (se ajustan, no se reimplementan). (2) **Idempotencia** en las operaciones de escritura críticas (createStore por clave de registro) para que un reintento no duplique. (3) **Fail-fast** con error tipado de dominio para fallos no recuperables (p. ej. subdominio agotado tras N reintentos → error controlado). (4) Sin circuit breaker dedicado en el MVP (u1 no llama a servicios externos inestables; su única dependencia es DynamoDB gestionado). (recomendado: resiliencia proporcional al riesgo real de u1.)
- **B.** Añadir circuit breaker explícito y bulkheads desde ya.
- **X. Other (please specify)**

[Answer]:A. Adoptar una política de resiliencia proporcional a las dependencias y riesgos de u1-tenants.

1. Reintentos ante fallos transitorios

Utilizar los mecanismos de reintento configurables del SDK de AWS con backoff exponencial, jitter y un número acotado de intentos para errores transitorios, como throttling y determinados errores 5xx de los servicios AWS.

No implementar una segunda capa indiscriminada de reintentos que multiplique los intentos realizados por el SDK.

2. Clasificación de errores

Distinguir explícitamente entre:

Errores transitorios de infraestructura: pueden admitir reintentos acotados.

Colisiones de subdominio: son conflictos de negocio; requieren generar otro candidato, no repetir indefinidamente la misma solicitud.

Errores de validación o autorización: no deben reintentarse automáticamente.

Errores de condición o conflictos de estado: deben resolverse según la regla de negocio correspondiente.

Resultados ambiguos por timeout: antes de repetir una escritura, debe comprobarse el resultado mediante la clave de idempotencia.

3. Idempotencia de operaciones críticas

Garantizar idempotencia en createStore y en la reserva de subdominios. Una repetición de la misma solicitud no deberá crear tiendas duplicadas ni generar reservas adicionales.

4. Manejo de errores no recuperables

Utilizar errores tipados y un envelope uniforme para informar fallos de negocio y de infraestructura sin revelar detalles internos sensibles.

Si se agotan los reintentos, la operación deberá finalizar de manera controlada, dejando el estado consistente y proporcionando información suficiente para diagnosticar y recuperar el proceso.

5. Circuit breaker y bulkheads

No incorporar circuit breaker ni bulkheads dedicados en el MVP, dado que u1-tenants no depende de servicios externos de terceros y su dependencia principal es el almacenamiento administrado de AWS.

La necesidad de estos patrones se revisará si aparecen nuevas dependencias o se identifican fallos en cascada que justifiquen su incorporación.

---

## Q6 — Observabilidad: diseño de métricas, SLI/SLO y correlación

nfr-requirements fijó qué emitir (logs JSON, métricas, alarmas, auditoría separada, alarma cross-tenant). A nivel de diseño, ¿cómo lo estructuramos?

- **A.** (1) **Propagación de `correlationId`** desde API Gateway (header entrante o generado en el límite) a través del handler y a los logs/eventos; en u1 la cadena es corta (handler→DynamoDB) pero se prepara para EventBridge/Step Functions en otras unidades. (2) **Métricas** vía el mecanismo nativo del runtime/CloudWatch (EMF o métricas personalizadas, a concretar en Infrastructure Design): latencia por operación, conteo por tipo/resultado, 4xx/5xx, denegaciones de aislamiento. (3) **SLI/SLO propuestos** como indicadores (no SLA en dev): SLI de disponibilidad (tasa de 2xx/3xx sobre total) y SLI de latencia (cumplimiento del p95); SLO numérico formal diferido a antes de producción. (4) **Auditoría** del super-admin como flujo separado (log/registro dedicado, no el log operativo), inmutable y sin PII/secretos. (recomendado.)
- **B.** Observabilidad más ligera: logs + métricas de error, sin definir SLI/SLO ni propagación formal de correlationId en el MVP.
- **X. Other (please specify)**

[Answer]:A. Adoptar un diseño de observabilidad estructurado con propagación de correlación, métricas operativas y auditoría independiente.

1. Correlación de solicitudes

Cada solicitud deberá contar con un correlationId.

Si la solicitud contiene un identificador de correlación válido, se podrá conservar conforme a las reglas de validación.

Si no existe o no es válido, se generará uno en la capa de entrada.

El identificador se propagará al handler, los registros operativos y las operaciones posteriores que participen en el mismo flujo.

En interacciones futuras con EventBridge o Step Functions, se conservará la correlación entre los componentes involucrados.

El correlationId servirá para rastrear una operación, pero no será utilizado como dato de autorización.

2. Métricas operativas

Utilizar mecanismos compatibles con CloudWatch para registrar:

Latencia por tipo de operación, incluyendo p50, p95 y p99.

Cantidad de operaciones por tipo y resultado.

Tasa de errores 4xx y 5xx.

Cantidad de denegaciones por autorización y aislamiento.

Resultados de operaciones de creación, activación, suspensión y reactivación.

Las dimensiones de métricas deberán mantener cardinalidad controlada. Se utilizarán dimensiones como unidad, operación y resultado; no se incluirán correlationId ni tenantId como dimensiones métricas de alta cardinalidad. Estos identificadores podrán permanecer en los logs estructurados para facilitar el diagnóstico.

3. SLI y SLO

Definir inicialmente indicadores de nivel de servicio:

SLI de disponibilidad: proporción de solicitudes válidas que finalizan correctamente, excluyendo errores atribuibles a entradas inválidas o solicitudes legítimamente denegadas.

SLI de latencia: proporción de operaciones que cumplen los objetivos de latencia definidos en NFR Requirements.

Los SLI podrán medirse durante el MVP para conocer el comportamiento del servicio. Los SLO numéricos formales se establecerán antes de producción, con una ventana de medición y un volumen de solicitudes representativo.

4. Auditoría de operaciones del super-admin

Mantener la auditoría de operaciones globales separada de los logs operativos.

Cada registro deberá incluir actor, acción, storeId, timestamp, resultado y cambio de estado cuando corresponda.

El diseño deberá garantizar un comportamiento de registro append-only, acceso restringido y protección frente a modificaciones no autorizadas. La implementación de retención y protección adicional se concretará en Infrastructure Design.

Los registros de auditoría no deberán incluir PII innecesaria, contraseñas, tokens ni secretos.

---

## Q7 — Componentes lógicos: granularidad de las Lambdas de u1-tenants

A nivel de diseño de componentes lógicos (puente a Infrastructure Design), ¿cómo estructuramos las funciones de u1?

- **A.** **Una función por grupo de operaciones cohesivo** (no una mega-Lambda ni una Lambda por endpoint): p. ej. (1) operaciones de tienda del Owner (createStore vía coordinación, updateStore, publish/unpublish), (2) operaciones globales del super-admin (activate/suspend/reactivate, plan/estado de pago), (3) lecturas por contrato (activation-status C1, store/tax-config C2, lectura pública C9). Cada grupo es un dominio de fallo acotado; comparten el núcleo de dominio y los validadores. El mapeo fino a recursos AWS y el detalle de empaquetado se cierran en Infrastructure Design. (recomendado: equilibrio entre blast radius acotado y sobrecarga operativa baja.)
- **B.** Una Lambda por operación/endpoint (máxima granularidad, más recursos que gestionar).
- **C.** Una sola Lambda para toda la unidad (mínima granularidad, mayor blast radius).
- **X. Other (please specify)**

[Answer]:A. Organizar las funciones lógicas por grupos de operaciones cohesivos, evitando tanto una única Lambda para toda la unidad como una Lambda por cada endpoint.

Se identifican inicialmente tres grupos funcionales:

1. Operaciones de gestión de tienda

Incluye las operaciones de creación coordinada y actualización de la configuración básica de la tienda, así como las solicitudes de publicación y despublicación que correspondan a u1-tenants.

La coordinación de las validaciones que dependen de otras unidades corresponde a u7-admin; u1-tenants conserva la propiedad de Store y de su estado.

2. Operaciones globales del super-admin

Incluye activar, suspender y reactivar tiendas, así como registrar y actualizar el plan y el estado de pago de la suscripción.

Este grupo requiere autorización global explícita y auditoría de cada operación sensible.

3. Operaciones de consulta por contrato

Agrupa las lecturas requeridas por los consumidores internos y externos:

C1: estado de activación para u2-auth.

C2: datos de tienda y configuración tributaria para u3-catalog.

C9: proyección pública de datos de tienda para u8-storefront.

Las respuestas deberán respetar el propósito y nivel de acceso de cada contrato. C9 solo expondrá información pública autorizada; nunca deberá incluir datos internos de suscripción, información administrativa ni datos personales que no correspondan al storefront.

Los tres grupos compartirán el núcleo de dominio, validadores, reglas de autorización y componentes comunes de observabilidad.

La separación lógica no obliga a crear inmediatamente tres recursos AWS independientes. El número definitivo de Lambdas, sus permisos IAM, empaquetado y configuración se determinarán en Infrastructure Design, considerando el aislamiento de fallos, el costo y la simplicidad operativa.

---

## Q8 — Seguridad: gestión de claves de cifrado (KMS)

El mandato exige cifrado en reposo (KMS/AES-256). A nivel de diseño, ¿qué patrón de claves?

- **A.** **Clave KMS gestionada por AWS o CMK por servicio** para el cifrado en reposo de los datos de u1 (DynamoDB, y S3 para `logoRef` si aplica), con la decisión fina (AWS-managed vs. customer-managed key, política de rotación) tomada en Infrastructure Design según costo/control. Cifrado en tránsito TLS 1.2+ en todos los límites. Las credenciales/secretos (si los hubiera) por referencia a Secrets Manager/SSM, nunca en claro. Para u1 no hay secretos de pasarela (eso es u6). (recomendado: fija el patrón, delega el detalle de CMK a Infrastructure Design.)
- **B.** Fijar desde ya customer-managed keys (CMK) por tenant (cifrado por-tenant), mayor aislamiento criptográfico y costo.
- **X. Other (please specify)**

[Answer]:A. Adoptar cifrado en reposo mediante mecanismos compatibles con AWS KMS, dejando la selección entre claves administradas por AWS y claves administradas por el cliente para Infrastructure Design.

El diseño deberá contemplar:

Cifrado en reposo de los datos persistidos en DynamoDB mediante el mecanismo aprobado para el servicio.

Cifrado en reposo de los archivos de logotipo almacenados en S3, cuando aplique.

Cifrado en tránsito mediante TLS 1.2 o superior en todos los límites de comunicación.

Restricción de los permisos de uso de claves según el principio de mínimo privilegio.

Uso de referencias a Secrets Manager o SSM para los secretos que eventualmente requiera la unidad, sin almacenar credenciales en texto claro.

Separación de responsabilidades entre cifrado de datos y gestión de secretos.

No se implementará cifrado con una clave KMS independiente por tenant en el MVP. El nivel de aislamiento criptográfico por tenant no forma parte del alcance aprobado.

La decisión entre AWS-managed keys y customer-managed keys deberá considerar costo, control, auditoría, rotación y requisitos operativos. No se asumirá que una CMK por servicio o por tenant es obligatoria sin justificar previamente su beneficio.

La gestión de credenciales de pasarelas de pago corresponde a u6-payments, no a u1-tenants.

---

## Assumptions & Open Questions

- [assumption] Los SLO numéricos formales se difieren a antes de producción (coherente con Q9 de nfr-requirements).
- [assumption] La elección del proveedor de identidad (Cognito u otro) para el authorizer se fija en Infrastructure Design; u1 solo consume el contexto resuelto (ADR-008).

-[assumption] El modelo físico de datos, las claves DynamoDB, los GSIs y la estrategia single-table o multi-table se definen en Data Modelling.

-[assumption] El mapeo definitivo de componentes lógicos a funciones Lambda, API Gateway, IAM y recursos AWS se concreta en Infrastructure Design.

- [assumption] La reserva de subdominio utiliza unicidad condicional y una operación transaccional que protege conjuntamente la tienda y su identificador público.

- [assumption] El registro tienda-identidad se coordina mediante una Saga u orquestación simple, con idempotencia y recuperación ante fallos parciales.

- [assumption] No se incorpora caché dedicada en el MVP. Su necesidad se revisará con base en mediciones reales de latencia y carga.

- [assumption] La autorización se realiza en el límite de confianza mediante autenticación, validación estructural del contexto y comprobación explícita de permisos por operación.

- [assumption] Los reintentos se limitan a errores transitorios; los conflictos de negocio, errores de autorización y resultados ambiguos tienen tratamiento específico.

- [assumption] Los logs, métricas y auditoría tienen propósitos separados y no deben exponer datos personales ni secretos.

- [assumption] Los SLI se pueden medir durante el MVP, pero los SLO numéricos formales se definen antes de producción.

- [assumption] No se incorporan circuit breakers, bulkheads, caché dedicada ni cifrado independiente por tenant en el MVP.

- [assumption] La selección del proveedor de identidad y el detalle de claves KMS se resuelven en Infrastructure Design.

## Consolidated Summary Confirmation

El resumen consolidado de las decisiones de NFR Design para `u1-tenants` (Q1=A, Q2=A, Q3=A, Q4=A, Q5=A, Q6=A, Q7=A, Q8=A, con los matices registrados en cada respuesta) fue presentado al humano y confirmado.

[Answer]: Looks correct
