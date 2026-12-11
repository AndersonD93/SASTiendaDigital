# Requisitos de observabilidad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants`.
> Deriva de NFR6 (observabilidad), NFR1.2 (auditoría), NFR9 (activatedAt como punto de observación).

## Logs operativos (NFR6)

| ID | Requisito |
|---|---|
| NFR6.2 | Emitir **logs estructurados JSON** en las fronteras de operación (inicio/éxito/fallo) con: `correlationId`; `tenantId` (identificador técnico, no dato personal); tipo de operación; resultado (éxito/error/denegación); timestamp; código de error cuando aplique. |
| NFR6.3 | **Nunca** registrar PII, credenciales, tokens, secretos ni información tributaria sensible en los logs (NFR3.3). |

## Métricas (NFR6)

| ID | Requisito |
|---|---|
| NFR6.4 | Contador de **operaciones por tipo y resultado** (éxito/error). |
| NFR6.5 | **Latencia p50/p95/p99** por operación (diferenciando cold vs. warm, ver NFR5.3). |
| NFR6.6 | **Tasa de error 4xx/5xx**. |
| NFR6.7 | Contador de operaciones de **creación, activación, suspensión y reactivación**. |
| NFR6.8 | Contador de **solicitudes denegadas** por autorización o aislamiento (403). |

## Alarmas (NFR6)

| ID | Requisito |
|---|---|
| NFR6.9 | Alarma ante **incremento anómalo de errores 5xx**. |
| NFR6.10 | Alarma ante **fallos persistentes de operaciones críticas** (ciclo de vida de tienda). |
| NFR6.11 | Alarma ante **patrones anómalos de intentos cross-tenant / denegaciones 403** (señal de seguridad para detectar abuso). |
| — | Los **umbrales y ventanas de evaluación** de las alarmas se fijan en Infrastructure Design, evitando alertar por eventos aislados legítimos. |

## Auditoría (NFR1.2)

| ID | Requisito |
|---|---|
| NFR1.10 | Mantener los **eventos de auditoría** de las operaciones del super-admin **separados** del log operativo (BR6.1). La auditoría permite reconstruir quién ejecutó una operación, sobre qué tienda, cuándo y qué cambio realizó (valor anterior→nuevo, resultado). Sin secretos/PII (BR6.2). |

## Punto de observación transversal (NFR9)

| ID | Requisito |
|---|---|
| NFR9.2 | u1-tenants registra y expone de forma fiable el `activatedAt` (instante de activación), como **punto de inicio** de la medición transversal del criterio "<15 min hasta publicar" (NFR9.1). u1 no es responsable individual del tiempo total end-to-end. |

## Sources

- [requirements] NFR6.1 (logs JSON + correlationId; métricas y alarmas básicas), NFR1.2 (auditoría), NFR9.1 (activación <15 min).
- [rules] BR6.1 (auditoría de operaciones globales), BR6.2 (sin secretos/PII), BR1.4 (activatedAt).
- [team-practices] logging estructurado, correlationId, sin PII/secretos.
- Q7, Q8 de `nfr-requirements-questions.md`.

## Assumptions & Open Questions

- [assumption] Umbrales y ventanas de alarma se concretan en Infrastructure Design.
- [assumption] La métrica end-to-end <15 min es transversal (u1+u3+u4+u8), validada en el skeleton / NFR Design.
