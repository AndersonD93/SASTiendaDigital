<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
2026-11-06T00:00:00Z — Secuenciación "walking-skeleton-first + risk-first": B1–B6 forman un esqueleto mínimo integrado (tenants→auth→catalog→inventory→orders→payments) que atraviesa todo el stack antes del hito de verificación; dentro de ese orden se respeta el DAG de build y además el orden de riesgo R3 (pagos/idempotencia) → R1 (aislamiento multi-tenant) → R2 (consistencia inventario-orden).
2026-11-06T00:00:00Z — Un Bolt = una unidad (Q4=A); 9 unidades → 14 Bolts porque las unidades mayores (u6-payments, u7-admin, u8-storefront, u9-frontend) se dividieron en Bolts incrementales. B1–B6 esqueleto, hito de verificación, luego B7–B14.
2026-11-06T00:00:00Z — No existe unidad u0-walking-skeleton (decidido en Units Generation, Q6=B): el esqueleto es un hito de integración verificable, no una unidad ni un Bolt propio.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
2026-11-06T00:00:00Z — Iteración unit-major + ejecución serial (sin swarm): se prioriza claridad de checkpoints y trazabilidad 1:1 Bolt↔unidad sobre paralelismo; aceptable para un equipo pequeño y greenfield.
2026-11-06T00:00:00Z — Sin WSJF (Q3): la secuenciación se gobierna por dependencias de build + riesgo, no por un cálculo coste-de-retraso; para un MVP greenfield el DAG ya fija el orden y WSJF añadiría ceremonia sin valor.
2026-11-06T00:00:00Z — Checkpoints gated (Q8=A) en lugar de autónomo: el humano revisa cada checkpoint de Construction; prioriza control sobre velocidad en la primera entrega.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
2026-11-06T00:00:00Z — OQ-US-1: consulta de pedido como invitado queda fuera del MVP (solo autenticado, C14); revisar en una iteración posterior.
2026-11-06T00:00:00Z — Proveedor de pasarela de pago (dependencia externa) aún sin elegir; bloquea u6-payments en Construction.
2026-11-06T00:00:00Z — Comando de verificación de Construction diferido (greenfield): se definirá en el primer checkpoint del esqueleto, no ahora.
