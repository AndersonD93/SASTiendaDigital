# Diseño de escalabilidad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants`.
> Traduce NFR5.6–5.8, NFR7.2–7.3 (nfr-requirements) en patrones. Patrones, no código.

## 1. Escalado serverless gestionado (Q escalabilidad · NFR7.2)

- **Lambda on-demand**: escala horizontalmente por concurrencia gestionada por AWS; sin concurrencia reservada/provisionada en dev (evita costo fijo). Cada invocación es **stateless** (sin estado en memoria entre peticiones que afecte correctitud), lo que habilita el escalado sin coordinación.
- **DynamoDB on-demand**: capacidad de lectura/escritura elástica por demanda, sin provisioning.

## 2. Diseño stateless y sin estado compartido

- u1 no mantiene estado de sesión en la Lambda; todo el estado persistente vive en DynamoDB. Esto hace que N instancias concurrentes de la misma función sean equivalentes e intercambiables.
- Los invariantes de concurrencia (unicidad de subdominio) **no** dependen del escalado del runtime: se garantizan con escritura condicional/transaccional en el almacén (ver reliability), que es el único punto de serialización necesario.

## 3. Umbrales y crecimiento (NFR5.6–5.8)

- Hipótesis de dimensionamiento: ~10–50 req/s agregadas de lectura (no demanda confirmada). u1 no es ruta de alto tráfico (gestión esporádica; lecturas de estado frecuentes pero baratas).
- **Preparación para crecer sin rediseño**: el patrón stateless + on-demand escala sin tocar reglas de dominio ni contratos. Si el crecimiento lo exige, los puntos de ajuste identificados son: caché de lecturas (ver performance), y revisión del modo de capacidad DynamoDB (on-demand → provisioned con auto-scaling) — ambos sin cambiar el diseño lógico.
- **La escalabilidad gestionada no garantiza los invariantes de negocio**: la unicidad de subdominio y el aislamiento multi-tenant se verifican con pruebas específicas, no se asumen del escalado.

## 4. Control de costo (NFR7.3)

- Cualquier cambio que introduzca costo fijo (concurrencia provisionada, capacidad provisionada, caché dedicada) se evalúa contra el techo de **10 USD/mes en dev** antes de adoptarse.

## Sources

- [scalability-requirements] NFR5.6–5.8, NFR7.2–7.3.
- [performance-design] punto de extensión de caché.
- [reliability-design] serialización por escritura condicional (unicidad).
- Q escalabilidad de `nfr-design-questions.md` (derivado de Q1/Q3).

## Assumptions & Open Questions

- [assumption] Modo de capacidad DynamoDB (on-demand en dev) y su ajuste futuro se concretan en Infrastructure Design.
- [assumption] 10–50 req/s es hipótesis, no demanda confirmada.
