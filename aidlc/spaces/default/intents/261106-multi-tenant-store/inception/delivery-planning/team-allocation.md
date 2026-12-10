# Asignación de Bolts a mob — Plataforma de tienda virtual multi-negocio

> Fase: Inception / Delivery Planning. Fecha: 2026-11-12. Asignación de cada **Bolt** (una pasada de construcción sobre una unidad que termina en algo que corre) a su **mob** (el equipo que lo ejecuta). Este proyecto tiene un **único owner humano + un agente desarrollador AI**; no hay equipos múltiples, así que no aplica un Program Board.
> Entradas upstream: `team-formation` (team-assessment, mob-composition), `bolt-plan.md`, `team-practices.md`.

## Modelo de equipo

- **Owner (humano):** dueño del producto y del proyecto; decide en cada puerta/checkpoint, ejecuta `terraform apply`, aprueba el walking skeleton y los checkpoints de unidad.
- **Agente desarrollador (AI, `aidlc-developer-agent`):** ejecuta todos los Bolts (código + pruebas + IaC preparada), bajo revisión del owner.
- **Ritmo:** **unit-major en serie** — a lo sumo un Bolt en vuelo. No hay ejecución concurrente (sin swarm/stage-major).

> No se forma un mob multi-persona (team-formation fijó owner + agente). "Mob" aquí = owner + agente colaborando; el agente construye, el owner revisa y aprueba.

## Asignación

| Bolt | Unidad | Mob | Nota |
|---|---|---|---|
| B1 | u1-tenants | owner + aidlc-developer-agent | skeleton mín. |
| B2 | u2-auth | owner + aidlc-developer-agent | skeleton mín. (R3) |
| B3 | u3-catalog | owner + aidlc-developer-agent | skeleton mín. |
| B4 | u4-inventory | owner + aidlc-developer-agent | skeleton mín. (R1) |
| B5 | u5-orders | owner + aidlc-developer-agent | skeleton mín. (R2) |
| B6 | u6-payments | owner + aidlc-developer-agent | skeleton mín. (pago manual, R2) |
| B7 | u8-storefront | owner + aidlc-developer-agent | render público |
| B8 | u3-catalog | owner + aidlc-developer-agent | profundización |
| B9 | u4-inventory | owner + aidlc-developer-agent | profundización |
| B10 | u5-orders | owner + aidlc-developer-agent | profundización |
| B11 | u6-payments | owner + aidlc-developer-agent | pasarela + webhook (dep. externa) |
| B12 | u7-admin | owner + aidlc-developer-agent | paneles |
| B13 | u8-storefront | owner + aidlc-developer-agent | completar |
| B14 | u9-frontend | owner + aidlc-developer-agent | UI administrativa |

## Normas de colaboración y escalamiento

- El agente **prepara y recomienda**; el owner **revisa y aprueba** en cada checkpoint (modo gated).
- **Paradas obligatorias** ante cambios en autenticación, aislamiento multi-tenant, pagos, IAM, ante fallos de prueba, y antes de cualquier `terraform apply`.
- El owner ejecuta `terraform apply`/`destroy`; el agente solo `fmt`/`validate`.
- Escalamiento: cualquier bloqueo externo (pasarela, asesoría contable/jurídica) se registra en `external-dependency-map.md` con dueño (owner) y plan de continuidad.

## Sources

- [team-formation] owner + agente; sin equipos múltiples.
- [team-practices] unit-major, agente no despliega, paradas obligatorias.
- [bolt-plan] secuencia de Bolts.

## Assumptions & Open Questions

- [assumption] Al ser owner único + agente, no hay Program Board ni asignación multi-mob.
- [assumption] El modo gated puede cambiarse a autónomo más adelante por decisión del owner; hoy es gated.
