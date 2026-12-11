# Componentes lógicos — u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants`.
> Inventario de componentes lógicos: fronteras de servicio, dominios de fallo, blast radius. Puente a Infrastructure Design (que fija el mapeo a recursos AWS concretos). Patrones, no recursos.
> Deriva de Q7=A.

## 1. Inventario de componentes lógicos

u1-tenants se organiza en **tres grupos de operaciones cohesivos** (no una mega-Lambda ni una Lambda por endpoint), más un **núcleo de dominio compartido**.

| Componente lógico | Responsabilidad | Operaciones | Autorización | Dominio de fallo |
|---|---|---|---|---|
| **LC1 — Gestión de tienda** | Operaciones del Owner sobre su tienda | createStore (vía coordinación), updateStore, publish/unpublish (la parte que compete a u1) | `owner_admin` del propio tenant | Acotado: un fallo aquí no afecta las lecturas por contrato ni las operaciones del super-admin |
| **LC2 — Operaciones globales del super-admin** | Ciclo de vida global y suscripción | activate, suspend, reactivate; registrar/actualizar plan y paymentStatus | `super_admin` (cross-tenant, auditado) | Acotado: aislado de LC1/LC3; cada operación auditada |
| **LC3 — Lecturas por contrato** | Proyecciones de lectura para consumidores | C1 (activation-status → u2-auth), C2 (store + tax-config → u3-catalog), C9 (proyección pública → u8-storefront) | según contrato (servicio interno autenticado; C9 público por subdominio) | Acotado: ruta de lectura separada de las escrituras; un fallo de escritura no degrada las lecturas |
| **Núcleo de dominio (compartido)** | Entidades, reglas, validadores, autorización, observabilidad | — (biblioteca interna del módulo) | — | Compartido por LC1/LC2/LC3; cambios aquí afectan a los tres (cohesión alta intencional) |

## 2. Proyección pública (C9) — límite de exposición

**C9 solo expone información pública autorizada** de la tienda (datos necesarios para el storefront y el estado operativo derivado). **Nunca** expone: datos de `Subscription` (plan/paymentStatus), información administrativa, ni PII que no corresponda al storefront. El indicador `operational = (activationState=active AND publicationState=published)` se expone para que el consumidor decida si opera la tienda; `activationState` para el aviso coherente cuando está suspendida.

## 3. Dominios de fallo y blast radius

- Los tres grupos son **dominios de fallo acotados**: un fallo o despliegue defectuoso en LC1 (escrituras del owner) no tumba las lecturas por contrato (LC3) de las que dependen u2/u3/u8, ni las operaciones del super-admin (LC2).
- El **núcleo de dominio compartido** es el punto de acoplamiento intencional (entidades, reglas, validadores): su blast radius abarca los tres grupos, por eso concentra las pruebas de dominio (incl. ramas críticas).
- **Recurso compartido**: el almacén de datos de u1 (DynamoDB) es compartido por los tres grupos; el aislamiento entre grupos es lógico (prefijos de clave por entidad), no físico. El modelo físico es de data-modelling.

## 4. Puente a Infrastructure Design

- La separación lógica en tres grupos **no obliga** a tres recursos AWS independientes de inmediato. El **número final de Lambdas**, sus **permisos IAM** (mínimo privilegio por grupo), empaquetado y configuración se determinan en Infrastructure Design, equilibrando aislamiento de fallos, costo y simplicidad operativa.
- Mínimo privilegio sugerido por grupo: LC3 (lecturas) solo requiere permiso de lectura sobre los datos de u1; LC1/LC2 requieren lectura+escritura; LC2 además escribe auditoría. Detalle en Infrastructure Design.

## 5. Diagrama de componentes lógicos

```mermaid
flowchart TD
  subgraph u1[u1-tenants]
    LC1[LC1 Gestion de tienda<br/>owner_admin]
    LC2[LC2 Operaciones globales<br/>super_admin auditado]
    LC3[LC3 Lecturas por contrato<br/>C1 C2 C9]
    CORE[Nucleo de dominio compartido<br/>entidades reglas validadores autz observabilidad]
  end
  LC1 --> CORE
  LC2 --> CORE
  LC3 --> CORE
  CORE --> DB[(DynamoDB u1)]
  LC2 --> AUD[(Auditoria append-only)]
  LC3 -. C1 .-> U2[u2-auth]
  LC3 -. C2 .-> U3[u3-catalog]
  LC3 -. C9 .-> U8[u8-storefront]
```

## Sources

- [functional-spec] operaciones y contratos de u1 (C1/C2/C9, createStore, activate/suspend/reactivate).
- [security-design] autorización por grupo, auditoría separada, límite de C9.
- [contract-summary] C1, C2, C9, C15.
- Q7 de `nfr-design-questions.md`.

## Assumptions & Open Questions

- [assumption] El número final de Lambdas, IAM, empaquetado y el modelo físico de datos se concretan en Infrastructure Design / data-modelling.
- [assumption] El aislamiento entre grupos es lógico (prefijos de clave), no físico.
