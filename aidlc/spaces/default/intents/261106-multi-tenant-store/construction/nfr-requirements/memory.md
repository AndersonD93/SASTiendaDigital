<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
2026-11-06T00:00:00Z — Tech-stack backend TRANSVERSAL decidido en la primera unidad (Q1=B): Python (versión soportada por Lambda, a fijar en diseño técnico) para las 9 unidades backend; Pydantic en el límite; pytest+pytest-cov (80% línea + branch crítico); Ruff (lint+seguridad); DynamoDB Local para integración. El frontend (u8/u9) elige su stack por separado. Candidato a persistir en project.md ## Tech Stack.
2026-11-06T00:00:00Z — Umbrales de latencia (OQ1) fijados para u1: lecturas p95<300ms/p99<600ms, escrituras p95<600ms/p99<1000ms; cold vs warm reportados por separado; metas de MVP, no SLA.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
2026-11-06T00:00:00Z — Python (Q1=B) sobre Node/TypeScript (opción recomendada A): el equipo prioriza consistencia Python en desarrollo/validación/pruebas/mantenimiento; acepta el costo de un stack distinto al frontend. Decisión del humano, no de la recomendación.
2026-11-06T00:00:00Z — Sin SLA/SLO numérico de disponibilidad en dev (Q9=A): se apoya en serverless multi-AZ gestionado; SLO/RTO/RPO/backup se formalizan antes de producción. Prioriza costo (techo 10 USD/mes) y simplicidad del MVP sobre garantías formales tempranas.
2026-11-06T00:00:00Z — Lambda y DynamoDB on-demand en dev (Q4=A), sin capacidad provisionada: prioriza costo bajo y pago-por-uso; acepta mayor variabilidad de latencia (cold starts) a cambio.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
2026-11-06T00:00:00Z — Versión exacta de Python soportada por Lambda, elección API Gateway HTTP vs REST, y herramienta SAST/escaneo de dependencias Python: a fijar en diseño técnico.
2026-11-06T00:00:00Z — Umbrales de NFR5 (OQ1) se validan/afinan en NFR Design; modelo físico DynamoDB (OQ2) en data-modelling/Infrastructure Design.
2026-11-06T00:00:00Z — Textos y políticas de protección de datos (Ley 1581) a validar jurídicamente antes de operar (A2).
