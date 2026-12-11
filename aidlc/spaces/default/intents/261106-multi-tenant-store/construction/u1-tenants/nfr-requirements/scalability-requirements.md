# Requisitos de escalabilidad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants`.
> Deriva de NFR5/NFR7 (inception). Metas de MVP en dev; preparado para crecer sin rediseño.

## Requisitos

| ID | Requisito | Target | Nota |
|---|---|---|---|
| NFR5.6 | Carga objetivo de lecturas (hipótesis de dimensionamiento) | ~**10–50 req/s agregadas** para lecturas de estado/datos de tienda | Hipótesis de dimensionamiento, **no** demanda confirmada ni compromiso de disponibilidad; se valida con pruebas de carga y el comportamiento real del piloto. |
| NFR5.7 | Perfil de uso | Pocas tiendas (decenas); operaciones administrativas esporádicas; lecturas de estado frecuentes | Un comercio piloto en Colombia; u1 no es ruta de alto tráfico. |
| NFR7.2 | Modelo de capacidad en dev | **Lambda on-demand** (sin concurrencia reservada/provisionada) y **DynamoDB on-demand** (sin capacidad provisionada) | Evita costos fijos innecesarios; coherente con el techo de 10 USD/mes y pago-por-uso. |
| NFR5.8 | Preparación para crecimiento | El diseño escala sin rediseñar reglas de dominio ni contratos entre unidades | La escalabilidad gestionada de AWS NO sustituye pruebas de concurrencia ni garantiza por sí sola los invariantes de negocio (unicidad de subdominio, aislamiento multi-tenant). |
| NFR7.3 | Control de costo | Cualquier cambio que incremente el costo mensual se evalúa frente al límite de **10 USD/mes en dev** | Antes de adoptar capacidad provisionada u otros costos fijos. |

## Notas

- La reserva atómica de subdominio (invariante de unicidad bajo concurrencia) y el aislamiento multi-tenant se verifican con pruebas específicas; la escalabilidad del runtime no los garantiza por sí sola.
- Cualquier salto a capacidad provisionada se decide tras medir y evaluar impacto económico (ver NFR5.5 en performance).

## Sources

- [requirements] NFR5, NFR7.1 (serverless pago-por-uso, techo 10 USD/mes).
- [team-practices] pago-por-uso; presupuesto dev.
- Q4 de `nfr-requirements-questions.md`.

## Assumptions & Open Questions

- [assumption] 10–50 req/s es hipótesis de dimensionamiento, no demanda confirmada.
- [assumption] El modelo físico DynamoDB (on-demand vs provisioned a nivel de esquema) se cierra en Infrastructure Design (OQ2); aquí se fija el modo de capacidad objetivo (on-demand) para dev.
