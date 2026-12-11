# NFR Requirements — Preguntas · u1-tenants (TenantComponent)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants` (service, M).
> Objetivo: fijar targets NFR **cuantificables** para esta unidad (rendimiento, seguridad, escalabilidad, confiabilidad, observabilidad) y las **decisiones de tech-stack** (transversales a las 9 unidades, se deciden aquí por ser la primera unidad). Resuelve OQ1 (umbrales de NFR5).
> Entradas: `requirements.md` (NFR1–NFR9), `functional-spec.md`, `rules.md`, `contract-summary.md`, `team-practices` (serverless AWS, dev ≤10 USD/mes, Ley 1581, PCI reducido, cifrado, mínimo privilegio).
>
> **Cómo responder:** edito este archivo por ti. Escribe tu elección en `[Answer]:`. La última opción es siempre `X. Other (please specify)`.

---

## Q1 — Tech-stack: runtime de las Lambdas (DECISIÓN TRANSVERSAL, afecta a las 9 unidades)

A3 dejó abierto Node/TypeScript vs. Python. Es una decisión de arquitectura importante; te la presento con opciones (pros/contras/recomendación). El código e identificadores van en inglés (ya afirmado).

- **A. Node.js + TypeScript** (p. ej. Node 20/22 LTS en Lambda).
  - *Pros:* tipado estático fuerte (ayuda a los contratos entre unidades y al modelo de dominio), ecosistema AWS SDK v3 maduro, arranque en frío bajo, mismo lenguaje que el frontend (u8/u9) → un solo stack mental y posible reutilización de tipos/validadores, excelente tooling (ESLint, Prettier, Vitest/Jest, zod para validación en el límite).
  - *Contras:* requiere paso de build/transpilación; disciplina de tipos en runtime (validación en el límite sigue siendo necesaria).
  - *(recomendado:* unifica backend y frontend en TS, refuerza los contratos tipados y el patrón de validación en el límite que ya afirmamos.)
- **B. Python** (p. ej. Python 3.12 en Lambda).
  - *Pros:* sintaxis concisa, boto3 maduro, buen soporte para scripting/datos; Pydantic para validación.
  - *Contras:* tipado opcional (menos garantías en los contratos), stack distinto al del frontend (dos lenguajes), arranque en frío algo mayor en ciertos casos.
- **X. Other (please specify)** (p. ej. Go, Java, etc.)

[Answer]: B. Adoptar Python como runtime para las funciones Lambda del backend de las nueve unidades.

Utilizar Python con una versión soportada por AWS Lambda y fijada durante el diseño técnico, evitando depender de versiones sin soporte vigente.

La decisión aplica a los servicios backend y busca mantener consistencia en el desarrollo, validación, pruebas y mantenimiento de las unidades.

Se utilizará tipado estático mediante type hints y validación explícita de datos en los límites de confianza, apoyándose en herramientas como Pydantic. La utilización de Python no elimina la obligación de validar entradas, contratos y transiciones de estado en tiempo de ejecución.

Esta decisión no obliga a utilizar Python en las interfaces de usuario. La tecnología de u8-storefront y u9-frontend podrá definirse de manera independiente, según sus necesidades de presentación y experiencia de usuario.

La selección definitiva de la versión de Python y sus dependencias se registrará en el Tech Stack del proyecto.

---

## Q2 — Tech-stack: validación en el límite y framework de API

El equipo ya afirmó "validación en el límite de confianza" y "envelope de error uniforme". ¿Qué enfoque fijamos?

- **A.** Lambdas detrás de **API Gateway (REST o HTTP API)** con validación en el límite mediante una librería de esquemas del runtime elegido (p. ej. **zod** si TS / **Pydantic** si Python), que convierte la entrada a tipo de dominio una sola vez y alimenta el envelope de error uniforme. Sin framework web pesado dentro de la Lambda (handlers delgados). (recomendado: coherente con serverless pago-por-uso y boundary validation.)
- **B.** Un micro-framework HTTP dentro de la Lambda (p. ej. middy/Express-lambda si TS, Powertools/FastAPI-Mangum si Python) para middlewares comunes (validación, logging, errores).
- **X. Other (please specify)**

[Answer]: A. Utilizar Lambdas detrás de API Gateway, con handlers delgados y validación explícita en el límite mediante Pydantic.

La validación debe ejecutarse antes de convertir las entradas externas en comandos o modelos del dominio. Los datos validados alimentarán la lógica de negocio y el envelope de error uniforme definido por el proyecto.

No incorporar un framework web pesado dentro de las Lambdas en el MVP. Cada handler debe limitarse a recibir la solicitud, validar el contexto y los datos de entrada, invocar el caso de uso correspondiente y transformar el resultado en una respuesta consistente.

La selección entre API Gateway HTTP API y REST API se realizará durante el diseño técnico, según los requisitos de autenticación, integración, observabilidad y costo.

La validación debe contemplar tanto los datos recibidos como las transiciones de estado y las reglas de autorización. Pydantic no sustituye las validaciones de negocio.

---

## Q3 — NFR5: umbrales de rendimiento (latencia) para operaciones de u1-tenants (resuelve OQ1)

NFR5 difirió los umbrales numéricos a esta etapa. u1-tenants tiene operaciones de lectura (estado de activación C1, datos de tienda/tax C2, lectura pública C9) y de escritura (crear/configurar/activar/suspender tienda). Propongo targets p95 (percentil 95) para dev/MVP, medidos en la Lambda (sin contar red del cliente):

- **A.** Lecturas (C1/C2/C9, get por id): **p95 < 300 ms**, p99 < 600 ms. Escrituras (createStore, updateStore, activate/suspend): **p95 < 600 ms**, p99 < 1000 ms. Incluye el costo del arranque en frío amortizado (no cada petición). Son metas de MVP en dev, ajustables en NFR Design/producción. (recomendado: realista para Lambda+DynamoDB en una sola región.)
- **B.** Metas más estrictas (lecturas p95 < 150 ms; escrituras p95 < 400 ms).
- **C.** Metas más holgadas (lecturas p95 < 500 ms; escrituras p95 < 1200 ms), priorizando costo sobre latencia en el MVP.
- **X. Other (please specify)**

[Answer]:A. Adoptar como objetivos iniciales de rendimiento para el MVP:

Operaciones de lectura:

p95 inferior a 300 ms.

p99 inferior a 600 ms.

Operaciones de escritura:

p95 inferior a 600 ms.

p99 inferior a 1.000 ms.

Los tiempos se medirán inicialmente en la ejecución del backend, diferenciando la duración de la función de la latencia total percibida por el cliente.

Los resultados deberán identificar por separado las ejecuciones con arranque en frío y las ejecuciones calientes. No se deben ocultar los arranques en frío al evaluar el comportamiento real del servicio; se reportarán como una dimensión adicional del rendimiento.

Los objetivos son metas iniciales del MVP, no SLA contractuales. Su cumplimiento se verificará mediante pruebas con una carga representativa y un volumen suficiente de solicitudes para que los percentiles sean significativos.

Si las mediciones muestran desviaciones, se analizarán primero las causas y el impacto económico antes de incorporar optimizaciones o capacidad provisionada.

Los valores podrán ajustarse durante NFR Design y antes de producción, manteniendo como prioridad el equilibrio entre rendimiento, confiabilidad y el presupuesto del entorno dev.

---

## Q4 — NFR5/escalabilidad: concurrencia y carga objetivo (MVP, un comercio piloto)

El MVP es para un comercio piloto en Colombia; u1-tenants no es una ruta de alto tráfico (la tienda se crea/configura pocas veces; las lecturas de estado son frecuentes pero cacheables). ¿Qué carga objetivo fijamos?

- **A.** MVP dimensionado para **baja concurrencia**: pocas tiendas (decenas), operaciones de gestión esporádicas; lecturas de estado de tienda hasta ~10–50 req/s agregadas. Sin límite de concurrencia reservada en Lambda en dev (on-demand); DynamoDB on-demand (pago-por-uso, sin provisioning). Diseño preparado para crecer sin rediseño (serverless escala solo). (recomendado: coherente con techo de 10 USD/mes en dev y pago-por-uso.)
- **B.** Fijar desde ya concurrencia reservada/provisionada en Lambda y capacidad provisionada en DynamoDB (mayor costo base, menor variación de latencia).
- **X. Other (please specify)**

[Answer]:A. Dimensionar inicialmente el MVP para baja concurrencia y crecimiento progresivo mediante servicios serverless.

El escenario inicial contempla un comercio piloto y un número reducido de tiendas, con operaciones administrativas esporádicas y lecturas frecuentes de información pública o de estado de tienda.

Como hipótesis inicial de capacidad se utilizará un rango de 10–50 solicitudes por segundo agregadas para evaluar las lecturas, sujeto a validación mediante pruebas de carga y al comportamiento real del piloto. Este rango no representa una demanda confirmada ni un compromiso de disponibilidad.

Para el entorno dev:

Utilizar ejecución bajo demanda en Lambda, sin concurrencia provisionada o reservada inicialmente.

Utilizar DynamoDB bajo demanda, sin capacidad provisionada.

Evitar recursos con costos fijos innecesarios.

Mantener el diseño preparado para incrementar la carga sin rediseñar las reglas de dominio ni los contratos entre unidades.

La escalabilidad administrada de los servicios AWS no sustituye las pruebas de concurrencia ni garantiza por sí sola el cumplimiento de los requisitos de negocio, especialmente la reserva de inventario, la unicidad del subdominio y el aislamiento multi-tenant.

Cualquier cambio que incremente el costo mensual deberá evaluarse frente al límite de USD 10 para el entorno dev.

---

## Q5 — NFR1/seguridad: autorización en el límite y aislamiento (u1-tenants)

u1-tenants confía en el contexto de autorización resuelto por u2-auth (ADR-008). Para esta unidad, ¿qué fijamos como requisito de seguridad verificable?

- **A.** (1) Toda operación valida en el límite el rol requerido (`super_admin` para operaciones globales; `owner_admin` para configurar su tienda) y el `tenantId` del contexto, nunca del cuerpo (R3). (2) Las operaciones globales del super-admin son la única excepción cross-tenant, explícitas y auditadas (BR6.1). (3) Pruebas negativas obligatorias: un `owner_admin` del tenant A no puede leer/escribir la tienda del tenant B por ninguna ruta (NFR1.1). (4) Mínimo privilegio IAM: la Lambda de u1 solo accede a sus propios recursos de datos. (recomendado.)
- **B.** Igual, pero sin exigir pruebas negativas cross-tenant como parte del criterio de aceptación de esta unidad (se dejan solo para el skeleton R3).
- **X. Other (please specify)**

[Answer]: A. Establecer como requisitos obligatorios de seguridad para u1-tenants:

Toda operación deberá validar el contexto de autorización recibido desde la capa de confianza, incluyendo la identidad, el rol y el tenantId correspondiente.

Las operaciones administrativas sobre una tienda estarán limitadas al owner_admin autorizado para ese tenant.

Las operaciones globales de creación, activación, suspensión, reactivación y administración de suscripciones estarán reservadas al super_admin.

El tenantId deberá obtenerse del contexto confiable de autenticación y autorización; nunca se aceptará como fuente de autoridad un valor enviado en el cuerpo de la solicitud.

Las operaciones cross-tenant estarán prohibidas, excepto las operaciones globales expresamente autorizadas para super_admin, que deberán quedar auditadas.

Se implementarán pruebas negativas obligatorias para verificar que un owner_admin del tenant A no pueda consultar, modificar ni administrar información del tenant B por ninguna ruta.

La función Lambda de u1-tenants tendrá permisos IAM de mínimo privilegio, limitados a los recursos y operaciones que necesita esta unidad.

Las pruebas de aislamiento serán parte de la Definición de Hecho de u1-tenants y contribuirán a la prueba transversal R3 del walking skeleton. No se considerarán sustitutas de las pruebas de aislamiento de las demás unidades.

---

## Q6 — NFR3/NFR4: protección de datos en u1-tenants (Ley 1581, cifrado)

u1-tenants almacena datos de contacto del comercio (nombre, email/teléfono del Owner), config de marca y datos tributarios. NO toca datos de tarjeta (PCI reducido, N/A) ni comprobantes (eso es u6). ¿Qué fijamos?

- **A.** (1) Cifrado en reposo (KMS/AES-256) de todos los datos de la tienda y en tránsito (TLS 1.2+) — ya mandato del proyecto. (2) El `contact` del comercio es PII sujeta a Ley 1581: aviso de tratamiento en el registro del comercio; no se registra PII en logs (NFR3.3). (3) Sin dato de tarjeta en esta unidad (NFR4.1 N/A por diseño). (4) La configuración sensible (tributaria) solo la ve/edita `owner_admin` (BR6.3). (recomendado.)
- **B.** Igual, pero posponer el aviso de tratamiento Ley 1581 del registro del comercio a una iteración posterior (solo cifrado + no-PII-en-logs ahora).
- **X. Other (please specify)**

[Answer]:A. Aplicar los siguientes requisitos de protección de datos:

Cifrar los datos almacenados mediante mecanismos de cifrado en reposo compatibles con AWS KMS y los servicios utilizados, conforme a la arquitectura aprobada.

Proteger las comunicaciones mediante TLS 1.2 o superior.

Tratar los datos de contacto del comercio y del Owner/Admin como información personal cuando corresponda, aplicando las medidas de protección previstas en la Ley 1581 de 2012 y sus normas reglamentarias.

Informar al titular sobre el tratamiento de sus datos personales en el flujo de registro, de acuerdo con la política de tratamiento y los requisitos legales aplicables.

No incluir datos personales, credenciales, secretos ni información tributaria sensible en los logs operativos.

Restringir la consulta y modificación de la configuración tributaria a los roles autorizados, principalmente owner_admin, conforme a las reglas funcionales.

No almacenar ni procesar datos de tarjetas de pago en u1-tenants. El tratamiento de pagos y comprobantes corresponde a las unidades definidas para ese propósito.

La aplicación deberá minimizar los datos personales almacenados y limitar su acceso a quienes los necesiten para cumplir sus funciones.

Los textos de información al titular, finalidades, autorizaciones cuando correspondan, conservación y demás obligaciones legales deberán validarse antes de la operación comercial. El cumplimiento no se dará por demostrado únicamente por incorporar un aviso en el formulario.

---

## Q7 — NFR9: criterio de activación <15 min (medición)

NFR9.1 exige que un comerciante publique su tienda con ≥1 producto en <15 min desde la activación por el super-admin. u1-tenants persiste `activatedAt` (ya decidido en Functional Design). ¿Cómo tratamos este NFR en esta unidad?

- **A.** u1-tenants aporta el **punto de observación** (`activatedAt`) y expone el estado necesario; la métrica end-to-end de "<15 min hasta publicar" es **transversal** (abarca u1+u3+u4+u8) y su validación se ancla en el walking skeleton / NFR Design, no se mide dentro de u1 aisladamente. u1 solo garantiza registrar `activatedAt` de forma fiable. (recomendado: evita atribuir a u1 una métrica multi-unidad.)
- **B.** Fijar y medir el <15 min como criterio de aceptación propio de u1-tenants.
- **X. Other (please specify)**

[Answer]:A. u1-tenants será responsable de registrar y exponer de forma confiable el instante de activación de la tienda mediante activatedAt.

La medición del objetivo de publicación inferior a 15 minutos será transversal y abarcará las unidades necesarias para completar el proceso, incluyendo u1-tenants, u3-catalog, u4-inventory y u8-storefront.

El tiempo se calculará desde la activación efectiva por parte del super-admin hasta que el comercio consiga publicar su tienda cumpliendo las condiciones funcionales establecidas.

u1-tenants no será responsable individual del cumplimiento del tiempo total, pero deberá garantizar que el evento de activación quede registrado de manera consistente y pueda utilizarse como punto de inicio de la medición.

La validación end-to-end se realizará durante el walking skeleton y se consolidará en NFR Design.

---

## Q8 — NFR6/observabilidad: qué emite u1-tenants

El equipo ya afirmó logs estructurados JSON con `correlationId`, métricas y alarmas básicas, sin PII/secretos en logs. Para u1-tenants, ¿qué nivel concreto fijamos?

- **A.** (1) Log estructurado JSON en fronteras de operación (inicio/éxito/fallo) con `correlationId`, `tenantId` (identificador, no PII), acción y resultado; nunca PII/secretos. (2) Métricas básicas: contador de operaciones por tipo y resultado (éxito/error), latencia (p50/p95/p99) de cada operación, tasa de error 4xx/5xx. (3) Alarmas básicas: tasa de error 5xx por encima de umbral y, por su criticidad de seguridad, una señal/alarma ante **intentos denegados cross-tenant** (403 por aislamiento) para detectar abuso. (4) Registro de auditoría de operaciones del super-admin (BR6.1) separado del log operativo. (recomendado.)
- **B.** Observabilidad mínima: solo logs estructurados + métricas de error, sin alarma específica de intentos cross-tenant en el MVP.
- **X. Other (please specify)**

[Answer]:A. Implementar observabilidad estructurada y métricas básicas para las operaciones de u1-tenants.

1. Logs operativos

Emitir logs estructurados en formato JSON para los eventos relevantes de las operaciones, incluyendo:

correlationId.

tenantId, cuando corresponda, como identificador técnico y no como dato personal.

Tipo de operación.

Resultado: éxito, error o denegación.

Timestamp.

Código de error cuando aplique.

No registrar PII, credenciales, tokens, secretos ni información tributaria sensible.

2. Métricas

Registrar como mínimo:

Cantidad de operaciones por tipo y resultado.

Latencia p50, p95 y p99 por operación.

Tasa de errores 4xx y 5xx.

Cantidad de operaciones de creación, activación, suspensión y reactivación.

Cantidad de solicitudes denegadas por problemas de autorización o aislamiento.

3. Alarmas

Configurar alarmas básicas para:

Incrementos anormales de errores 5xx.

Fallos persistentes de las operaciones críticas.

Patrones anormales de intentos de acceso cross-tenant o denegaciones 403.

Las alarmas deberán utilizar umbrales y ventanas de evaluación definidos durante Infrastructure Design, evitando generar alertas por eventos aislados legítimos.

4. Auditoría

Mantener los eventos de auditoría de las operaciones del super-admin separados de los logs operativos. La auditoría debe permitir reconstruir quién ejecutó una operación, sobre qué tienda, cuándo y qué cambio realizó.

La observabilidad deberá aportar información suficiente para diagnosticar fallos y detectar comportamientos anómalos sin exponer información sensible.

---

## Q9 — NFR confiabilidad/disponibilidad: target de u1-tenants (dev/MVP)

¿Qué objetivo de disponibilidad y tolerancia a fallos fijamos para u1-tenants en el MVP?

- **A.** Disponibilidad objetivo **no formalizada con SLA numérico estricto en dev** (MVP); se apoya en la disponibilidad gestionada de los servicios serverless (Lambda/DynamoDB/API Gateway multi-AZ en la región). Durabilidad de datos: la nativa de DynamoDB (replicación multi-AZ). Idempotencia en la creación de tienda y en la reserva de subdominio (ya en reglas). Sin multi-región ni DR formal en el MVP. El SLO numérico de producción se fija en NFR Design/antes de producción. (recomendado: coherente con MVP y costo.)
- **B.** Fijar desde ya un SLO numérico (p. ej. 99.9%) y estrategia de DR para u1-tenants.
- **X. Other (please specify)**

[Answer]:A. No establecer un SLA numérico estricto de disponibilidad para el entorno dev/MVP.

La unidad utilizará los mecanismos de disponibilidad y durabilidad administrados por los servicios serverless seleccionados, evitando implementar redundancia o recuperación multi-región en esta etapa.

El diseño deberá contemplar:

Manejo controlado de errores y fallos temporales de dependencias.

Idempotencia en la creación de tiendas y en la reserva de subdominios.

Protección frente a registros duplicados y fallos parciales.

Consistencia de los cambios de estado de la tienda.

Registro y trazabilidad de operaciones críticas.

Recuperación controlada ante operaciones incompletas.

Se utilizarán los mecanismos nativos de durabilidad y disponibilidad de los servicios AWS aprobados, sin asumir que esto elimina la necesidad de respaldos, políticas de recuperación o pruebas de restauración.

No se implementará una estrategia multi-región ni un plan formal de Disaster Recovery para el MVP.

El SLO de producción, los objetivos de recuperación RTO/RPO y la estrategia de respaldo y restauración se definirán antes de la salida a producción, considerando el costo y la criticidad del servicio.

---

## Q10 — Herramientas de prueba/seguridad concretas (confirmación del stack de calidad)

team-practices dejó herramientas "por definir con el stack". Dado el runtime de Q1, propongo (para TS; equivalentes si Python):

- **A.** Test runner + cobertura nativa del runtime (p. ej. **Vitest** o **Jest** con cobertura, umbral 80% línea en CI). Validación de esquemas **zod** (TS) / Pydantic (Python). Linter con plugin de seguridad (**ESLint + eslint-plugin-security** / Ruff reglas S). Integración contra DynamoDB: **DynamoDB Local** como opción por defecto (LocalStack queda sujeto a verificar licencia/costo, como ya se afirmó). Escaneo de secretos (pre-commit + CI) y de dependencias/IaC en CI (ya mandatos). (recomendado.)
- **B.** Igual pero elegir **LocalStack** para integración desde ya (sujeto a que verifiquemos licencia/costo antes).
- **X. Other (please specify)**

[Answer]:A. Adoptar herramientas coherentes con el runtime Python seleccionado en Q1.

El stack inicial de calidad contemplará:

Pruebas automatizadas: pytest como framework principal de pruebas.

Cobertura: pytest-cov, con un umbral mínimo de 80 % de cobertura de líneas en CI y cobertura de ramas reforzada para lógica crítica.

Validación de datos: Pydantic para validar y estructurar las entradas en los límites de confianza.

Calidad y estilo: Ruff para linting y formato del código Python.

Seguridad del código: herramientas de análisis estático y revisión de dependencias compatibles con Python, seleccionadas y verificadas durante el diseño técnico.

Integración con DynamoDB: DynamoDB Local como alternativa inicial para pruebas locales de integración, sin asumir que sustituye las pruebas en el entorno AWS.

Gestión de secretos: escaneo automatizado de secretos antes de integrar cambios y en CI.

Dependencias e infraestructura: análisis de vulnerabilidades de dependencias y escaneo de IaC dentro del pipeline de calidad.

LocalStack no será una dependencia obligatoria del MVP. Su incorporación requerirá verificar previamente licencia, costo y beneficio frente a DynamoDB Local.

Las herramientas concretas, versiones y comandos ejecutables se documentarán cuando se cierre el stack técnico. No se inventarán comandos ni se declarará una verificación como exitosa sin haberla ejecutado.

---

## Assumptions & Open Questions

- [assumption] Las decisiones de tech-stack (Q1, Q2, Q10) son **transversales**: se fijan aquí (primera unidad) y aplican a las 9 unidades; se registran en `project.md ## Tech Stack` al promover (o se reconfirman si una unidad posterior necesita algo distinto).
- [assumption] Los umbrales numéricos son metas de MVP en dev, afinables en NFR Design y antes de producción (NFR5/OQ1).
- [assumption] El modelo físico de datos (DynamoDB single-table vs. multi-table, claves) sigue diferido a data-modelling / Infrastructure Design (OQ2); aquí solo se fijan targets NFR, no el esquema.
- [assumption] Proveedor de pasarela y tarifas (OQ3) no afectan a u1-tenants.

- [assumption] Python será el runtime de las Lambdas backend de las nueve unidades. La tecnología del frontend se definirá de manera independiente.

- [assumption] Las decisiones de runtime, validación, pruebas y herramientas de calidad serán transversales al proyecto y se registrarán en project.md dentro de Tech Stack.

- [assumption] Los umbrales de latencia son objetivos iniciales del MVP y deberán validarse con pruebas representativas, diferenciando arranques en frío y ejecuciones calientes.

- [assumption] La carga de 10–50 solicitudes por segundo es una hipótesis de dimensionamiento, no una demanda confirmada del piloto.

- [assumption] El entorno dev debe mantenerse dentro del presupuesto máximo de USD 10 mensuales, priorizando servicios bajo demanda y evitando capacidad provisionada sin justificación.

- [assumption] Las pruebas de aislamiento multi-tenant son obligatorias por unidad y forman parte de la validación transversal R3.

- [assumption] La protección de datos personales, los textos de información al titular y las políticas de conservación deberán validarse antes de operar comercialmente.

- [assumption] La disponibilidad administrada de AWS no sustituye las pruebas de recuperación, respaldo y restauración.

- [assumption] El modelo físico de datos y las claves de DynamoDB permanecen diferidos a Data Modelling e Infrastructure Design.

- [assumption] Las herramientas y comandos concretos de calidad se fijarán una vez definido el stack técnico.

- [OQ1] Los umbrales de NFR5 quedan definidos inicialmente en esta etapa y deberán validarse y ajustarse durante NFR Design.

- [OQ2] La estrategia física de almacenamiento en DynamoDB permanece pendiente de Data Modelling e Infrastructure Design.

- [OQ3] La selección de pasarela de pagos y sus tarifas no afecta a u1-tenants.

## Consolidated Summary Confirmation

El resumen consolidado de las decisiones de NFR Requirements para `u1-tenants` (Q1=B Python, Q2=A, Q3=A, Q4=A, Q5=A, Q6=A, Q7=A, Q8=A, Q9=A, Q10=A, con los matices registrados en cada respuesta) fue presentado al humano y confirmado.

[Answer]: Looks correct
