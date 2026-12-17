# Resumen de código — u1-tenants (TenantComponent)

> Fase: Construction / Code Generation (Bolt 1). Unidad: `u1-tenants`. Runtime Python. Plan aprobado de 12 pasos, todos ejecutados y marcados `[x]`.

## Archivos creados / modificados

### Código de aplicación — `modules/u1-tenants/src/u1_tenants/`
- **domain/**: `errors.py` (errores tipados con código + HTTP), `enums.py` (ActivationState, PublicationState, Role, SubscriptionPlan, PaymentStatus, TaxScope), `subdomain.py` (normalización de slug BR3.1 + candidato con sufijo BR3.3), `entities.py` (Store/Subscription/TaxConfig + `operational` derivado), `rules.py` (máquinas de estado BR1.3/BR2.2, reactivación conserva publicación BR1.5, moneda inmutable BR7.2, cascada tributaria BR4.1–4.4).
- **boundary/** (módulo crítico R3): `context.py` (resolución de contexto; `tenantId` del contexto nunca del body; `reject_tenant_in_body`; autorización por operación falla-cerrado; denegación cross-tenant de owner_admin), `envelope.py` (sobre de error uniforme + mapeo HTTP 400/401/403/404/409/422), `schemas.py` (Pydantic `extra=forbid`, monedas ISO-4217, email/hex color).
- **repository/** (módulo crítico): `port.py` (puerto del repositorio), `dynamodb.py` (`TransactWriteItems`: ítem de unicidad `attribute_not_exists` + Store + Subscription + ítem de idempotencia por `registration_key`; detección portable de colisión; aislamiento estructural por `store_id`).
- **usecases/service.py**: create_store (super_admin, reserva con reintentos de sufijo, auditado; u1 no crea identidad), update_store (moneda inmutable con señal `has_orders`, valor seguro si falta), publish/unpublish (valida active), activate/suspend/reactivate (persiste `activatedAt`, conserva publicación), register_subscription (overdue no suspende), upsert/resolve tax (cascada), lecturas C1/C2/C9 (C9 sin Subscription/admin/PII).
- **handlers/**: `common.py` (patrón de handler delgado, correlationId, mapeo de errores, 500 sin filtrar internos), `wiring.py` (composition root por env var), `store_mgmt.py` (LC1), `superadmin_ops.py` (LC2), `contract_reads.py` (LC3; C9 público por subdominio).
- **observability/**: `logging.py` (JSON + correlationId, saneo anti-PII), `audit.py` (auditoría append-only del super-admin, sin secretos/PII).

### Pruebas — `modules/u1-tenants/tests/`
- `conftest.py` (doble en memoria del repositorio + factories tipadas + sink de auditoría).
- `unit/`: test_domain_rules, test_subdomain, test_context_resolution (crítico R3), test_boundary, test_usecases, test_handlers.
- `integration/`: test_isolation_r3 (suite negativa R3, corre sin AWS), test_repository_dynamodb (DynamoDB Local, `@pytest.mark.integration`, incluye concurrencia de unicidad de subdominio).

### IaC — `modules/u1-tenants/terraform/`
versions, variables, dynamodb (on-demand, KMS, PITR), s3_cloudfront (bucket privado, bloqueo público, OAC), iam (mínimo privilegio por grupo LC1/LC2/LC3), lambda (3 funciones = 3 dominios de fallo; invocación restringida a la HTTP API), cloudwatch (log groups + grupo de auditoría separado + alarmas de error), shared-platform (frontera de propiedad documentada; no recrea recursos base), outputs. **`envs/dev/`**: main/variables/outputs con `allowed_account_ids=["547887911593"]` (tienda-dev).

### Contratos y documentación
- `docs/openapi.u1-tenants.yaml` (C1/C2/C9 + superficie C15 super-admin).
- `modules/u1-tenants/README.md` (build/test; recomienda — no ejecuta — el `terraform apply` del owner).

### Config de calidad (raíz)
- `pyproject.toml` (pytest, pytest-cov con `branch=true` y `fail_under=80` global, Ruff con reglas de seguridad `S`, marker `integration`, pythonpath a `modules/u1-tenants/src`).
- `.gitignore`: **modificado** — se añadió un bloque Python/Terraform (fuera del bloque AI-DLC) para excluir `.venv/`, `__pycache__/`, cachés de pytest/ruff, cobertura, y artefactos locales de Terraform. Justificado por el plan (entregables limpios); no se tocó el bloque AI-DLC existente.

## Decisiones clave de implementación
- Arquitectura hexagonal ligera: dominio puro → puerto de repositorio → adaptador DynamoDB; casos de uso coordinan; handlers delgados en el límite.
- Reserva atómica de subdominio con `TransactWriteItems` (Store + ítem de unicidad + Subscription + ítem de idempotencia de registro), todo-o-nada; colisión → candidato con sufijo + reintento acotado.
- Aislamiento R3 estructural: toda clave incluye `store_id`; `tenantId` solo del contexto; denegación cross-tenant explícita de owner_admin.
- Valores iniciales de Subscription (`free`/`current`) inyectables (OQ-SUB-1, asunción a confirmar), no fijados a ciegas.
- Modelo físico DynamoDB (prefijos `TENANT#`/`SUBDOMAIN#`) usado de forma coherente con el team Code Style; su forma exacta se confirma en data-modelling (OQ2).

## Resumen de cobertura de pruebas
- **94 tests unitarios/aislamiento pasados, 4 deselected** (los de integración DynamoDB Local). Verificado independientemente por el orquestador (`pytest -m "not integration"` → `94 passed, 4 deselected`).
- Cobertura de módulos críticos: `rules.py` 100% (branch 8/8), `context.py` 97%, `subdomain.py` 95%, `service.py` 92%, `entities.py`/`enums.py`/`errors.py` 100%.
- La suite negativa de aislamiento R3 (7 tests) NO está marcada `integration`: se ejecutó en la corrida principal y pasó.

## Tests escritos pero NO ejecutados en esta etapa (con razón)
- **test_repository_dynamodb.py** (4 tests, `@pytest.mark.integration`): **no ejecutados — requieren DynamoDB Local**, no disponible en este entorno. Se ejecutan en CI / Build and Test contra DynamoDB Local (`DYNAMODB_LOCAL_ENDPOINT`). Registrados como "no ejecutados", NO como aprobados.

## Comandos ejecutados y resultados
- **Ruff** (`ruff check modules/u1-tenants`): PASA ("All checks passed!"). Se corrigieron 23 hallazgos de estilo/seguridad; ninguna corrección bajó un umbral.
- **pytest scoped** (`pytest modules/u1-tenants/tests -m "not integration" --cov=...`): 94 passed, 4 deselected. Exit code 1 **solo** por el piso global de cobertura (74.32% < 80%) — **no es un test fallido**: la corrida scoped a u1 no incluye el adaptador DynamoDB (cubierto por la suite de integración deseleccionada) ni el wiring de Lambda; el piso global del 80% lo verifica **Build and Test sobre la suite completa ensamblada** (unit-test-instructions.md). Umbral NO bajado.
- **terraform fmt -recursive**: exit 0. **terraform init -backend=false** + **terraform validate**: "Success! The configuration is valid." El agente NO ejecutó `apply`/`destroy`.

## Desviaciones del plan
Ninguna desviación funcional. Nota: el `.gitignore` se amplió con patrones Python/Terraform (justificado por el plan para entregables limpios), sin tocar el bloque AI-DLC. Una cobertura scoped por debajo del piso global es esperada por diseño (lo valida Build and Test en la suite completa).
