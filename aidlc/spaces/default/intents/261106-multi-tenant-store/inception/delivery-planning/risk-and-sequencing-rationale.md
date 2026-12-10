# Rationale de riesgo y secuencia — Plataforma de tienda virtual multi-negocio

> Fase: Inception / Delivery Planning. Fecha: 2026-11-12. El porqué del orden de los Bolts. Heurística usada: **walking-skeleton-first** (Cockburn) + **riesgo-primero** (risk-first). No se usó un modelo numérico WSJF (owner único + agente; el orden lo dictan el DAG y el riesgo, no una hoja de cálculo).
> Entradas upstream: `bolt-plan.md`, `unit-of-work-dependency.md`, `requirements.md`, `team-practices.md`.

## Heurística elegida y por qué

- **Walking-skeleton-first (Cockburn):** la primera pasada de las unidades construye el corte vertical integrado mínimo que recorre todo el flujo (crear tienda → activar → producto con stock → publicar → comprar con reserva → pago manual → `paid`). Prueba que las piezas conectan antes de invertir en features.
- **Riesgo-primero:** dentro de lo que el DAG permite, se ataca antes lo de mayor riesgo. La práctica afirmada del equipo dice explícitamente que **el riesgo tiene prioridad sobre el valor visible**.
- **Por qué no WSJF:** con un solo owner + agente y un DAG que ya restringe fuertemente el orden, un modelo numérico (valor/urgencia/tamaño) añadiría ceremonia sin cambiar las decisiones. El rationale por Bolt (qué dependencia satisface, qué riesgo reduce, qué resultado verificable entrega) es suficiente y más transparente.

## Orden de ataque de riesgos

| Prioridad | Riesgo | Por qué primero | Dónde se ejercita |
|---|---|---|---|
| 1 | **R3 — aislamiento multi-tenant** | Una sola fuga entre tiendas invalida el MVP (es un invariante de seguridad). Es el fallo más caro e irreversible en reputación. | B2 (u2-auth / TenantContext): pruebas negativas cross-tenant en verde. |
| 2 | **R1 — no sobreventa bajo concurrencia** | Vender más de lo que hay rompe la confianza del comercio y es difícil de reconciliar. Concurrencia = difícil de arreglar tarde. | B4 (u4-inventory): prueba de N reservas concurrentes sobre stock M. |
| 3 | **R2 — consistencia orden↔pago / idempotencia** | Órdenes en estado incoherente o pagos duplicados corrompen datos de negocio. | B5 (u5-orders) + B6 (u6-payments, pago manual): idempotencia de eventos, estados terminales sin retroceso. |

> Los tres se prueban **desde el walking skeleton** con pruebas automatizadas; **R1/R2/R3 en verde + aprobación del owner** son la compuerta de salida obligatoria. No se avanza solo porque el flujo visual funcione.

## Rationale por Bolt (secuencia)

- **B1 u1-tenants:** raíz del DAG; sin tenant activable no hay nada. Reduce el riesgo de base (no hay dónde aislar si no hay tenant).
- **B2 u2-auth:** ataca **R3** lo antes posible tras tener un tenant; el aislamiento es transversal y debe estar firme antes de que otras unidades manejen datos.
- **B3 u3-catalog:** necesario para tener un SKU/precio que reservar y comprar; dependencia directa de inventario y órdenes.
- **B4 u4-inventory:** ataca **R1**; depende del catálogo (SKU). La reserva es el corazón de la no-sobreventa.
- **B5 u5-orders:** ataca **R2** (lado orden); depende de catálogo e inventario; coordina la confirmación de reserva antes de `paid`.
- **B6 u6-payments (manual):** cierra **R2** end-to-end con pago manual (sin pasarela); permite una venta real completa y valida idempotencia.
- **Hito skeleton:** compuerta R1/R2/R3 verde + aprobación.
- **B7–B14:** profundización y resto del MVP por orden de dependencia; la **pasarela (B11)** se deja después porque su dependencia externa (proveedor/credenciales/tarifas) no debe bloquear el corte mínimo, y es "lo primero que pasaría a Should si hay recorte".

## Desviaciones del orden topológico

- **Ninguna desviación dura.** La secuencia de Bolts respeta el DAG de construcción (`u2→u1`, `u3→u1,u2`, `u4→u3`, `u5→u3,u4`, `u6→u5`, etc.).
- Las "profundizaciones" (B8–B11) de unidades cuya primera pasada fue mínima **no** violan el DAG: son pasadas posteriores sobre unidades ya presentes. El checkpoint puede intercalarlas, siempre unit-major y en serie.
- El render público mínimo de u8 dentro del hito del skeleton respeta que `u8` depende de `u1/u3/u4` (ya presentes al cerrar B1/B3/B4).

## Sources

- [team-practices] walking-skeleton-first; el riesgo tiene prioridad sobre el valor visible; R1/R2/R3 como compuerta.
- [unit-of-work-dependency] DAG de construcción (restringe el orden).
- [requirements] R1 (NFR2.1), R2 (NFR2.2), R3 (NFR1.1).
- Q1, Q2, Q6 de `delivery-planning-questions.md`. Heurística: Cockburn (walking skeleton) + risk-first.

## Assumptions & Open Questions

- [assumption] El rationale no altera la topología aprobada; el motor construye por el DAG.
- [assumption] La pasarela (B11) se pospone sin bloquear el skeleton; el MVP valida el recorrido con pago manual.
