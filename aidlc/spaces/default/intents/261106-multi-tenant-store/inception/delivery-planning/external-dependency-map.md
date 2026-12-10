# Mapa de dependencias externas — Plataforma de tienda virtual multi-negocio

> Fase: Inception / Delivery Planning. Fecha: 2026-11-12. Elementos fuera del control del equipo (APIs, datos, aprobaciones, ejecuciones) que podrían retrasar un **Bolt** (pasada de construcción sobre una unidad). Cada uno con dueño, tiempo estimado, Bolt que bloquea y plan si se retrasa.
> Entradas upstream: `bolt-plan.md`, `contract-summary.md`, `team-practices.md`, `requirements.md`.
>
> Nota: el proyecto es owner único + agente AI; no hay hand-offs de otros equipos. Las dependencias externas son pocas y acotadas.

## Dependencias externas

| # | Dependencia | Dueño | Tiempo estimado | Bolt(s) que bloquea | Plan si se retrasa |
|---|---|---|---|---|---|
| D1 | **Proveedor de pasarela de pago** (selección + credenciales del comercio + verificación de tarifas con fuentes oficiales) | owner | por definir (depende de la elección en diseño) | **B11** (u6-payments, parte de pasarela) — **NO** bloquea B6 (pago manual) ni el walking skeleton | Entregar el flujo de **pago manual** primero (B6); posponer B11 como alcance posterior. La pasarela es "lo primero que pasaría a Should si hay recorte". |
| D2 | **Asesoría contable/jurídica** (tarifas tributarias definitivas, tratamiento de descuentos, retención de comprobantes, Ley 1581) | owner | por definir | No bloquea construir; bloquea la **operación comercial** con reglas definitivas | Mantener parámetros **configurables** marcados "pendiente de validación"; no asumir que valores provisionales son reglas aprobadas. |
| D3 | **Ejecución de `terraform apply`** (despliegue de infraestructura dev) | owner | por sesión del owner | Checkpoints que requieran entorno dev desplegado | El agente **prepara y recomienda** (fmt/validate); el owner ejecuta `apply` previa revisión del plan. El agente no despliega ni asume que se hizo. Alarma de presupuesto (AWS Budgets, 10 USD/mes, alerta 80%) activa **antes** del primer despliegue. |

## Reglas de gestión

- Toda dependencia externa nueva se registra aquí con **dueño, impacto, Bolt afectado y alternativa de continuidad** antes de que bloquee trabajo.
- Ninguna dependencia externa bloquea el **walking skeleton**: su compuerta (R1/R2/R3) se valida con pago manual y sin infraestructura desplegada más allá de lo mínimo que el owner apruebe.
- Las credenciales (pasarela) nunca van al repositorio: Secrets Manager/SSM por referencia (regla de equipo).

## Sources

- [bolt-plan] B6 (pago manual) vs. B11 (pasarela); hito del skeleton.
- [team-practices] agente no ejecuta `apply`; `allowed_account_ids`; alarma de presupuesto antes del primer despliegue; verificar tarifas con fuentes oficiales.
- [requirements] A1 (tarifas sujetas a validación contable), A2 (retención con asesoría jurídica), OQ3 (proveedor de pasarela), C2 (apply del owner).
- Q5 de `delivery-planning-questions.md`.

## Assumptions & Open Questions

- [assumption] Sin hand-offs de otros equipos (owner único).
- [assumption] Los tiempos exactos de D1/D2 se concretan en diseño; aquí se fija el plan de continuidad.
