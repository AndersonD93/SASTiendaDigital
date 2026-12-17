# Infrastructure Design — Preguntas · u1-tenants (TenantComponent)

> Fase: Construction / Infrastructure Design (Bolt 1). Unidad: `u1-tenants` (service, M). Lead: AWS Platform Agent.
> Objetivo: mapear las decisiones NFR a **servicios y configuración AWS concretos** (deployment, servicios de infraestructura, monitoreo, CI/CD), de forma tabular. Diseño agnóstico de implementación (qué infraestructura y por qué, no el IaC completo — eso es Code Generation).
> Restricciones YA afirmadas (no se re-preguntan): AWS serverless (Lambda, API Gateway, DynamoDB, Cognito, S3, CloudFront, EventBridge, Step Functions); región `us-east-1`; IaC **Terraform**; cuentas **tienda-dev `547887911593`** y **tienda-prd `790152345727`** con `allowed_account_ids` por ambiente; **el agente NUNCA ejecuta `terraform apply`/`destroy`** (solo `fmt`/`validate`); el **owner ejecuta `apply`**; **alarma de presupuesto AWS Budgets 10 USD/mes en dev, alerta al 80%, activa ANTES del primer deploy**; secretos en **Secrets Manager/SSM**; cifrado KMS/TLS; mínimo privilegio IAM; stack **Python** + Lambda on-demand + DynamoDB on-demand; empezar solo por **dev**; buckets de estado de Terraform ya creados por cuenta; estructura `modules/` y `envs/dev`, `envs/prd` ya existentes.
>
> **Cómo responder:** edito este archivo por ti. Escribe tu elección en `[Answer]:`. La última opción es siempre `X. Other (please specify)`.

---

## Q1 — API Gateway: HTTP API vs. REST API (quedó diferido de NFR Design)

NFR Design dejó la elección a esta etapa. Para u1-tenants (y el patrón transversal del backend):

- **A. HTTP API (API Gateway v2)**: menor costo (~70% más barato que REST API), menor latencia, integración nativa con Lambda y con **JWT authorizer** (Cognito) de primera clase. Suficiente para las operaciones REST de u1 (CRUD de tienda, lecturas por contrato, operaciones del super-admin). (recomendado: coherente con el techo de 10 USD/mes y pago-por-uso; cubre las necesidades de auth del MVP.)
- **B. REST API (API Gateway v1)**: más features (request/response validation nativa, API keys, usage plans, WAF regional más maduro, modelos), mayor costo y latencia. Útil si se necesitan features avanzadas desde ya.
- **X. Other (please specify)**

[Answer]:A. HTTP API (API Gateway v2).

Se adopta HTTP API como estándar inicial para el backend del MVP, por su menor costo y latencia, integración nativa con Lambda y soporte de JWT authorizers compatibles con Amazon Cognito.

Es suficiente para las operaciones de u1-tenants: gestión de tiendas, consultas de contratos y operaciones administrativas autorizadas. Las funcionalidades avanzadas propias de REST API no justifican su costo y complejidad en esta etapa.

La configuración concreta de rutas, integración Lambda, JWT authorizer, CORS, throttling y dominios se define durante Code Generation e Infrastructure Implementation. Si aparece una necesidad que HTTP API no cubra, se evaluará explícitamente antes de cambiar el estándar.

---

## Q2 — Proveedor de identidad para el authorizer (quedó diferido de NFR Design)

u1 confía en el contexto resuelto por el authorizer (ADR-008). ¿Qué proveedor fijamos?

- **A. Amazon Cognito User Pools** con grupos/claims para los 5 roles (super_admin, owner_admin, catalog_inventory_staff, orders_staff, customer) y `tenantId` como custom claim; el authorizer de API Gateway valida el JWT y pasa identidad/rol/tenantId al handler. Es la opción nativa del alcance (C1 ya lista Cognito), serverless y de bajo costo en el MVP. (recomendado.)
- **B. Un authorizer Lambda personalizado** (más control, más código/coste de mantenimiento) sobre otro IdP.
- **X. Other (please specify)**

[Answer]:A. Amazon Cognito User Pools.

Se adopta Amazon Cognito User Pools como proveedor de identidad del MVP, integrado con el JWT authorizer de API Gateway HTTP API.

Cognito será responsable de la autenticación y de emitir los tokens de identidad. Los cinco roles funcionales (super_admin, owner_admin, catalog_inventory_staff, orders_staff, customer) se conservarán como perfiles de autorización de la aplicación.

El contexto de autorización confiable deberá incluir la identidad autenticada y el contexto de tienda correspondiente. tenantId y los roles podrán transportarse mediante claims cuando corresponda, pero el backend no deberá asumir que un claim de un token de larga duración es siempre la fuente actualizada de permisos. Se deberán contemplar cambios de rol, suspensión de tiendas y revocación o actualización de permisos.

La resolución y validación del contexto de tenant se realizará en la frontera de confianza, conforme a ADR-008. Nunca se aceptará tenantId enviado libremente en el body de una petición como fuente de autorización.

La configuración de grupos, claims, atributos personalizados, asignaciones de usuario a tiendas y estrategia de actualización de permisos se concreta en el diseño de autenticación. No se crearán roles diferentes a los cinco ya aprobados.

---

## Q3 — DynamoDB: estructura de tabla para u1-tenants (nivel de infraestructura, no modelo físico fino)

El modelo físico fino (claves PK/SK, índices) es de data-modelling. A nivel de **infraestructura**, ¿qué estructura de tablas aprovisionamos para u1?

- **A. Una tabla DynamoDB por unidad** (`u1-tenants` tiene su propia tabla), on-demand, cifrada con KMS, con la reserva de unicidad de subdominio como ítem dentro de la misma tabla (patrón de ítem de unicidad de NFR Design). Coherente con la regla de frontera "cada unidad posee sus datos; sin acoplamiento de BD entre unidades". El detalle de PK/SK/GSI se cierra en data-modelling. (recomendado: aislamiento claro por unidad, simple de razonar y de aplicar mínimo privilegio IAM.)
- **B. Single-table global compartida** por todas las unidades (prefijos de clave por unidad), menor nº de tablas pero acoplamiento de recurso y permisos más amplios.
- **X. Other (please specify)**

[Answer]:A. Una tabla DynamoDB propia para u1-tenants.

u1-tenants tendrá una tabla DynamoDB independiente, en modalidad on-demand y cifrada en reposo con KMS.

La tabla será propiedad exclusiva de la unidad y contendrá las entidades y registros que le corresponden, incluida la reserva de unicidad de subdominios mediante el patrón de ítem de unicidad definido en NFR Design.

La reserva del subdominio deberá realizarse mediante escritura condicional atómica, evitando depender de una consulta previa que pueda generar condiciones de carrera. La creación de la tienda y la reserva de su subdominio deberán mantener la consistencia definida en el diseño transaccional.

La definición de PK, SK, GSI, atributos e índices queda para Data Modelling. Las demás unidades no accederán directamente a esta tabla: consumirán los contratos expuestos por u1-tenants.

---

## Q4 — Almacenamiento del logo de tienda (logoRef)

`Store.logoRef` referencia una imagen en object-store. ¿Cómo lo aprovisionamos?

- **A. Bucket S3** (privado, cifrado con KMS, versionado opcional), servido públicamente al storefront vía **CloudFront** con el logo accesible por URL/clave de referencia; subida mediante URL prefirmada generada por u1 (el binario no pasa por la Lambda). Bloqueo de acceso público directo al bucket (solo vía CloudFront/OAC). (recomendado.)
- **B. Mismo enfoque pero sin CloudFront en el MVP (acceso directo al bucket con política restringida).**
- **X. Other (please specify)**

[Answer]:A. Bucket S3 privado con distribución mediante CloudFront.

Se utilizará un bucket S3 privado para almacenar los logos de las tiendas, con cifrado en reposo mediante KMS y bloqueo de acceso público directo.

La carga de archivos se realizará mediante URL prefirmada generada por el backend, evitando que el binario atraviese la Lambda. El backend validará la autorización del usuario, el contexto de tienda, el tipo y tamaño permitido del archivo y la ruta de almacenamiento.

CloudFront expondrá únicamente los recursos de imagen destinados a ser públicos en el storefront, mediante Origin Access Control (OAC) y acceso restringido al bucket. No se habilitará acceso público directo a S3.

logoRef almacenará una referencia controlada al objeto, no una URL temporal ni credenciales. Se deberá evitar que la clave del objeto permita acceder a recursos de otra tienda.

La configuración de políticas de caché, formatos, límites de carga y eventual versionado se concreta durante la implementación. El versionado se habilitará si su beneficio operativo justifica el costo.

---

## Q5 — CI/CD: plataforma del pipeline

El pipeline debe validar (fmt/validate Terraform, pruebas, cobertura, linter, escaneo de secretos/dependencias/IaC) y **NO** ejecutar `terraform apply` (el owner lo hace). ¿Qué plataforma?

- **A. GitHub Actions** (el repo está en GitHub): workflows por PR y por push a `main`; jobs de lint (Ruff), pruebas+cobertura (pytest/pytest-cov, piso 80%), escaneo de secretos, escaneo de dependencias e IaC (Terraform `fmt`/`validate` + checkov o tfsec), y **gate de merge**. El `terraform plan` puede correr en CI para revisión, pero el `apply` queda como paso manual del owner (fuera del pipeline automático en el MVP). (recomendado: nativo al repo GitHub.)
- **B. AWS CodePipeline/CodeBuild** (más integrado con AWS, más setup; OIDC/roles).
- **X. Other (please specify)**

[Answer]:A. GitHub Actions.

Se utilizará GitHub Actions, integrado con el repositorio del proyecto, para ejecutar validaciones automáticas en pull requests y en los eventos definidos sobre main.

El pipeline incluirá, progresivamente y según disponibilidad de los componentes:

Formato y validación de Terraform (terraform fmt y terraform validate).

Linter Python con Ruff.

Pruebas automatizadas con pytest y reporte de cobertura con pytest-cov, manteniendo el piso de cobertura del 80% ya establecido.

Escaneo de secretos.

Escaneo de dependencias y vulnerabilidades.

Escaneo de IaC mediante una herramienta como Checkov o equivalente.

Controles de calidad y gate de merge.

terraform plan podrá ejecutarse en CI para generar un resultado revisable, siempre que el estado y las credenciales estén configurados de forma segura. El pipeline no ejecutará terraform apply ni terraform destroy, ni tendrá permisos para realizar despliegues.

El owner revisará el plan y ejecutará manualmente terraform apply. Las validaciones automáticas no sustituyen su aprobación.

---

## Q6 — Autenticación de CI hacia AWS (para `terraform plan`/validate en el pipeline)

Si el CI corre `terraform plan`/`validate` contra dev, necesita credenciales AWS. ¿Qué patrón?

- **A. OIDC federation (GitHub Actions → AWS IAM role)**: sin llaves de larga vida en el repo; el workflow asume un rol IAM de **solo lectura/plan** en la cuenta dev (mínimo privilegio), restringido por `allowed_account_ids`. **Nunca** credenciales en el repo (ya prohibido). El rol de `apply` es distinto y lo usa el owner, no el CI. (recomendado: sin secretos de larga vida, mínimo privilegio.)
- **B. Secretos de acceso (access keys) guardados en GitHub Secrets (menos seguro; llaves de larga vida).**
- **X. Other (please specify)**

[Answer]:A. Federación OIDC entre GitHub Actions y AWS IAM.

Se utilizará federación OIDC entre GitHub Actions y AWS IAM para evitar llaves de acceso de larga duración almacenadas en GitHub Secrets o en el repositorio.

El rol utilizado por CI estará limitado a la cuenta de desarrollo (tienda-dev), al repositorio y a las ramas o eventos autorizados. Se restringirá mediante condiciones de confianza OIDC y se aplicará allowed_account_ids como protección adicional en Terraform.

El rol podrá ejecutar las operaciones estrictamente necesarias para validar y generar terraform plan. Se tendrá en cuenta que Terraform puede requerir lectura del estado en S3, acceso a la clave KMS correspondiente y permisos acotados para crear y eliminar el archivo de bloqueo del backend. Por tanto, no se describirá como un rol absolutamente de solo lectura, sino como un rol de planificación sin permisos de modificación de infraestructura.

El rol de CI no tendrá permisos de apply, destroy ni administración general de recursos. El despliegue continuará siendo responsabilidad exclusiva del owner, mediante un mecanismo de autenticación independiente y bajo revisión manual.

No se utilizarán access keys permanentes en GitHub.

---

## Q7 — Estrategia de despliegue y rollback (dev/MVP)

La promoción es dev primero, prod tras validar (owner aprueba). Para u1 en dev:

- **A. Despliegue directo a dev** (sin blue/green ni canary en el MVP dado el bajo tráfico y el costo): el owner ejecuta `terraform apply` tras revisar el plan; **rollback documentado** = re-aplicar la versión anterior del IaC (Terraform state versionado en el bucket de estado ya existente) o revertir el commit y re-aplicar. Smoke/health check tras el deploy (endpoint de salud de u1). Prod se gobierna igual, con aprobación manual adicional del owner. Blue/green/canary se reconsidera en etapas posteriores (deployment-pipeline) si se justifica. (recomendado: proporcional al MVP y al costo.)
- **B. Blue/green o canary desde ya para u1.**
- **X. Other (please specify)**

[Answer]:A. Despliegue directo a dev, sin blue/green ni canary en el MVP.

El primer despliegue se realizará en tienda-dev, después de que el owner revise y apruebe el terraform plan. No se implementarán estrategias blue/green ni canary en esta etapa, debido al bajo volumen esperado y al límite de presupuesto.

Después del despliegue se ejecutarán smoke tests y verificaciones de salud de los endpoints de u1-tenants, además de pruebas de aislamiento y autorización que correspondan.

El procedimiento de recuperación deberá distinguir tres aspectos:

Código y configuración: revertir el commit o desplegar la versión estable anterior de la aplicación, mediante el procedimiento manual aprobado.

Infraestructura: revisar el plan de Terraform y aplicar manualmente la configuración anterior cuando sea seguro y compatible con el estado actual.

Datos y cambios de esquema: no asumir que revertir Terraform restaura los datos. Las modificaciones de esquema deberán ser compatibles hacia atrás siempre que sea posible y contar con un procedimiento específico de recuperación o corrección.

El versionado del estado Terraform en S3 permite recuperar versiones del archivo de estado, pero no equivale a restaurar automáticamente los recursos ni los datos de la aplicación.

La promoción a producción requerirá validación en dev y aprobación manual del owner. Blue/green o canary se reconsiderará cuando el tráfico, los requisitos de disponibilidad o el riesgo operativo lo justifiquen.

---

## Q8 — Monitoreo: servicio y configuración concreta

NFR Design fijó qué observar (logs JSON, métricas, alarmas 5xx/cross-tenant, auditoría separada, SLI). A nivel AWS:

- **A. CloudWatch** como plataforma: Logs (log group por Lambda, retención acotada p. ej. 30 días en dev para controlar costo), Metrics (EMF o métricas personalizadas con dimensiones de baja cardinalidad: unit/operation/result), Alarms (5xx anómalo, fallos persistentes, patrón cross-tenant/403), y **AWS Budgets** para el techo de 10 USD/mes (alerta 80%). Auditoría del super-admin en un log group/tabla separada, append-only. Dashboards básicos de u1. X-Ray diferido (traza corta en u1). (recomendado: nativo serverless, bajo costo.)
- **B. CloudWatch + X-Ray (tracing distribuido) desde ya para u1.**
- **X. Other (please specify)**

[Answer]: A. Amazon CloudWatch y AWS Budgets.

Se utilizará Amazon CloudWatch como plataforma inicial de observabilidad para las funciones Lambda y demás recursos de u1-tenants.

La configuración contemplará:

Logs: registros estructurados JSON, con correlationId, unidad, operación, resultado y datos técnicos necesarios para diagnóstico. No se registrarán tokens, secretos, datos personales innecesarios ni información sensible.

Retención: período acotado en desarrollo, inicialmente 30 días, sujeto a revisión del costo y de las obligaciones de conservación.

Métricas: latencia, invocaciones, errores, throttling y resultados de operaciones. Las dimensiones serán de baja cardinalidad; no se utilizarán tenantId ni correlationId como dimensiones métricas.

Alarmas: errores 5xx anómalos, fallos persistentes, throttling y eventos explícitos de denegación por controles de aislamiento. Un 403 genérico no se interpretará automáticamente como un incidente de aislamiento.

Dashboards: panel básico para visualizar salud, errores y comportamiento de u1-tenants.

Auditoría: los eventos de acciones sensibles del super-admin se registrarán por separado, con acceso restringido y controles que eviten su modificación por los roles ordinarios de la aplicación.

AWS Budgets deberá tener configurado el límite de USD 10 mensuales para desarrollo y la alerta al alcanzar el 80%, antes del primer despliegue. Esta alarma es un control de seguimiento y notificación; no se considerará un mecanismo automático que impida todos los consumos por encima del presupuesto.

X-Ray se difiere para una etapa posterior, cuando la necesidad de trazabilidad distribuida justifique su costo y complejidad.

Los SLI y los objetivos numéricos de producción se formalizarán antes de habilitar producción, de acuerdo con los resultados de las pruebas y el presupuesto aprobado.

---

## Q9 — Organización de stacks/módulos Terraform para u1-tenants

Dada la estructura `modules/<unidad>/` y `envs/dev`, `envs/prd` ya existentes:

- **A.** u1-tenants aporta un **módulo Terraform** `modules/u1-tenants/` que declara sus recursos (Lambdas por grupo lógico LC1/LC2/LC3, su tabla DynamoDB, bucket S3 del logo, roles IAM de mínimo privilegio, log groups, alarmas) y se compone desde `envs/dev` (y luego `envs/prd`) con el `allowed_account_ids` del ambiente. Recursos **compartidos transversales** (API Gateway, User Pool de Cognito, CloudFront, alarma de presupuesto) se identifican como candidatos a un módulo compartido/base, a confirmar cuando se construyan las unidades que los consumen; para el skeleton, u1 declara lo mínimo que necesita y marca lo compartido. (recomendado.)
- **B.** Todo el stack de u1 en un único archivo plano bajo `envs/dev` sin modularizar.
- **X. Other (please specify)**

[Answer]:A. Módulo Terraform independiente para u1-tenants, con recursos propios y dependencias compartidas explícitas.

u1-tenants tendrá un módulo Terraform en modules/u1-tenants/, encargado de declarar exclusivamente los recursos que sean de su propiedad: Lambda o grupos lógicos de funciones, tabla DynamoDB, roles y políticas IAM propios, log groups y alarmas específicas de la unidad.

El módulo se compondrá desde envs/dev y, posteriormente, desde envs/prd, utilizando las variables y controles de cuenta correspondientes, incluido allowed_account_ids.

Los recursos transversales —como API Gateway, Cognito User Pool, CloudFront y la infraestructura de observabilidad o presupuesto de plataforma— deberán identificarse como recursos compartidos y tener un propietario lógico de plataforma. No se duplicarán ni se declararán como propiedad exclusiva de u1-tenants.

Para el walking skeleton, estos recursos compartidos podrán aprovisionarse desde un módulo base o de plataforma durante el primer Bolt, sin exigir que todas las unidades estén construidas. Su definición física y ubicación exacta en Terraform se mantendrán consistentes con la estructura modules/ y envs/dev, envs/prd.

---

## Q10 — Recursos compartidos vs. propios de u1 (para el walking skeleton)

Varias piezas (API Gateway, Cognito User Pool, CloudFront, bucket de estado TF, alarma de presupuesto) son **transversales** a varias unidades. Como u1 es la primera unidad del esqueleto, ¿cómo tratamos lo compartido ahora?

- **A.** u1-tenants **declara y aprovisiona** las piezas compartidas **base** que el esqueleto necesita para funcionar end-to-end (p. ej. el User Pool de Cognito, la API Gateway base, la alarma de presupuesto), marcándolas explícitamente como **recursos compartidos** (tabla "Shared Infrastructure") cuya propiedad/owner es la plataforma, no u1 en exclusiva; las unidades siguientes las **consumen** sin recrearlas. Así el esqueleto arranca sin bloquearse, y la propiedad compartida queda documentada para evitar duplicación. (recomendado: desbloquea el esqueleto, documenta la compartición.)
- **B.** Diferir todo lo compartido a un Bolt/módulo de plataforma separado antes de u1 (retrasa el arranque del esqueleto).
- **X. Other (please specify)**

[Answer]:A, con precisión sobre la propiedad de los recursos compartidos.

Se aprovisionará durante el primer Bolt la infraestructura transversal mínima que el walking skeleton requiera para funcionar end-to-end, evitando bloquear la construcción de u1-tenants.

La creación inicial de estos recursos no significa que pertenezcan exclusivamente a u1-tenants. Su propiedad lógica será de la plataforma y se documentarán en una tabla de Shared Infrastructure, indicando al menos:

Recurso compartido.

Módulo Terraform responsable.

Propietario lógico.

Unidad o unidades consumidoras.

Dependencias y condiciones de configuración.

Como mínimo, se identificarán API Gateway, Cognito User Pool, CloudFront cuando corresponda, y los controles de presupuesto y observabilidad de plataforma. El bucket de estado Terraform ya existente por cuenta se considera infraestructura base del entorno, no un recurso que deba recrear u1-tenants.

Las unidades posteriores consumirán los recursos compartidos existentes y no crearán duplicados. La incorporación de nuevas rutas, permisos, integraciones o configuraciones deberá respetar la propiedad del módulo correspondiente.

La alarma AWS Budgets de USD 10 mensuales para dev, con alerta al 80%, deberá estar activa antes del primer despliegue. El primer despliegue de aplicación no se autorizará mientras este control previo no esté verificado.

---

## Assumptions & Open Questions

- [assumption] El IaC completo (módulos Terraform, políticas IAM detalladas, construcción de recursos) es de Code Generation; aquí solo se especifica qué infraestructura y por qué (tabular).
- [assumption] El modelo físico fino de DynamoDB (PK/SK, GSIs) sigue en data-modelling (OQ2).
- [assumption] El agente nunca ejecuta `terraform apply`/`destroy`; prepara el IaC y recomienda comandos; el owner ejecuta `apply` tras revisar el plan.
- [assumption] La alarma de presupuesto (10 USD/mes dev, 80%) debe estar activa antes del primer despliegue.
- [assumption] Las piezas compartidas transversales se documentan como tales; su propiedad definitiva se consolida al construir u2/u7/u8/u9.

- [assumption] El alcance de Infrastructure Design es definir los servicios AWS, su propósito, configuración general, relaciones y propiedad lógica. La declaración completa de recursos, políticas IAM detalladas y código Terraform corresponde a Code Generation.

- [assumption] El modelo físico fino de DynamoDB (PK, SK, GSI y atributos) se define en Data Modelling.

- [assumption] El agente nunca ejecuta terraform apply ni terraform destroy. Puede preparar IaC y ejecutar validaciones permitidas (fmt y validate); el owner revisa el plan y ejecuta manualmente el despliegue.

- [assumption] La alarma AWS Budgets de USD 10 mensuales para dev, con alerta al 80%, debe estar activa antes del primer despliegue.

- [assumption] La autenticación y autorización se basan en Cognito y en el contexto confiable resuelto en la frontera. Se debe concretar cómo se mantienen actualizados los roles y la pertenencia de usuarios a tiendas.

- [assumption] La configuración OIDC de GitHub Actions deberá limitarse al repositorio, ramas y cuenta autorizados. El rol de CI no tendrá permisos de despliegue.

- [assumption] Los recursos compartidos tendrán propiedad lógica de plataforma, aunque se aprovisionen inicialmente durante el Bolt de u1-tenants.

- [assumption] La estrategia de recuperación de datos y los procedimientos de backup/restauración deberán concretarse antes de producción; versionar el estado Terraform no sustituye los respaldos de datos.

- [assumption] X-Ray, estrategias blue/green o canary y mecanismos de caché se mantienen diferidos mientras no exista una justificación funcional, operativa o económica.

- [assumption] La infraestructura se construirá inicialmente solo en tienda-dev, región us-east-1. Producción se abordará después de validar el entorno de desarrollo y con aprobación manual del owner.

## Consolidated Summary Confirmation

El resumen consolidado de las decisiones de Infrastructure Design para `u1-tenants` (Q1=A HTTP API, Q2=A Cognito, Q3=A tabla propia, Q4=A S3+CloudFront, Q5=A GitHub Actions, Q6=A OIDC, Q7=A deploy directo a dev, Q8=A CloudWatch+Budgets, Q9=A modulo propio, Q10=A compartidos con propiedad de plataforma, con los matices registrados en cada respuesta) fue presentado al humano y confirmado.

[Answer]: Looks correct
