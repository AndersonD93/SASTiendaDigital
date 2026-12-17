# Plan de generación de código — u1-tenants (TenantComponent)

## Summary

- Builds: el servicio backend de u1-tenants en Python (modelo de dominio Store/Subscription/TaxConfig, casos de uso, repositorio DynamoDB con reserva atómica de subdominio, handlers Lambda tras API Gateway HTTP API, validación Pydantic en el límite, envelope de error uniforme) y su IaC Terraform en `modules/u1-tenants/`.
- Touches: `modules/u1-tenants/` (código app + tests + Terraform), `envs/dev/` (composición), `docs/openapi.u1-tenants.*` (spec de contratos C1/C2/C9/C15 de u1); archivos de configuración de calidad (pyproject/ruff/pytest) en la raíz si no existen.
- Tests: metodología `custom` (test-after general + test-alongside en los módulos críticos: resolución de tenantId y reserva atómica de subdominio). pytest + pytest-cov; piso 80% línea global (verificado por Build and Test en la suite completa), branch reforzada en los módulos críticos; ~18-26 tests de u1 (dominio, reglas, repositorio con DynamoDB Local, handlers, aislamiento negativo R3).

> Unidad: `u1-tenants` (service, M). Runtime Python; Lambda on-demand tras API Gateway HTTP API; DynamoDB on-demand (tabla propia, KMS); S3 privado + CloudFront para logos; Cognito authorizer. El agente NUNCA ejecuta `terraform apply`/`destroy` (solo `fmt`/`validate`); el owner aplica. Código e identificadores en inglés; prosa en español.
> Entradas: functional-design (entities/rules/functional-spec), nfr-design (security/performance/...), infrastructure-design (infra-spec/monitoring/cicd), contract-summary (C1/C2/C9/C15), unit-of-work, requirements.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "custom",
  "source": "team",
  "ordering": "Test-after como cadencia general — se implementa cada capa comprobable y luego se escriben y ejecutan sus pruebas de unidad e integración; para los módulos de dominio críticos (reserva de stock, estados de orden, idempotencia de pagos y resolución de `tenant_id`) la prueba se escribe **junto con la implementación**, no después; los criterios de aceptación de cada historia se expresan en **Given/When/Then**; se exige un piso del **80% de cobertura de línea** global en CI antes del merge más **cobertura de ramas (branch)** en los módulos de dominio críticos; y las pruebas de riesgo R1-R3 en verde son compuerta de salida del walking skeleton antes del checkpoint humano.",
  "scope": "feature",
  "test_strategy": "standard",
  "project_type": "greenfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra`, `classic` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "Scope `feature`, greenfield. Metodología general **test-after** con una excepción afirmada para los módulos de dominio críticos; por combinar cadencias (test-after general con prueba escrita junto con la implementación en los módulos críticos) la metodología agregada se marca como `custom`.\n\n- **Methodology**: custom\n- **Ordering**: Test-after como cadencia general — se implementa cada capa comprobable y luego se escriben y ejecutan sus pruebas de unidad e integración; para los módulos de dominio críticos (reserva de stock, estados de orden, idempotencia de pagos y resolución de `tenant_id`) la prueba se escribe **junto con la implementación**, no después; los criterios de aceptación de cada historia se expresan en **Given/When/Then**; se exige un piso del **80% de cobertura de línea** global en CI antes del merge más **cobertura de ramas (branch)** en los módulos de dominio críticos; y las pruebas de riesgo R1-R3 en verde son compuerta de salida del walking skeleton antes del checkpoint humano.\n- **Methodology evidence**: No es un valor puro porque mezcla dos cadencias. La general es `test-after`: se implementa la capa y luego se prueban unidad e integración, postura realista para un owner único a dedicación parcial. La excepción de los módulos de dominio críticos escribe la prueba junto con la implementación (cadencia de tipo test-alongside/ATDD), porque los escenarios Given/When/Then de reserva de stock, estados de orden, idempotencia de pagos y resolución de `tenant_id` deben derivar casos verificables que anclen la compuerta de salida del skeleton; tratarlos como test-after perdería ese anclaje. Los criterios de aceptación Given/When/Then al frente especifican el comportamiento antes de implementar (matiz BDD/ATDD en la especificación). La suma de una cadencia test-after general y una test-alongside en los módulos críticos es lo que hace que la metodología agregada sea `custom` y no `test-after`, `bdd` ni `atdd` puros.\n- **Coverage floor (global)**: piso del **80% de cobertura de línea** con ejecución en **CI antes del merge** (piso aditivo del scope `feature`; no reduce ni reemplaza la estrategia de pruebas activa, solo fija un mínimo). Se mide sobre el código de dominio/aplicación propio; se excluyen con justificación registrada el IaC (Terraform no se cubre con unitarios de app), los adaptadores finos a servicios AWS (se cubren por integración contra LocalStack/testcontainers) y el glue trivial de handlers. Las exclusiones siguen política de pragmas (proveedor real, verificadas corriendo el comando de cobertura, con rationale); nunca se amplían solo para pasar la compuerta.\n- **Branch coverage (módulos de dominio críticos)**: además del piso de línea, se mide **cobertura de ramas** en reserva de stock, máquina de estados de órdenes, idempotencia de pagos y resolución de `tenant_id`, donde las ramas condicionales son lo que puede fallar y la cobertura de línea se infla con glue. El alcance exacto y el umbral concreto se fijan en diseño.\n- **Compuertas de calidad en CI**: gate de merge (todas las pruebas de unidad e integración en verde, cobertura no decrece y cumple el piso, linter sin fallos, escaneo de seguridad sin críticos/altos); gate del walking skeleton (R1-R3 end-to-end en verde como condición de salida, antes del checkpoint humano); gate de regresión (la suite existente permanece en verde en todo cambio posterior).\n- **Suite existente**: cualquier cambio posterior mantiene la suite existente en verde; Build and Test verifica estos pisos y no se debilitan para hacer pasar un paso.\n- **Herramientas de prueba**: por definir junto con el stack/framework en la fase de diseño (medidor de cobertura nativo del runtime con umbral en CI; para la integración contra DynamoDB/EventBridge/Step Functions, **LocalStack es solo un ejemplo y NO una elección hecha**: queda **sujeto a verificar su licencia y costo** antes de adoptarlo, con **DynamoDB Local como alternativa** si la licencia/costo de LocalStack no encaja; property-based testing recomendado para reserva de stock e idempotencia; mutation testing selectivo opcional en módulos de riesgo). La elección de herramienta no cambia la metodología ni el ordering afirmados aquí."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Meet an 80% line-coverage floor.",
      "Run the selected tests in CI before merge."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "custom",
    "runner_step": "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Bootstrap the minimal test runner/configuration and record the exact unit-scoped command.",
      "Custom ordering - Test-after como cadencia general — se implementa cada capa comprobable y luego se escriben y ejecutan sus pruebas de unidad e integración; para los módulos de dominio críticos (reserva de stock, estados de orden, idempotencia de pagos y resolución de `tenant_id`) la prueba se escribe **junto con la implementación**, no después; los criterios de aceptación de cada historia se expresan en **Given/When/Then**; se exige un piso del **80% de cobertura de línea** global en CI antes del merge más **cobertura de ramas (branch)** en los módulos de dominio críticos; y las pruebas de riesgo R1-R3 en verde son compuerta de salida del walking skeleton antes del checkpoint humano.",
      "Implementation and tests - preserve that exact ordering; do not convert it to layer-local TDD.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:0f2ff96e039ddb4db7ab3675694c4cfb817298ebd11b00f01070cc0aa2824fa3",
  "contract_sha256": "sha256:398c86f6c1d729d9a6d1a9b79fec94a2c04fd163314549a5c852d1c66108c764"
}
```

## Estructura de directorios objetivo (monorepo)

```
modules/u1-tenants/
  src/u1_tenants/
    domain/            # entidades y reglas de dominio (Store, Subscription, TaxConfig; invariantes)
    usecases/          # casos de uso (create_store, update_store, publish, activate, suspend, reactivate, register_subscription, resolve_tax_config, get_* lecturas)
    repository/        # puerto + adaptador DynamoDB (reserva atómica de subdominio via TransactWriteItems)
    boundary/          # validacion Pydantic en el limite + envelope de error uniforme + resolucion de contexto/tenantId
    handlers/          # handlers Lambda por grupo logico (LC1 store-mgmt, LC2 superadmin-ops, LC3 contract-reads)
    observability/     # logging estructurado JSON + correlationId + auditoria super-admin
  tests/
    unit/              # dominio, reglas, casos de uso
    integration/       # repositorio contra DynamoDB Local; aislamiento negativo R3
  terraform/           # modulo Terraform de u1 (Lambdas, DynamoDB, S3, IAM, log groups, alarmas)
  README.md
docs/
  openapi.u1-tenants.yaml   # spec OpenAPI de los contratos que u1 provee (C1/C2/C9 + superficie C15)
envs/dev/                   # composicion del modulo u1-tenants con allowed_account_ids de tienda-dev
```

## Pasos de implementación (ordenados; trazan a historias US1.x y reglas BRx.y)

- [x] **Step 1 — Bootstrap del runner de pruebas y config de calidad.** Crear/asegurar `pyproject.toml` (o equivalente) con pytest, pytest-cov, Ruff (con reglas de seguridad `S`), y la config de cobertura (piso 80% línea; branch en módulos críticos). Dejar el comando de pruebas de u1 ejecutable ANTES del primer test. (Habilita todo; Testing Contract: runner readiness primero.)
- [x] **Step 2 — Spec OpenAPI de contratos de u1.** `docs/openapi.u1-tenants.yaml` con C1 (getTenantActivationStatus), C2 (getStore, getTaxConfig), C9 (proyección pública) y la superficie C15 del super-admin (crear/activar/suspender/reactivar, plan/estado). Fuente de verdad de contratos (team-practice). (Traza C1/C2/C9/C15.)
- [x] **Step 3 — Modelo de dominio (entities) + reglas (test-after).** Implementar `domain/` con Store (activationState, publicationState, subdomain, currency, activatedAt), Subscription (plan, paymentStatus), TaxConfig (scope, scopeRef, ratePercent, isExempt) y las reglas BR1.x (activación), BR2.x (publicación), BR4.x (cascada tributaria), BR5.x (suscripción), BR7.x (validaciones/moneda). Luego tests unitarios de dominio/reglas. (Traza US1.1/US1.2/US1.3/US1.4, AC5.2.3/5.2.4, BR1–BR7.)
- [x] **Step 4 — Resolución de tenantId / contexto (módulo crítico, test-alongside).** Implementar en `boundary/` la resolución y validación del contexto de autorización (identidad/rol/tenantId del contexto, nunca del cuerpo; defensa en profundidad) **junto con** sus pruebas (incluye casos negativos de aislamiento). (Módulo crítico R3; BR6.3; test-alongside por posture.)
- [x] **Step 5 — Envelope de error uniforme + validación Pydantic en el límite.** Implementar el sobre de error (`error.code/message/details[]/requestId/correlationId`) y los validadores Pydantic de entrada; mapeo de códigos HTTP (400/401/403/404/409/422). Tests unitarios. (team Code Style; boundary validation.)
- [x] **Step 6 — Repositorio DynamoDB + reserva atómica de subdominio (módulo crítico, test-alongside).** Puerto de repositorio + adaptador DynamoDB; `createStore` con **TransactWriteItems** (ítem Store + ítem de unicidad `attribute_not_exists`), idempotencia por clave de registro, colisión→sufijo+reintento. Pruebas de integración contra **DynamoDB Local** **junto con** la implementación (incluye concurrencia de unicidad de subdominio). (Módulo crítico; BR3.1/BR3.2/BR3.3/BR8.2; test-alongside.)
- [x] **Step 7 — Casos de uso (usecases) + tests (test-after).** create_store (coordinado; u1 no crea identidad), update_store (moneda inmutable con hasOrders, BR7.2), publish/unpublish (valida active, BR2.2), activate/suspend/reactivate (super_admin, persiste activatedAt, BR1.x), register_subscription (super_admin, BR5.x), resolve_tax_config (cascada, BR4.x), lecturas C1/C2/C9 (C9 solo datos públicos, sin Subscription/PII). Tests unitarios por caso de uso. (Traza US1.1/1.2/1.3/1.4, US3.2 parte, US5.2 parte, US7.1/7.2 parte.)
- [x] **Step 8 — Handlers Lambda por grupo lógico (test-after).** `handlers/` LC1 (store-mgmt), LC2 (superadmin-ops), LC3 (contract-reads); handlers delgados: validan contexto+entrada, invocan caso de uso, mapean a envelope. Observabilidad: logging JSON + correlationId; auditoría super-admin separada. Tests de handler. (Traza logical-components; NFR1.x/NFR6.x.)
- [x] **Step 9 — Pruebas negativas de aislamiento multi-tenant (R3).** Suite explícita: owner_admin del tenant A no accede a recursos del tenant B por ninguna ruta; ninguna consulta omite el filtro de tenantId. (DoD de u1; aporta a R3 del skeleton.)
- [x] **Step 10 — IaC Terraform `modules/u1-tenants/terraform/`.** Módulo con: Lambdas (LC1/LC2/LC3), tabla DynamoDB on-demand cifrada KMS, bucket S3 privado + CloudFront OAC, roles IAM de mínimo privilegio por grupo, log groups, alarmas CloudWatch; recursos compartidos base (API GW HTTP API, Cognito User Pool, Budgets) marcados como de plataforma; composición desde `envs/dev` con `allowed_account_ids=547887911593`. El agente corre solo `terraform fmt`/`validate` (NUNCA `apply`). (Traza infrastructure-specification; prohibiciones de proyecto.)
- [x] **Step 11 — README del módulo + notas de ejecución.** `modules/u1-tenants/README.md` con cómo construir/probar; se recomienda (no ejecuta) el comando de `terraform apply` para el owner. (Documentación.)
- [x] **Step 12 — Ejecutar linter + suite de u1 y registrar resultados.** Correr Ruff y la suite de pruebas de u1 (comando scoped de `unit-test-instructions.md`), `terraform fmt`/`validate`; registrar resultados en code-summary. (Verificación local; el piso de cobertura global lo valida Build and Test.)

## Trazabilidad historia → paso

| Historia / regla | Pasos |
|---|---|
| US1.1 (crea tienda) | Step 3, 6, 7, 8 |
| US1.2 (config básica) | Step 3, 5, 7, 8 |
| US1.3 (plan/estado suscripción) | Step 3, 7, 8 |
| US1.4 (activación) | Step 3, 7, 8 |
| US3.2 parte (publicar: valida active) | Step 3, 7, 8 |
| US5.2 parte (TaxConfig) | Step 3, 7 |
| US7.1 parte (config tributaria) | Step 3, 7, 8 |
| US7.2 parte (ops globales super-admin) | Step 7, 8 |
| R3 aislamiento (NFR1.1) | Step 4, 9 |
| BR3.x subdominio atómico | Step 6 |
| Contratos C1/C2/C9/C15 | Step 2, 7, 8 |
| Infra (Terraform) | Step 10 |

## Notas de cumplimiento

- El agente NUNCA ejecuta `terraform apply`/`destroy`; solo `fmt`/`validate`. El owner ejecuta `apply` tras revisar el plan.
- Sin secretos en el repo; referencias a Secrets Manager/SSM. Sin PII/tokens/secretos en logs. Sin datos de tarjeta (N/A en u1).
- Cifrado KMS en reposo + TLS en tránsito. Mínimo privilegio IAM.
- Código e identificadores en inglés; prosa/documentación en español.
- Los pisos de cobertura y targets NFR son obligaciones; no se relajan para pasar un paso.
