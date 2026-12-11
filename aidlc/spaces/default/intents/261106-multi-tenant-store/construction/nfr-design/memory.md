<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
2026-11-06T00:00:00Z — Reserva de subdominio (Q1=A): ítem de unicidad dedicado + attribute_not_exists + TransactWriteItems (Store + unicidad, todo-o-nada). El almacén es el único punto de serialización necesario; el escalado serverless no participa del invariante de unicidad.
2026-11-06T00:00:00Z — Registro coordinado (Q2=A): saga/orquestación simple en el borde con clave de idempotencia; sin 2PC; función coordinadora primero, Step Functions solo si se justifica. Fallo parcial deja Store en pending_activation (estado seguro).
2026-11-06T00:00:00Z — Componentes lógicos (Q7=A): 3 grupos cohesivos (gestión de tienda / operaciones super-admin / lecturas por contrato) + núcleo compartido; separación lógica, el nº de Lambdas/IAM se fija en Infrastructure Design.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
2026-11-06T00:00:00Z — Sin caché en MVP (Q3=A): prioriza simplicidad/evitar invalidación prematura sobre micro-latencia; punto de extensión documentado, con requisito de invalidación ante activate/suspend si se añade.
2026-11-06T00:00:00Z — Sin circuit breaker/bulkheads (Q5=A): resiliencia proporcional al riesgo; u1 solo depende de DynamoDB gestionado. Reintentos del SDK, no una segunda capa indiscriminada.
2026-11-06T00:00:00Z — Sin CMK por-tenant (Q8=A): aislamiento criptográfico por-tenant fuera de alcance del MVP; AWS-managed vs CMK por servicio se decide en Infrastructure Design por costo/control.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
2026-11-06T00:00:00Z — Nº final de Lambdas, política IAM por grupo, mecanismo de métricas (EMF vs custom), umbrales/ventanas de alarma, almacenamiento de auditoría, AWS-managed vs CMK: todo a Infrastructure Design.
2026-11-06T00:00:00Z — Modelo físico de datos (claves, GSIs, TransactWriteItems concreto): data-modelling.
2026-11-06T00:00:00Z — SLO numéricos formales (disponibilidad/latencia), RTO/RPO, backup/restauración: antes de producción.
