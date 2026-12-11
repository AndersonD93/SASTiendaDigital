## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-12
**Iteration:** 1
**Verdict Dictated:** no

Revisión adversarial del Functional Design de la unidad `u1-tenants` (TenantComponent) sobre los artefactos corregidos: `entities.md`, `rules.md`, `functional-spec.md` y `traceability.json`, contrastados con los contratos compartidos de inception (C1, C2, C8, C9, C15), ADR-008 y la tabla de contratos del DAG.

### Verificación del Major corregido (BR7.2 — moneda inmutable)

Confirmado que el Major está resuelto. La tabla de contratos de `contract-summary.md` no declara ninguna arista `u1-tenants → u5-orders`: u1 solo provee C1 (→u2), C2 (→u3), C8 (→u7) y C9 (→u8). BR7.2 (en `rules.md`) y el flujo §3.2 (en `functional-spec.md`) afirman explícitamente que u1 **no** consulta a u5-orders y que la capa de coordinación resuelve el hecho "la tienda tiene órdenes" (vía el contrato de u5-orders) y se lo entrega a u1 como señal ya resuelta (`hasOrders`). El valor seguro ante señal ausente (tratar como "tiene órdenes" y bloquear el cambio de moneda) evita corromper el snapshot. No se reintroduce dependencia alguna y el grafo síncrono permanece acíclico con Tenant como raíz, coherente con ADR-008. **Resolved.**

### Verificación de las demás correcciones

- **BR2.4 (indicador operativo vía C2/C9):** `activationState` aparece en el resumen de respuesta de C2 (`getStore`), y u1, como propietario de C2/C9, expone además el indicador derivado `operational = (activationState=active AND publicationState=published)`. El consumidor público aplica la regla sin llamar de vuelta a u1. Consistente e implementable. **Resolved.**
- **BR1.4 (`activatedAt`):** añadido a `Store` en `entities.md` como punto de observación del criterio <15 min (NFR9.1), con el umbral diferido a NFR Design; el flujo §3.3 lo persiste al activar. **Resolved.**
- **§3.1.4 / OQ-SUB-1:** los valores iniciales `plan=free` y `paymentStatus=current` quedan etiquetados como asunción de diseño pendiente de confirmación (§3.1 paso 4 y §7), con la instrucción explícita de que Code Generation no los fije sin señal. **Resolved.**
- **Extensión de `Store` en `entities.md` (publicationState/updatedAt/activatedAt):** intencional y justificada (Q2=A); coherente con las máquinas de estado de §2. **Resolved.**

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | aidlc/spaces/default/intents/261106-multi-tenant-store/construction/u1-tenants/functional-design/entities.md > Store.entity_constraints (restricción de `currency`) | La restricción de `currency` dice "la verificación de 'tiene órdenes' se compone con u5-orders por contrato", redacción más laxa que BR7.2, que precisa que u1 NO consulta a u5 y que es la capa de coordinación quien lo resuelve. No es contradicción, pero deja margen a leer un acceso directo de u1 a u5. | Alinear la frase de la restricción con BR7.2: indicar que la señal "tiene órdenes" la resuelve y entrega la capa de coordinación (no u1), para no inducir un acoplamiento u1→u5 en implementación. | New |
| R-02 | Minor | aidlc/spaces/default/intents/261106-multi-tenant-store/construction/u1-tenants/functional-design/entities.md > Subscription (`plan` default: free, `paymentStatus` default: current) | El YAML de `Subscription` fija `default: free` y `default: current`, mientras §3.1.4 y §7 tratan esos mismos valores como asunción OQ-SUB-1 pendiente de confirmación que Code Generation no debe fijar por defecto. Hay tensión aparente entre el `default:` del modelo y la condición de OQ-SUB-1. | Anotar en los atributos `plan`/`paymentStatus` que el `default:` queda sujeto a OQ-SUB-1 (o referenciar OQ-SUB-1), para que Construction no lea el `default:` como señal explícita de asignación inicial. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| (no se declararon herramientas de validación para esta etapa) | n/a | La verificación se realizó por inspección cruzada de artefactos y contratos compartidos (C1/C2/C8/C9/C15, tabla de contratos del DAG, ADR-008). |

### Summary

El Major (dependencia no declarada u1→u5 en BR7.2) está resuelto: u1 no consulta a u5-orders, la coordinación aporta `hasOrders` con valor seguro por defecto y el DAG sigue acíclico; las cuatro correcciones restantes están aplicadas y el diseño es implementable y consistente. Solo quedan dos observaciones Minor de redacción/anotación en `entities.md`, no bloqueantes. Veredicto READY.
