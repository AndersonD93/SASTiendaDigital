# Modelo de entidades — u1-tenants (TenantComponent)

> Fase: Construction / Functional Design (Bolt 1). Unidad: `u1-tenants` (service, M).
> El bloque YAML es la **fuente de verdad**; el resumen en prosa se deriva de él.
> Nivel: modelo lógico (entidades, atributos, tipos lógicos, relaciones, restricciones). El modelo físico (claves DynamoDB, índices, single-table vs. multi-table) NO se decide aquí; se cierra en data-modelling / Infrastructure Design.
> Entradas: `components.md` (propiedad de entidades), `stories.md` (US1.x), `contract-summary.md` (C1, C2, C8, C9, C15), respuestas de `functional-design-questions.md`.

## Fuente de verdad (source-of-truth)

```yaml
entities:
  - name: Store
    description: >
      Tienda (tenant) de un comercio. Es la raíz de agregado de la unidad. Mantiene la identidad
      pública (subdominio), la configuración general y de marca, el estado de activación y el de
      publicación. El subdominio es inmutable tras la creación y único a nivel de plataforma.
    identifier: storeId
    attributes:
      - { name: storeId, type: string (uuid), required: true, unique: true, description: "Identificador estable de la tienda; generado al crear." }
      - { name: subdomain, type: string, required: true, unique: true, description: "Subdominio de plataforma, único global, generado automáticamente (slug del nombre). Inmutable tras la creación.", constraints: "minúsculas; alfanumérico y guiones; longitud 3..63; no palabras reservadas; patrón ^[a-z0-9]([a-z0-9-]*[a-z0-9])?$" }
      - { name: name, type: string, required: true, description: "Nombre comercial de la tienda.", min: 1, max: 120 }
      - { name: logoRef, type: string (object-store-ref), required: false, description: "Referencia (clave/URL) al logo en el object-store; nunca el binario." }
      - { name: brandColors, type: object, required: false, description: "Tokens de marca (p. ej. primary, accent) en formato de color válido (hex #RRGGBB)." }
      - { name: currency, type: string (ISO-4217), required: true, description: "Moneda de la tienda; de un conjunto soportado (COP prioritario en el piloto).", allowed_values: "conjunto soportado ISO-4217 (COP, ...)" }
      - { name: contact, type: object, required: true, description: "Datos de contacto de la tienda (p. ej. email, phone) con formato validado." }
      - { name: activationState, type: enum, required: true, default: pending_activation, allowed_values: [pending_activation, active, suspended], description: "Estado de activación del tenant, controlado por el super-admin (salvo el inicial)." }
      - { name: publicationState, type: enum, required: true, default: unpublished, allowed_values: [unpublished, published], description: "Estado de publicación de la tienda, acción explícita del Owner/Admin; independiente de activationState." }
      - { name: activatedAt, type: timestamp (ISO-8601 UTC), required: false, description: "Instante de la primera activación (pending_activation->active); punto de observación del criterio de publicación <15 min (NFR9.1). Nulo mientras la tienda no se haya activado." }
      - { name: createdAt, type: timestamp (ISO-8601 UTC), required: true, description: "Marca de creación." }
      - { name: updatedAt, type: timestamp (ISO-8601 UTC), required: true, description: "Última actualización." }
    entity_constraints:
      - "subdomain es único a nivel de plataforma (invariante global) e inmutable tras la creación."
      - "currency no puede cambiar una vez la tienda tiene al menos una orden registrada (preserva el snapshot de orden). u1 NO consulta a u5-orders: la capa de coordinación resuelve el hecho 'hasOrders' por el contrato de u5 y se lo pasa a u1; si la señal falta, u1 bloquea el cambio por seguridad (ver BR7.2)."
      - "publicationState=published solo es alcanzable si activationState=active."
      - "una tienda suspendida (activationState=suspended) no opera públicamente aunque conserve publicationState=published."
    relationships:
      - { with: Subscription, cardinality: "1..1", direction: "Store 1—1 Subscription", description: "Cada Store tiene exactamente una Subscription (misma clave storeId)." }
      - { with: TaxConfig, cardinality: "1..N", direction: "Store 1—N TaxConfig", description: "Una Store tiene 0..N configuraciones tributarias (de producto o categoría)." }

  - name: Subscription
    description: >
      Suscripción manual de la tienda, gestionada exclusivamente por el super-admin. Sin cobro
      recurrente automático en el MVP. Visible solo para el super-admin.
    identifier: storeId
    attributes:
      - { name: storeId, type: string (uuid), required: true, unique: true, description: "Clave; coincide con la Store (relación 1—1)." }
      - { name: plan, type: enum, required: true, allowed_values: [free, basic, pro], description: "Plan de la tienda (catálogo corto fijo). Valor inicial propuesto 'free' sujeto a OQ-SUB-1 (pendiente de confirmación); no fijar por defecto sin señal explícita." }
      - { name: paymentStatus, type: enum, required: true, allowed_values: [current, overdue], description: "Estado de pago informativo registrado por el super-admin; no dispara suspensión automática. Valor inicial propuesto 'current' sujeto a OQ-SUB-1 (pendiente de confirmación)." }
      - { name: updatedAt, type: timestamp (ISO-8601 UTC), required: true, description: "Última actualización por el super-admin." }
    entity_constraints:
      - "plan y paymentStatus solo los registra/actualiza el super_admin."
      - "paymentStatus=overdue es informativo; no modifica activationState automáticamente."
      - "visible solo para el super-admin; no se expone en storefront ni en interfaces públicas."
    relationships:
      - { with: Store, cardinality: "1..1", direction: "Subscription 1—1 Store", description: "Cada Subscription pertenece a una Store (por storeId)." }

  - name: TaxConfig
    description: >
      Configuración tributaria con alcance de producto o categoría. Rige el impuesto efectivo por
      línea con precedencia producto-sobre-categoría y sin acumulación. No hay tasa implícita por
      defecto: la ausencia de regla aplicable es un error de configuración. La exención es explícita.
    identifier: taxConfigId
    attributes:
      - { name: taxConfigId, type: string (uuid), required: true, unique: true, description: "Identificador de la configuración tributaria." }
      - { name: storeId, type: string (uuid), required: true, description: "Tienda a la que pertenece (aislamiento por tenant)." }
      - { name: scope, type: enum, required: true, allowed_values: [product, category], description: "Nivel de aplicación de esta configuración." }
      - { name: scopeRef, type: string (uuid), required: true, description: "Id del Product (si scope=product) o de la Category (si scope=category) a la que aplica. Entidades propiedad de u3-catalog; referencia por id, sin acoplamiento de almacenamiento." }
      - { name: ratePercent, type: decimal, required: true, description: "Tasa porcentual (0..100). Ignorada a efectos de cálculo cuando isExempt=true (tasa efectiva 0).", min: 0, max: 100 }
      - { name: isExempt, type: boolean, required: true, default: false, description: "Exención explícita; cuando true la tasa efectiva es 0%." }
      - { name: createdAt, type: timestamp (ISO-8601 UTC), required: true, description: "Marca de creación." }
      - { name: updatedAt, type: timestamp (ISO-8601 UTC), required: true, description: "Última actualización." }
    entity_constraints:
      - "a lo sumo una TaxConfig por (storeId, scope, scopeRef): no se duplican reglas para el mismo objetivo."
      - "ratePercent en el rango [0,100]; si isExempt=true, la tasa efectiva de cálculo es 0 independientemente de ratePercent."
      - "la configuración sensible (tributaria) solo la ve/edita el Owner/Admin (no el staff de catálogo/inventario ni el de órdenes)."
    relationships:
      - { with: Store, cardinality: "N..1", direction: "TaxConfig N—1 Store", description: "Cada TaxConfig pertenece a una Store." }
      - { with: "Product/Category (u3-catalog)", cardinality: "1..1", direction: "TaxConfig —> Product|Category (por scopeRef)", description: "Referencia por id a una entidad propiedad de u3-catalog; no se posee ni se almacena aquí." }
```

## Resumen del modelo (derivado)

`u1-tenants` posee tres entidades:

- **Store** — raíz del agregado. Identidad pública por `subdomain` (único global, inmutable, autogenerado). Dos máquinas de estado independientes: **activación** (`pending_activation → active ↔ suspended`, controlada por el super-admin) y **publicación** (`unpublished ↔ published`, acción del Owner/Admin, solo alcanzable si `active`). Configuración de marca y `currency` (inmutable una vez hay órdenes).
- **Subscription** — relación 1—1 con Store (misma `storeId`). Gestión **manual** del super-admin: `plan` (`free`/`basic`/`pro`) y `paymentStatus` (`current`/`overdue`). Visible solo al super-admin; `overdue` no suspende automáticamente.
- **TaxConfig** — 0..N por Store, con `scope` `product`|`category` y `scopeRef` al id de la entidad de u3-catalog. Precedencia producto-sobre-categoría, sin acumulación, exención explícita (`isExempt`). No hay tasa implícita por defecto.

Las operaciones globales del super-admin (crear/activar/suspender/reactivar, registrar plan/estado de pago) se auditan como preocupación transversal (identidad, acción, `storeId`, timestamp, valor anterior→nuevo, resultado); **no** se modela una entidad de auditoría propia de u1.
