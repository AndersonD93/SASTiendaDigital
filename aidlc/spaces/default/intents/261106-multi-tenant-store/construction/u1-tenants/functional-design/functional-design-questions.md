# Functional Design — Preguntas · u1-tenants (TenantComponent)

> Fase: Construction / Functional Design (Bolt 1). Unidad: `u1-tenants` (service, M).
> Entidades propias: `Store`, `Subscription`, `TaxConfig`.
> Historias que esta unidad implementa (según el mapa historia→unidad): US1.1 (parte: creación de la tienda), US1.2, US1.3, US1.4, y las partes de US3.2 (validar tienda activa), US5.2 (leer TaxConfig), US7.1 (config de impuestos), US7.2 (operaciones globales del super-admin).
> Contratos que esta unidad posee/expone: C1 (estado de activación → u2-auth), C2 (datos de tienda + TaxConfig → u3-catalog), C8 (coordinación admin → u7-admin), C9 (lectura pública → u8-storefront), y la superficie C15 del super-admin (crear/activar/suspender/reactivar tienda).
>
> Objetivo de esta etapa: fijar el **modelo de entidades**, las **reglas de negocio** y la **especificación de comportamiento** (flujos y máquinas de estado) de `u1-tenants`, a nivel de diseño (agnóstico de tecnología; nada de código, SQL ni servicios AWS concretos). El modelo físico de datos (claves DynamoDB) se cierra en data-modelling / Infrastructure Design y NO se decide aquí.
>
> **Cómo responder:** edito este archivo por ti (modo elegido antes). Escribe tu elección en la etiqueta `[Answer]:` de cada pregunta. La última opción de cada pregunta es siempre `X. Other (please specify)`.

---

## Q1 — Estados del ciclo de vida de la tienda (Store.activationState)

El dominio distingue la **existencia de la identidad Owner/Admin** (la crea u2-auth al registrarse) de la **activación del tenant** (la controla u1-tenants). Las historias exigen: tras el registro la tienda queda "no activada" (AC1.1.4); el super-admin la activa (US1.4); el super-admin puede suspender y reactivar (US7.2 / C15). Propongo esta máquina de estados mínima para `Store.activationState`:

- `pending_activation` → estado inicial tras el registro; el Owner puede autenticarse y configurar, pero no publicar.
- `active` → activada por el super-admin; habilita operar y publicar.
- `suspended` → suspendida por el super-admin (p. ej. impago); el storefront muestra aviso coherente; se puede reactivar.
- (reactivar lleva de `suspended` → `active`.)

> Nota: la **publicación** de la tienda (US3.2, estado "publicada/no publicada" visible al comprador) es una faceta distinta de la activación. Ver Q2.

¿Adoptamos esta máquina de estados de activación (`pending_activation` → `active` ↔ `suspended`)?

- **A.** Sí, exactamente estos tres estados y esas transiciones (recomendado: cubre AC1.1.4, US1.4, US7.2 sin estados de más).
- **B.** Añadir un estado terminal `deactivated`/`closed` (cierre definitivo de la tienda), además de los tres.
- **X. Other (please specify)**

[Answer]: A. Adoptar exactamente los tres estados propuestos: pending_activation, active y suspended, con las transiciones definidas.

pending_activation: estado inicial al registrar la tienda. El Owner/Admin puede autenticarse y completar la configuración, pero no publicar ni operar comercialmente.

active: estado asignado mediante activación explícita del super-admin. Habilita las operaciones permitidas para una tienda activa, incluida la publicación si cumple los requisitos de US3.2.

suspended: estado asignado mediante suspensión explícita del super-admin. Impide la operación pública de la tienda, independientemente de que su estado de publicación sea published.

La reactivación permite pasar de suspended a active, conservando el estado de publicación anterior. No se agrega un estado terminal deactivated o closed en el MVP.

La existencia de la identidad del Owner/Admin y la activación de la tienda permanecen como responsabilidades independientes de u2-auth y u1-tenants, respectivamente.

---

## Q2 — ¿Dónde vive el estado "publicada" de la tienda?

US3.2 (publicar la tienda) exige que el Owner "publique" cuando haya tienda activa + ≥1 categoría + ≥1 producto con stock. La pregunta de diseño es **qué unidad es dueña del flag de publicación** y su relación con la activación (de u1-tenants):

- **A.** `u1-tenants` posee un atributo `publicationState` (`unpublished` / `published`) en `Store`, separado de `activationState`. u1-tenants valida solo lo que le compete (tienda `active`); la verificación de "≥1 categoría y ≥1 producto con stock" se compone en la capa de coordinación (u7-admin) consultando u3/u4 por contrato antes de pedir a u1 el cambio a `published`. (recomendado: mantiene la propiedad del dato de tienda en u1 y la composición multi-unidad fuera.)
- **B.** El estado de publicación NO vive en u1-tenants; es un estado derivado/propio de otra unidad (storefront o admin) y u1 solo expone `activationState`.
- **X. Other (please specify)**

[Answer]: A. u1-tenants es propietario del atributo publicationState de la entidad Store, separado de activationState.

El estado tendrá los valores unpublished y published. La publicación será una acción explícita del Owner/Admin, no una consecuencia automática de activar la tienda.

La coordinación de u7-admin verificará, mediante los contratos correspondientes, que:

La tienda se encuentre en estado active.

Exista al menos una categoría válida.

Exista al menos un producto activo con disponibilidad de inventario.

Se cumplan los requisitos de configuración necesarios para habilitar la operación comercial, incluida la configuración tributaria definida en Q5 y Q6.

Una vez verificadas las condiciones, u7-admin solicitará a u1-tenants el cambio a published. u1-tenants validará como mínimo que la tienda esté active antes de aceptar la transición.

La suspensión de una tienda debe impedir su operación pública incluso si conserva publicationState=published. La reactivación no debe publicar automáticamente una tienda que se encontraba unpublished.

---

## Q3 — Generación y formato del subdominio (AC1.1.2, AC1.1.3)

Al crear la tienda se asigna un **subdominio de plataforma único** (p. ej. `mitienda.<plataforma>`), y un subdominio ya en uso se rechaza (AC1.1.3). ¿Cómo se determina el subdominio en el MVP?

- **A.** El Owner **propone** su subdominio durante el registro; u1-tenants valida formato (minúsculas, alfanumérico y guiones, longitud acotada, sin palabras reservadas) y unicidad global; si está tomado o es inválido, se rechaza con mensaje claro y el Owner reintenta. (recomendado: coincide con AC1.1.3, que presupone intento explícito de subdominio.)
- **B.** El sistema **genera** automáticamente un subdominio a partir del nombre de la tienda (slug) y resuelve colisiones con sufijo; el Owner no lo elige en el MVP.
- **C.** Híbrido: se propone un slug sugerido por defecto a partir del nombre, pero el Owner puede editarlo antes de confirmar (con la misma validación de formato/unicidad).
- **X. Other (please specify)**

[Answer]: B. El sistema genera automáticamente el subdominio a partir del nombre de la tienda, sin solicitar al Owner que lo proponga en el registro.

El sistema normalizará el nombre para obtener un slug válido: minúsculas, caracteres alfanuméricos y guiones, sin espacios, acentos ni caracteres especiales. Se establecerán límites de longitud y una lista de palabras reservadas.

Si el subdominio generado ya está ocupado, el sistema intentará generar una alternativa mediante un sufijo diferenciador, por ejemplo mitienda, mitienda-2, mitienda-3. La asignación definitiva estará sujeta a la reserva atómica de unicidad definida en Q4.

El subdominio asignado se almacenará como identificador único de la tienda y no se modificará automáticamente en operaciones posteriores de actualización del nombre comercial.

---

## Q4 — Unicidad del subdominio: ¿reserva atómica?

La unicidad del subdominio es un invariante global (cross-tenant) y hay una condición de carrera si dos registros piden el mismo a la vez. A nivel de diseño (sin fijar el mecanismo físico):

- **A.** La asignación del subdominio es una **operación atómica de reserva con unicidad garantizada** (escritura condicional "crear solo si no existe" sobre una clave de unicidad del subdominio), de modo que ante concurrencia exactamente un registro obtiene el subdominio y los demás reciben el rechazo de "ya en uso". El mecanismo físico (ítem de unicidad, índice) se detalla en data-modelling. (recomendado: alinea con el patrón de invariante de unicidad bajo concurrencia que ya usamos para stock en R1.)
- **B.** Verificación de disponibilidad no atómica (consulta y luego escritura); se acepta el riesgo de colisión rara en el MVP.
- **X. Other (please specify)**

[Answer]: A. La asignación del subdominio debe ser una operación atómica de reserva con unicidad garantizada a nivel global.

La creación de una tienda y la asignación de su subdominio deben impedir que dos registros concurrentes obtengan el mismo valor. La operación debe garantizar que únicamente una solicitud pueda reservar un subdominio determinado.

Si existe una colisión, el sistema deberá generar un nuevo candidato y reintentar la reserva de manera controlada. Si no consigue asignarlo después de los reintentos establecidos, deberá devolver un error controlado y permitir reintentar el registro.

No se acepta el patrón de consultar disponibilidad y luego escribir sin garantía de atomicidad. El mecanismo físico de implementación se definirá posteriormente en Data Modelling e Infrastructure Design.

---

## Q5 — Modelo de TaxConfig: alcance, precedencia y acumulación

El dominio ya fija: precedencia **producto-sobre-categoría** y **no acumulación** (AC5.2.3, AC5.2.4); un producto exento tiene impuesto 0 (AC5.2.4). `TaxConfig` tiene `scope` (`product` | `category`), `scopeRef` (id del producto o categoría), `ratePercent`, `isExempt`. Pregunta de diseño sobre la **resolución efectiva del impuesto de una línea**:

- **A.** Resolución en cascada por línea: (1) si existe `TaxConfig` con `scope=product` para ese producto → se usa esa (si `isExempt`, tasa efectiva 0%); (2) si no, si existe `scope=category` para su categoría → se usa esa; (3) si no existe ninguna → tasa por defecto de la tienda (ver Q6). Nunca se suman producto + categoría. u1-tenants expone por C2 la TaxConfig **aplicable ya resuelta** a quien calcula (u5-orders en el snapshot). (recomendado: encapsula la precedencia en el dueño del dato.)
- **B.** u1-tenants expone las TaxConfig "crudas" (producto y categoría) y el consumidor (u5-orders) aplica la precedencia; u1 no resuelve la cascada.
- **X. Other (please specify)**

[Answer]:A. Resolver el impuesto aplicable en cascada por cada línea de producto, manteniendo la precedencia producto-sobre-categoría y sin acumulación.

La resolución será:

Si existe una configuración tributaria específica para el producto, se aplica esa configuración.

Si no existe configuración para el producto, se busca la configuración de su categoría.

Si existe una configuración de producto o categoría con isExempt=true, la tasa efectiva será 0 %.

Si no existe ninguna configuración aplicable, se aplica la regla definida en Q6: error de configuración, sin asumir una tasa implícita.

La configuración específica del producto prevalece sobre la de su categoría. Nunca se suman las tasas de ambos niveles.

u1-tenants será responsable de mantener y resolver la configuración tributaria, exponiendo mediante C2 la regla aplicable al consumidor correspondiente. u5-orders utilizará el resultado para calcular y guardar el snapshot tributario de cada orden, sin modificar retroactivamente las reglas aplicadas a órdenes existentes.

---

## Q6 — ¿Existe una tasa tributaria por defecto a nivel de tienda?

Si un producto no tiene TaxConfig propia ni su categoría la tiene, ¿qué impuesto se aplica?

- **A.** Hay una **tasa por defecto de la tienda** (configurable por el Owner, p. ej. 0% o la tasa general del país del comercio) que se aplica cuando no hay TaxConfig de producto ni de categoría. Se modela como una TaxConfig con `scope=store` (o un campo `defaultTaxRate` en `Store`). (recomendado: evita líneas sin regla tributaria definida.)
- **B.** Sin tasa por defecto: si no hay TaxConfig aplicable, la línea se trata como **exenta (0%)** por convención.
- **C.** Sin tasa por defecto y la ausencia de TaxConfig aplicable es un **error de configuración** que bloquea la publicación/checkout hasta configurarla.
- **X. Other (please specify)**

[Answer]: C. No establecer una tasa tributaria por defecto. La ausencia de una configuración tributaria aplicable debe considerarse un error de configuración.

Cada producto deberá tener una regla tributaria aplicable directamente o heredada de su categoría. La exención deberá ser explícita mediante isExempt=true; no se interpretará la ausencia de configuración como una exención del 0 %.

La falta de una regla tributaria aplicable deberá impedir la publicación inicial de la tienda y el procesamiento del checkout, hasta que el Owner/Admin complete la configuración correspondiente.

La validación deberá identificar los productos o categorías sin configuración tributaria aplicable y presentar un error claro que permita corregirla.

Esta decisión define el comportamiento técnico del MVP, pero no establece por sí misma las tarifas ni el tratamiento tributario legal. Las tasas, bases, reglas y excepciones deberán validarse con asesoría contable antes de la operación comercial.

---

## Q7 — Suscripción (Subscription): plan, estados y visibilidad

US1.3 pide que el **super-admin** registre manualmente plan y estado de pago; es visible **solo para el super-admin** (AC1.3.1); una tienda con pago vencido muestra aviso de suspensión al comprador (AC1.3.2). No hay cobro automático en el MVP. Propongo:

- `Subscription` con `plan` (valor libre o catálogo corto, p. ej. `free`/`basic`/`pro` — ver sub-pregunta) y `paymentStatus` (`current` | `overdue`).
- La **suspensión del servicio** (que afecta al storefront) es el `activationState=suspended` de Q1, que el super-admin fija; `paymentStatus=overdue` es un dato informativo del super-admin que **puede motivar** una suspensión manual, pero no la dispara automáticamente en el MVP.

¿Adoptamos este modelo de suscripción manual, con `paymentStatus` informativo y suspensión manual (no automática)?

- **A.** Sí: `plan` + `paymentStatus` (`current`/`overdue`), visibles solo al super-admin, y la suspensión la decide el super-admin manualmente (no se automatiza por `overdue` en el MVP). Para `plan`, usar un **catálogo corto fijo** (`free`/`basic`/`pro`). (recomendado.)
- **B.** Igual, pero `plan` es **texto libre** que el super-admin escribe (sin catálogo fijo) en el MVP.
- **C.** `paymentStatus=overdue` **sí** dispara automáticamente `activationState=suspended` (acople automático pago→servicio).
- **X. Other (please specify)**

[Answer]:A. Adoptar el modelo de suscripción manual con un catálogo corto y fijo de planes: free, basic y pro, y un atributo paymentStatus con los valores current y overdue.

El super-admin será responsable de registrar y actualizar manualmente el plan y el estado de pago. Esta información será visible exclusivamente para el super-admin y no se expondrá en el storefront ni en las interfaces públicas.

El estado overdue será informativo y podrá motivar una suspensión manual, pero no modificará automáticamente Store.activationState. La suspensión y reactivación del servicio seguirán siendo operaciones explícitas del super-admin, conforme a Q1.

No se implementará cobro recurrente automático ni integración de facturación de suscripciones en el MVP.

---

## Q8 — Operaciones globales del super-admin: auditoría y alcance (US7.2, US2.1.5, C15)

Las operaciones del super-admin sobre tiendas (`crear`, `activar`, `suspender`, `reactivar`, registrar plan/estado de pago) son la **única excepción** al filtro de tenant, y deben quedar **auditadas** (quién y cuándo). ¿Qué nivel de auditoría fijamos en el diseño de u1-tenants?

- **A.** Cada operación global del super-admin registra un **evento de auditoría** con: identidad del super-admin, acción, `storeId` afectado, timestamp, y el cambio de estado (valor anterior → nuevo). Este registro de auditoría es una preocupación de u1-tenants para sus propias operaciones de ciclo de vida; se modela como parte del comportamiento (no necesariamente una entidad de dominio nueva, puede ser un log de auditoría transversal). u1 valida que el solicitante sea `super_admin` **en el límite** (la autorización la resuelve u2-auth; u1 confía en el contexto ya resuelto, ADR-008). (recomendado.)
- **B.** Igual, pero modelar un registro de auditoría como **entidad de dominio propia de u1** (`TenantAuditEntry`) que esta unidad posee y expone.
- **X. Other (please specify)**

[Answer]:A. Registrar un evento de auditoría por cada operación global del super-admin sobre una tienda, sin crear una entidad de dominio adicional en u1-tenants.

La auditoría deberá registrar como mínimo:

Identidad del super-admin que ejecutó la operación.

Acción realizada.

storeId afectado.

Fecha y hora de la operación.

Valor anterior y nuevo cuando exista un cambio de estado o configuración.

Resultado de la operación.

Se deberán auditar, como mínimo, las operaciones de creación, activación, suspensión, reactivación y actualización del plan o estado de pago.

u1-tenants validará en su límite que el contexto de autorización recibido corresponda a un super_admin, confiando en la identidad y los permisos previamente resueltos por u2-auth, de acuerdo con ADR-008.

El registro deberá ser trazable y protegido contra modificaciones no autorizadas. No deberá incluir contraseñas, credenciales, secretos ni datos personales innecesarios. La retención definitiva de los registros quedará sujeta a las políticas legales y operativas que se definan.

La auditoría es una preocupación transversal de seguridad y trazabilidad; no se incorpora TenantAuditEntry como una nueva entidad de dominio propiedad de u1.

---

## Q9 — Configuración básica de la tienda (US1.2): validaciones

US1.2: el Owner configura nombre, logo, colores, moneda y contacto. ¿Qué validaciones de dominio fijamos?

- **A.** Validaciones mínimas de dominio: `name` requerido (longitud acotada); `currency` requerido y de un **conjunto de monedas soportadas** (código ISO-4217, p. ej. empezar con las del/los país(es) objetivo); `contact` con formato válido (email/teléfono); `logoRef` es una referencia a object-store (no binario); `brandColors` con formato de color válido. La moneda, una vez hay órdenes, **no se puede cambiar** (el snapshot de orden ya la congela — AC5.2.5). (recomendado.)
- **B.** Validaciones mínimas pero **sin** restringir el cambio de moneda posterior (se permite siempre).
- **X. Other (please specify)**

[Answer]: A. Aplicar validaciones mínimas de dominio para la configuración básica de la tienda.

name: obligatorio, no vacío y con longitud máxima definida.

currency: obligatoria y limitada a un conjunto explícito de monedas soportadas, utilizando códigos ISO-4217. Para el piloto inicial se priorizará COP, manteniendo el diseño preparado para admitir otras monedas soportadas.

contact: validar el formato de los datos suministrados, como correo electrónico y teléfono, según el tipo de contacto registrado.

logoRef: almacenar una referencia al objeto alojado en el almacenamiento de archivos; no almacenar el archivo binario directamente en la entidad Store.

brandColors: validar los formatos de color admitidos y mantener los campos de personalización dentro del alcance definido para el MVP.

La moneda podrá modificarse mientras la tienda no tenga órdenes registradas. Una vez exista al menos una orden, no podrá cambiarse, para preservar la consistencia de los importes y la moneda congelados en los snapshots de las órdenes.

Las validaciones deberán ejecutarse en el backend y no depender exclusivamente de la interfaz de usuario.

---

## Q10 — Momento de creación de la tienda vs. identidad (US1.1, cruce u1↔u2)

US1.1 cruza u1-tenants (crea la tienda) y u2-auth (crea la identidad Owner/Admin) en un mismo registro. ADR-008 fija que la autorización se resuelve en el límite y que u1 no llama a u2 para autorizar. Pregunta de diseño sobre la **coordinación de la creación**:

- **A.** El registro es un flujo coordinado por la capa de borde/coordinación: se crea la `Store` en `pending_activation` (u1) y la identidad Owner/Admin (u2) asociada a ese `storeId`. Para el diseño de u1, la operación relevante es **`createStore`** (datos de tienda + subdominio reservado + estado inicial `pending_activation`), que recibe el `storeId`/contexto ya resuelto; la creación de la identidad es responsabilidad de u2 y se diseña en su propio Bolt. u1 **no** crea identidades. (recomendado: respeta la propiedad de entidades y ADR-008.)
- **B.** u1-tenants orquesta también la creación de la identidad llamando a u2 de forma síncrona durante el registro.
- **X. Other (please specify)**

[Answer]:A. La creación de la tienda y de la identidad Owner/Admin será un flujo coordinado desde la capa de borde o coordinación, respetando la propiedad de cada unidad y ADR-008.

El flujo será:

u1-tenants crea la entidad Store, genera su storeId, asigna y reserva el subdominio y establece activationState=pending_activation y publicationState=unpublished.

u2-auth crea la identidad del Owner/Admin y la asocia al storeId generado por u1-tenants.

La capa de coordinación confirma el resultado del registro cuando ambas operaciones hayan finalizado correctamente.

u1-tenants no crea identidades, no administra credenciales y no realiza llamadas síncronas a u2-auth para autenticar o autorizar usuarios.

El flujo deberá contemplar fallos parciales: si se crea la tienda pero falla la creación de la identidad, la tienda permanecerá en pending_activation, sin posibilidad de publicación ni operación pública. El registro deberá poder reintentarse de forma idempotente, evitando tiendas duplicadas, subdominios duplicados o identidades repetidas. La recuperación o limpieza de registros incompletos deberá quedar bajo responsabilidad de la capa de coordinación, según el mecanismo que se defina en diseño técnico.

---

## Assumptions & Open Questions

- [assumption] El modelo físico de datos (claves DynamoDB, single-table vs. multi-table, índices) NO se decide en esta etapa; se cierra en data-modelling / Infrastructure Design. Aquí solo se fija el modelo lógico (entidades, atributos, relaciones, reglas).
- [assumption] La autorización (quién es super_admin / owner_admin) la resuelve u2-auth y u1 la consume ya resuelta en el límite (ADR-008); u1 no re-implementa autenticación.
- [assumption] El idioma de la conversación y de los artefactos es español; el código e identificadores en inglés.
- OQ-US-1 — Consulta de orden del comprador invitado: no afecta a u1-tenants (es de u5/u8); no se aborda aquí.
[assumption] El modelo físico de datos, las claves DynamoDB, los índices y la estrategia single-table o multi-table no se deciden en Functional Design. Se definirán en Data Modelling e Infrastructure Design.

[assumption] u1-tenants es propietario de Store, Subscription y TaxConfig; u2-auth es propietario de las identidades y asignaciones de roles.

[assumption] La autorización se resuelve en u2-auth y se consume en el límite de u1-tenants mediante un contexto confiable, conforme a ADR-008.

[assumption] La publicación y la activación son estados independientes. Una tienda suspendida no puede operar públicamente aunque su estado de publicación siga siendo published.

[assumption] La asignación de subdominio se realiza automáticamente y su unicidad está garantizada mediante reserva atómica.

[assumption] No existe tasa tributaria implícita. La exención debe configurarse explícitamente.

[assumption] Los valores tributarios definitivos y las obligaciones legales relacionadas con comprobantes y datos personales requieren validación contable y jurídica.

[assumption] El registro de la tienda y la identidad es un flujo coordinado entre unidades, con manejo de fallos parciales e idempotencia.

[assumption] Las operaciones globales del super-admin deben ser auditadas, sin incorporar una entidad de dominio adicional en u1-tenants.

[OQ] Definir el momento y las condiciones en que se crea el registro Subscription y se asignan inicialmente plan y paymentStatus. El modelo seleccionado solo contempla current y overdue; no debe inventarse un tercer estado sin aprobación.

[OQ-US-1] El mecanismo de consulta segura de órdenes para compradores invitados permanece abierto y no afecta a esta unidad.

## Consolidated Summary Confirmation

El resumen consolidado de las decisiones de Functional Design para `u1-tenants` (Q1=A, Q2=A, Q3=B, Q4=A, Q5=A, Q6=C, Q7=A, Q8=A, Q9=A, Q10=A, con los matices registrados en cada respuesta) fue presentado al humano y confirmado.

[Answer]: Looks correct
