# Diseño de monitoreo — u1-tenants (TenantComponent)

> Fase: Construction / Infrastructure Design (Bolt 1). Unidad: `u1-tenants`.
> Implementación en **CloudWatch** de la estrategia de `observability-design` (NFR Design). Tabular. Umbrales concretos afinables en operación.

## Métricas & KPIs

| Metric | Source | Threshold | Why it matters |
|---|---|---|---|
| Latencia por operación (p50/p95/p99) | CloudWatch (EMF / custom), dimensiones `operation`/`result` | lecturas p95<300ms/p99<600ms; escrituras p95<600ms/p99<1000ms (metas MVP) | Verifica NFR5.1/5.2; cold vs. warm como dimensión separada (NFR5.3). |
| Conteo de operaciones por tipo y resultado | CloudWatch métricas | — (observación) | Volumen y tasa de éxito/error por operación. |
| Tasa de error 4xx/5xx | CloudWatch (API GW + Lambda) | 5xx anómalo sobre línea base (ventana a fijar) | 5xx = fallo del servicio; 4xx = cliente (no necesariamente incidente). |
| Throttling (Lambda/DynamoDB) | CloudWatch | > 0 sostenido | Señal de límite de capacidad/concurrencia bajo on-demand. |
| Denegaciones por aislamiento (eventos explícitos) | Métrica emitida por el handler ante denegación por control de aislamiento | patrón anómalo (no un 403 aislado) | Señal de seguridad R3; **un 403 genérico NO es automáticamente incidente de aislamiento**. |
| Operaciones de ciclo de vida (create/activate/suspend/reactivate) | CloudWatch métricas | — (observación) | Seguimiento de operaciones sensibles del super-admin. |

> **Cardinalidad controlada**: dimensiones de baja cardinalidad (`unit`/`operation`/`result`). `tenantId` y `correlationId` **no** se usan como dimensiones métricas (viven en los logs).

## Alerts

| Alert | Condition | Severity | Routes to |
|---|---|---|---|
| Error 5xx anómalo | tasa de 5xx supera la línea base en la ventana definida | Alta | Notificación al owner (canal a fijar en operación) |
| Fallos persistentes de operación crítica | fallos repetidos de create/activate/suspend en ventana corta | Alta | Owner |
| Patrón de denegación por aislamiento | eventos explícitos de denegación cross-tenant por encima de umbral | Alta (seguridad) | Owner (revisión de seguridad) |
| Throttling sostenido | throttling de Lambda/DynamoDB > 0 sostenido | Media | Owner |
| Presupuesto dev al 80% | AWS Budgets alcanza 80% del techo de 10 USD/mes | Media | Owner (control de costo; notificación, no corte) |

> Umbrales y ventanas de evaluación concretos se fijan en operación (Observability Setup / Infrastructure Implementation), evitando alertar por eventos aislados legítimos.

## SLIs / SLOs

| SLI | SLO target | Measurement window |
|---|---|---|
| Disponibilidad (proporción de solicitudes válidas que terminan OK, excluyendo 4xx de cliente y denegaciones legítimas) | **a fijar antes de producción** (medido en MVP como indicador) | a fijar (p. ej. 30 días rolling en prod) |
| Latencia (proporción de operaciones que cumplen el p95 objetivo) | **a fijar antes de producción** | a fijar |

> En dev/MVP los SLI se **miden** para conocer el comportamiento; los SLO numéricos formales (y RTO/RPO) se establecen antes de habilitar producción, con ventana y volumen representativos.

## Logs & Tracing

- **Logs**: estructurados **JSON** por log group de Lambda, con `correlationId`, `unit`, `operation`, `result`, timestamp y código de error; **sin** PII, tokens, secretos ni datos tributarios sensibles. Retención **30 días en dev** (acotada por costo; revisable según obligaciones de conservación).
- **Auditoría del super-admin**: flujo **separado** del log operativo (log group/almacén dedicado), **append-only**, acceso restringido, protegido frente a modificación por roles ordinarios; registra actor, acción, `storeId`, timestamp, resultado y cambio de estado.
- **Tracing**: **X-Ray diferido** (la cadena de u1 es corta: handler→DynamoDB); se reconsidera cuando la trazabilidad distribuida lo justifique.
- **Dashboards**: panel básico de u1 (salud, errores, latencia, operaciones de ciclo de vida); dashboards comunes en la observabilidad base de plataforma.

## Sources

- [observability-design] NFR6.2–6.11, NFR1.10, NFR9.2.
- [nfr-requirements] observability-requirements; performance-requirements (umbrales).
- Q8 de `infrastructure-design-questions.md`.

## Assumptions & Open Questions

- [assumption] Umbrales/ventanas de alarma y mecanismo de métricas (EMF vs. custom) se concretan en operación.
- [assumption] SLO numéricos, RTO/RPO antes de producción.
- [OQ] Canal concreto de notificación de alarmas (email/SNS) a fijar en operación.
