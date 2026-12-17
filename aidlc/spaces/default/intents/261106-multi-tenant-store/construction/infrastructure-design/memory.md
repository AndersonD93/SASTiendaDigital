<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
2026-11-06T00:00:00Z — Stack AWS u1: HTTP API v2 + Cognito User Pool (authorizer JWT) + Lambda Python on-demand + tabla DynamoDB propia (KMS) + S3 privado + CloudFront (OAC) para logos. Recursos transversales (API GW, Cognito, CloudFront, Budgets, observabilidad base) aprovisionados en Bolt 1 con PROPIEDAD LOGICA DE PLATAFORMA (tabla Shared Infrastructure), no de u1 en exclusiva; el bucket de estado TF es infra base preexistente (u1 no lo recrea).
2026-11-06T00:00:00Z — CI/CD GitHub Actions: valida (fmt/validate, Ruff, pytest+cov 80%, escaneo secretos/deps/IaC) pero NO despliega; OIDC federation para plan (rol de planificacion sin modificacion, no "solo lectura"); el owner ejecuta apply tras revisar el plan.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
2026-11-06T00:00:00Z — Despliegue directo a dev sin blue/green/canary (Q7): proporcional al trafico/costo del MVP; rollback distingue codigo-config / infraestructura / datos-esquema (versionar TF != restaurar datos). X-Ray diferido (cadena corta de u1).
2026-11-06T00:00:00Z — HTTP API v2 sobre REST API v1 (Q1): menor costo/latencia; se acepta renunciar a features avanzadas de REST (usage plans, validacion nativa) hasta que se justifiquen.
2026-11-06T00:00:00Z — u1 aprovisiona la infra compartida base del esqueleto (Q10) en lugar de diferirla a un Bolt de plataforma: desbloquea el arranque end-to-end; la compartir se documenta para evitar duplicacion.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
2026-11-06T00:00:00Z — Matiz de seguridad (Q2): un claim de rol en token de larga vida NO es la fuente actual de permisos; contemplar cambios de rol/suspension/revocacion. Estrategia de actualizacion de permisos/membresia se concreta en el diseno de autenticacion de u2.
2026-11-06T00:00:00Z — Matiz CI (Q6): el rol OIDC de CI necesita leer estado S3, usar KMS del estado y gestionar el lock del backend; es "planificacion sin modificacion", no solo-lectura estricto.
2026-11-06T00:00:00Z — Modelo fisico DynamoDB (PK/SK/GSI) en data-modelling; eleccion final escaner IaC (Checkov vs tfsec) y canal de notificacion de alarmas en implementacion/operacion; SLO/RTO/RPO/backup antes de produccion.
