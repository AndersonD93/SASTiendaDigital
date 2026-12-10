<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs. Add observations at the review step, not by editing here directly.

## Interpretations
- 2026-11-12 — 17 contratos: 10 inter-unidad REST (aristas del DAG), 3 eventos AsyncAPI (resultado de pago, notificaciones), 4 externos (storefront público, admin autenticada, webhook entrante firmado, saliente a pasarela). El proveedor posee su spec; versionado /v1 + schemaVersion.
- 2026-11-12 — Webhook documenta esquema externo del proveedor y evento interno normalizado por separado; superficies externas agregan contratos de dominio sin duplicar propiedad.

## Deviations
- 2026-11-12 — Request Changes del humano (7 ajustes, IDs C1–C17 preservados): C11 (+rejected; intento vs consolidado; paid solo con aprobado + reserva confirmada; aprobación tardía no reabre terminal), C6 (idempotencia explícita create/confirm/release; excepción operativa si la reserva venció al aprobar, sin reembolso), C15 (registra decisión del staff, no garantiza paid; motivo obligatorio en reject; orden se actualiza por C11), C17 (fallo definitivo vs desconocido por timeout; no auto-failed; idempotencia de sesión), C14 (sin acceso de invitado; solo autenticado y dueño; OQ-US-1 abierta), C12/C13 (idempotencia de notificación por resultado de negocio además de eventId), y expansión de bloques OpenAPI mínimos C1–C5/C8–C10. Sin unidades/contratos nuevos; propiedad de entidades intacta.

## Tradeoffs
- 2026-11-12 — Specs a nivel de contrato (no exhaustivos) para no anticipar esquemas de datos (→ Functional Design) ni umbrales numéricos (→ NFR Design).

## Open questions
- 2026-11-12 — OQ-US-1: acceso seguro del invitado a GET /v1/orders/{orderId} sin enumeración — abierto, se cierra en Functional Design.
- 2026-11-12 — Proveedor de pasarela y su mecanismo de firma/tarifas — verificar con fuentes oficiales en diseño.
- 2026-11-12 — Umbrales de timeout/reintentos por frontera → NFR Design.
