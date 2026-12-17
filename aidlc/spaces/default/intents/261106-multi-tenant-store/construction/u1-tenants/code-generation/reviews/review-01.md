## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-13T00:00:00Z
**Iteration:** 1
**Verdict Dictated:** no

Revisión adversarial del **código generado** de la unidad `u1-tenants` (TenantComponent) contra el plan aprobado de 12 pasos y el diseño upstream (entities/rules/functional-spec, security-design, infrastructure-specification, contratos C1/C2/C9/C15). El foco fue probar que el código REFUTA sus propias promesas: aislamiento R3, reserva atómica de subdominio, ADR-008 y las guardas del proyecto. No se encontró un defecto bloqueante; las observaciones son menores y no impiden implementar/integrar.

### Hallazgos

**Prior findings**

| ID | Now | Severity | Note |
|---|---|---|---|

**New findings**

| Severity | Location | Finding | Required action |
|---|---|---|---|
| Minor | modules/u1-tenants/src/u1_tenants/usecases/service.py > resolve_tax_config / get_store_projection / get_activation_status (lecturas C1/C2) | Las lecturas por contrato C1/C2 (estado de activación, proyección de tienda, resolución tributaria) no invocan `require_owner_admin_for_tenant`: resuelven el `store_id` del parámetro de ruta sin exigir que coincida con el tenant del contexto. Es coherente con el diseño (C1/C2 son contratos de servicio interno consumidos por u2-auth/u3-catalog, con `tenantId` del contexto y autenticación de servicio, no rutas de Owner/Admin), por lo que NO es una fuga de aislamiento del alcance de u1; pero deja la verificación de pertenencia del lado del consumidor/authorizer. Las pruebas negativas R3 cubren las escrituras de owner, no estas lecturas internas. | Documentar explícitamente (comentario en el handler/caso de uso o nota de contrato) que la confianza de C1/C2 recae en la autenticación de servicio y el `tenantId` del contexto resuelto por el authorizer; cuando se defina el modelo de autorización de servicio en operación, confirmar que ninguna ruta de owner reutiliza estas lecturas sin el chequeo de pertenencia. |
| Minor | modules/u1-tenants/terraform/iam.tf > grupo lc2 (superadmin-ops) | El comentario del archivo dice que LC2 tiene "lectura + escritura + escritura de auditoría", pero LC2 reutiliza exactamente la misma política `dynamo_write` que LC1 y no hay una sentencia IAM distinta de "escritura de auditoría" (la auditoría del super-admin se emite a un grupo de logs de CloudWatch separado vía el sink, cubierto por la política `logs`). El permiso efectivo es correcto y de mínimo privilegio; solo el comentario sugiere un permiso que no existe como sentencia aparte. | Ajustar el comentario para reflejar que la auditoría va al flujo de logs separado (no a una sentencia DynamoDB de auditoría), o separar la política de LC2 si en Infrastructure Design la auditoría pasa a un almacén append-only dedicado con su propio permiso. |
| Minor | modules/u1-tenants/src/u1_tenants/repository/dynamodb.py > create_store_atomic (ítem Subscription) | Dentro del `TransactWriteItems`, los Put de unicidad de subdominio, Store y registro llevan `attribute_not_exists(PK)`, pero el Put de Subscription no lleva condición. Al ser todo-o-nada dentro de la transacción la atomicidad se preserva y la guarda previa por `registration_key` evita duplicados, así que no hay defecto funcional; sin embargo la Subscription podría sobrescribir un ítem preexistente con la misma PK/SK en un escenario no previsto por el flujo actual. | Opcional: añadir `attribute_not_exists(PK)` (o `attribute_not_exists(SK)`) también al Put de Subscription para que la invariante "crear solo si no existe" sea explícita y uniforme en toda la transacción de creación. |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| pytest (scoped, `-m "not integration"`) | 94 passed, 4 deselected | Verificado de forma independiente por el revisor; coincide con code-summary. La suite negativa de aislamiento R3 (no marcada `integration`) corre aquí y pasa. |
| pytest integration (DynamoDB Local) | 4 deselected (no ejecutados) | Correcto: requieren DynamoDB Local; registrados como "no ejecutados", no como aprobados. Son pruebas reales de concurrencia/atomicidad (incluye "exactamente uno gana"), no stubs. Se ejecutan en Build and Test. |
| grep secretos (AKIA / claves privadas / password= / api_key=) | Sin coincidencias en modules/, envs/, docs/ | No hay secretos ni credenciales embebidas; las credenciales ficticias de DynamoDB Local están en tests con `# noqa: S106` justificado. |
| grep `terraform apply|destroy` en código/CI | Solo en prosa/comentarios/memoria (nunca cableado) | No hay `terraform apply`/`destroy` ejecutado por código ni CI; se respeta la prohibición del proyecto. |

### Summary

El código generado implementa fielmente el plan y el diseño: aislamiento R3 (tenantId solo del contexto, `reject_tenant_in_body`, denegación cross-tenant de owner_admin, claves por `store_id`, suite negativa explícita que pasa), reserva atómica de subdominio por `TransactWriteItems` con `attribute_not_exists` + idempotencia por `registration_key` + reintento con sufijo + detección portable de colisión, ADR-008 (u1 no crea identidades ni llama a u2), proyección pública C9 sin Subscription/PII, envelope de error uniforme, logging anti-PII y auditoría separada append-only, y guardas de Terraform (DynamoDB on-demand+KMS+PITR, S3 privado+OAC, IAM de mínimo privilegio, `allowed_account_ids` de dev). Verdicto READY; los tres hallazgos son menores y no bloquean.

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| - | - | - | No findings | No action required | Resolved |
