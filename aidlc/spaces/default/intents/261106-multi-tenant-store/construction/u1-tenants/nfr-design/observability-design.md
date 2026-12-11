# Diseño de observabilidad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants`.
> Traduce NFR6.2–6.11, NFR1.10, NFR9.2 (nfr-requirements) en patrones. Patrones, no código.

## 1. Correlación de solicitudes (Q6=A)

- Cada solicitud lleva un `correlationId`: se **conserva** si llega uno válido (según reglas de validación) o se **genera** en el límite de entrada.
- Se **propaga** al handler, los logs operativos y las operaciones posteriores del mismo flujo; en u1 la cadena es corta (handler → DynamoDB), pero se prepara para EventBridge/Step Functions en otras unidades.
- El `correlationId` es para trazar, **no** es dato de autorización.

## 2. Logs operativos (NFR6.2–6.3)

- **JSON estructurado** en fronteras de operación (inicio/éxito/fallo) con: `correlationId`, `tenantId` (identificador técnico, no PII), tipo de operación, resultado (éxito/error/denegación), timestamp, código de error cuando aplique.
- **Nunca** PII, credenciales, tokens, secretos ni información tributaria sensible.
- Log en fronteras, no dentro de bucles.

## 3. Métricas (NFR6.4–6.8)

Vía mecanismo compatible con CloudWatch (EMF o métricas personalizadas, a concretar en Infrastructure Design):
- Latencia por operación (**p50/p95/p99**), diferenciando cold vs. warm.
- Conteo de operaciones por tipo y resultado.
- Tasa de error **4xx/5xx**.
- **Denegaciones** por autorización y aislamiento.
- Conteo de operaciones de creación, activación, suspensión y reactivación.

**Cardinalidad controlada**: las dimensiones de métrica son de baja cardinalidad (`unit`, `operation`, `result`). **`correlationId` y `tenantId` NO se usan como dimensiones métricas** (evita explosión de cardinalidad/costo); viven en los logs estructurados para diagnóstico.

## 4. Alarmas (NFR6.9–6.11)

- Incremento anómalo de errores **5xx**.
- Fallos persistentes de operaciones críticas (ciclo de vida de tienda).
- Patrones anómalos de intentos **cross-tenant / denegaciones 403** (señal de seguridad).
- Los **umbrales y ventanas** de evaluación se fijan en Infrastructure Design, evitando alertar por eventos aislados legítimos.

## 5. SLI/SLO (Q6=A · NFR5)

- **SLI de disponibilidad**: proporción de solicitudes válidas que finalizan correctamente, **excluyendo** errores por entradas inválidas o denegaciones legítimas (4xx de cliente).
- **SLI de latencia**: proporción de operaciones que cumplen los objetivos de latencia de NFR Requirements (p95).
- Los SLI se **miden durante el MVP** para conocer el comportamiento; los **SLO numéricos formales** se fijan **antes de producción**, con ventana de medición y volumen representativos. No hay SLA en dev.

## 6. Auditoría del super-admin (NFR1.10)

- Flujo **separado** del log operativo: **append-only**, acceso restringido, protección frente a modificación no autorizada (retención/protección adicional en Infrastructure Design).
- Cada registro: actor, acción, `storeId`, timestamp, resultado, cambio de estado cuando aplique.
- **Sin** PII innecesaria, contraseñas, tokens ni secretos.

## 7. Punto de observación transversal (NFR9.2)

- u1 registra y expone `activatedAt` de forma fiable como punto de inicio de la medición transversal "<15 min hasta publicar" (NFR9.1); u1 no es responsable individual del tiempo total end-to-end.

## Sources

- [observability-requirements] NFR6.2–6.11, NFR1.10, NFR9.2.
- [team-practices] logging estructurado + correlationId; sin PII/secretos.
- Q6 de `nfr-design-questions.md`.

## Assumptions & Open Questions

- [assumption] Mecanismo concreto de métricas (EMF vs. custom), umbrales/ventanas de alarma y almacenamiento de auditoría se concretan en Infrastructure Design.
- [assumption] SLO numéricos formales antes de producción.
