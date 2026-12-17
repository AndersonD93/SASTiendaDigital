<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
2026-11-06T00:00:00Z — Código de u1-tenants generado por el developer-agent en arquitectura hexagonal ligera (domain puro → puerto repo → adaptador DynamoDB; usecases coordinan; handlers delgados LC1/LC2/LC3). Python, pydantic en el límite, TransactWriteItems para la reserva atómica de subdominio, aislamiento R3 estructural por store_id. Terraform `modules/u1-tenants/` + `envs/dev` con allowed_account_ids tienda-dev. 94 tests pasados (verificado independientemente); 4 de integración DynamoDB Local no ejecutados (no disponible) registrados como tal.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
2026-11-06T00:00:00Z — `.gitignore` ampliado con bloque Python/Terraform (fuera del bloque AI-DLC) para excluir .venv/__pycache__/cachés/cobertura/artefactos TF locales. Justificado por el plan (entregables limpios); el `.gitignore` es del usuario pero el cambio era necesario para no commitear artefactos de build.
2026-11-06T00:00:00Z — Cobertura scoped a u1 (74.32%) por debajo del piso global 80%: es esperado por diseño (el adaptador DynamoDB lo cubre la suite de integración deseleccionada; el piso global lo valida Build and Test en la suite completa ensamblada). Umbral NO bajado.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
2026-11-06T00:00:00Z — Metodología custom respetada: módulos críticos (resolución de contexto/tenantId y reserva atómica de subdominio) escritos test-alongside; resto test-after. Tests de integración del repositorio marcados @pytest.mark.integration para poder deseleccionarlos sin DynamoDB Local local.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
2026-11-06T00:00:00Z — Pruebas de integración DynamoDB Local (reserva atómica + concurrencia de unicidad) no ejecutadas en este entorno (falta DynamoDB Local); se ejecutan en CI/Build and Test. Son parte de la evidencia R1/R3 del skeleton.
2026-11-06T00:00:00Z — OQ-SUB-1: valores iniciales de Subscription (free/current) inyectables, a confirmar. Modelo físico DynamoDB (PK/SK/GSI exactos) en data-modelling (OQ2).
