<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
2026-11-06T00:00:00Z — u1-tenants: activación (pending_activation→active↔suspended) y publicación (unpublished↔published) se modelan como DOS máquinas de estado independientes en Store; la publicación solo es alcanzable si active, y una tienda suspended no opera públicamente aunque siga published.
2026-11-06T00:00:00Z — La verificación de contenido mínimo para publicar (≥1 categoría, ≥1 producto con stock, config tributaria) se compone en u7-admin por contrato; u1 solo valida que la tienda esté active. Mantiene la propiedad del dato de tienda en u1 y la composición multi-unidad fuera.
2026-11-06T00:00:00Z — Subdominio AUTOGENERADO (Q3=B) con reserva atómica de unicidad (Q4=A): colisión → sufijo + reintento; agotado → error controlado. El patrón de unicidad bajo concurrencia es el mismo que el de stock (R1).

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
2026-11-06T00:00:00Z — Q3=B (generación automática del subdominio) se aparta del fraseo literal de AC1.1.3 (que presuponía intento explícito del Owner): con generación automática, "subdominio ya en uso" se resuelve internamente con sufijo (BR3.3), no como rechazo al Owner. No cambia la intención de la historia (subdominio único por tienda), solo el mecanismo.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
2026-11-06T00:00:00Z — Q6=C (sin tasa tributaria por defecto; ausencia = error de configuración que bloquea publicación/checkout) sobre Q6=A (tasa por defecto). Se prioriza correctitud tributaria explícita sobre conveniencia: ningún producto se publica/vende sin regla tributaria aplicable; la exención es siempre explícita (isExempt). Reconcilia el paso (3) de la cascada de Q5.
2026-11-06T00:00:00Z — Auditoría de operaciones del super-admin como preocupación transversal (Q8=A), NO como entidad de dominio propia (TenantAuditEntry). Menos superficie de modelo en u1; el log de auditoría es transversal.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
2026-11-06T00:00:00Z — OQ-SUB-1: momento exacto de creación de Subscription y asignación inicial de plan/paymentStatus. Asunción de diseño a confirmar: se crea con la Store (plan=free, paymentStatus=current). No introducir un tercer estado de paymentStatus sin aprobación.
2026-11-06T00:00:00Z — Moneda COP priorizada para el piloto (Q9); el conjunto ISO-4217 soportado se amplía en diseño. Las tasas/obligaciones tributarias legales requieren validación contable antes de operar (no las fija esta etapa).
2026-11-06T00:00:00Z — Modelo físico de datos (claves DynamoDB, single-table vs multi-table, índices; forma exacta de la reserva atómica del subdominio) diferido a data-modelling / Infrastructure Design.
