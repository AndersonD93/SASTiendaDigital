# Especificación funcional — u1-tenants (TenantComponent)

> Fase: Construction / Functional Design (Bolt 1). Unidad: `u1-tenants`.
> Este archivo es la **fuente de verdad de los flujos de caso de uso y las máquinas de estado**. El diagrama ER y el resumen de reglas son **vistas derivadas** (la fuente de verdad del modelo es `entities.md`; la de las reglas es `rules.md`).
> Agnóstico de tecnología; sin código, SQL ni servicios AWS concretos.

## 1. Alcance y responsabilidad

`u1-tenants` es la unidad base del DAG. Posee `Store`, `Subscription` y `TaxConfig`. Expone por contrato: estado de activación (C1 → u2-auth), datos de tienda y configuración tributaria resuelta (C2 → u3-catalog; C9 → u8-storefront vía agregación pública), coordinación administrativa (C8 → u7-admin) y la superficie del super-admin (C15: crear/activar/suspender/reactivar). No crea identidades (u2-auth) ni resuelve autenticación; confía en el contexto de autorización resuelto en el límite (ADR-008).

Historias que implementa: US1.1 (creación de la tienda), US1.2, US1.3, US1.4, y las partes que le competen de US3.2 (validar `active`), US5.2 (exponer TaxConfig resuelta), US7.1 (config tributaria), US7.2 (operaciones globales).

## 2. Máquinas de estado (fuente de verdad)

### 2.1 Activación del tenant — `Store.activationState`

Estados: `pending_activation` (inicial), `active`, `suspended`.

```mermaid
stateDiagram-v2
  [*] --> pending_activation: createStore (registro)
  pending_activation --> active: activate (super_admin)
  active --> suspended: suspend (super_admin)
  suspended --> active: reactivate (super_admin)
```

Transiciones permitidas (BR1.3): `pending_activation→active`, `active→suspended`, `suspended→active`. Cualquier otra (p. ej. `pending_activation→suspended`) es inválida → 409. Toda transición es operación del super-admin (BR1.2) y se audita (BR6.1). Reactivar conserva `publicationState` (BR1.5).

### 2.2 Publicación de la tienda — `Store.publicationState`

Estados: `unpublished` (inicial), `published`. Independiente de la activación.

```mermaid
stateDiagram-v2
  [*] --> unpublished: createStore
  unpublished --> published: publish (owner_admin, requiere active + requisitos de contenido)
  published --> unpublished: unpublish (owner_admin)
```

`published` solo es alcanzable con `activationState=active` (BR2.2). La verificación de contenido mínimo (≥1 categoría, ≥1 producto con stock, config tributaria aplicable) la compone u7-admin por contrato antes de solicitar la publicación (BR2.3). Una tienda `suspended` no opera públicamente aunque conserve `published` (BR2.4).

## 3. Flujos de caso de uso

### 3.1 Registro y creación de la tienda (US1.1 — parte u1)

1. La capa de coordinación recibe la solicitud de registro con datos de la tienda (name, currency, contact, branding opcional).
2. u1 valida los datos de dominio (BR7.1).
3. u1 deriva el slug del `name` (BR3.1) y realiza la **reserva atómica** del subdominio (BR3.2); ante colisión, genera candidato con sufijo y reintenta hasta N veces (BR3.3). Si se agotan, devuelve error controlado.
4. u1 crea la `Store` con `activationState=pending_activation` y `publicationState=unpublished` (BR1.1, BR8.1), y crea su `Subscription` asociada. Los valores iniciales `plan=free`, `paymentStatus=current` son la **asunción de diseño OQ-SUB-1 (pendiente de confirmación)**: Code Generation no debe fijarlos por defecto sin señal explícita; si OQ-SUB-1 no se confirma, la creación inicial de `Subscription` y sus valores quedan pendientes de esa decisión.
5. u1 devuelve `storeId` y el `subdomain` asignado a la coordinación.
6. u2-auth crea la identidad Owner/Admin asociada a ese `storeId` (fuera de u1).
7. La coordinación confirma el registro cuando ambos pasos terminan. **Fallo parcial** (BR8.2): si falla el paso 6, la Store queda en `pending_activation` sin publicar; el registro es reintentable idempotentemente, sin duplicar tienda/subdominio/identidad.

### 3.2 Configuración básica de la tienda (US1.2)

1. El Owner/Admin autenticado envía la configuración (name, logo, brandColors, currency, contact).
2. u1 valida en el límite el rol `owner_admin` y el `tenantId` del contexto (BR6.3).
3. u1 valida los campos (BR7.1). Para `currency`: u1 **no** consulta a u5-orders (no hay contrato u1→u5; el grafo es acíclico con Tenant como raíz). La capa de coordinación resuelve "la tienda tiene órdenes" consultando a u5-orders por su contrato y entrega a u1 ese hecho ya resuelto (p. ej. una bandera `hasOrders` en la solicitud `updateStore`); si indica que hay órdenes, u1 rechaza el cambio de moneda (BR7.2); si no hay señal, u1 adopta el valor seguro y bloquea el cambio.
4. Persiste y actualiza `updatedAt`. Los datos quedan visibles para el storefront (vía C9) cuando la tienda esté publicada.

### 3.3 Activación por el super-admin (US1.4)

1. El super-admin invoca `activate(storeId)` (C15 → `/v1/platform/stores/{storeId}/activate`).
2. u1 valida en el límite que el contexto sea `super_admin` (BR1.2, BR6.3).
3. u1 verifica que la transición `pending_activation→active` sea válida (BR1.3).
4. u1 cambia a `active`, persiste `activatedAt` (punto de observación del criterio <15 min, NFR9.1) y habilita la operación (BR1.4).
5. u1 registra el evento de auditoría (BR6.1): super-admin, acción `activate`, storeId, timestamp, `pending_activation→active`, resultado.

### 3.4 Suspensión y reactivación (US7.2)

- `suspend(storeId)`: valida super_admin (BR1.2), transición `active→suspended` (BR1.3), audita (BR6.1). El storefront deja de operar la tienda (BR2.4).
- `reactivate(storeId)`: valida super_admin, transición `suspended→active` (BR1.3), conserva `publicationState` (BR1.5), audita (BR6.1).

### 3.5 Publicación (US3.2 — parte u1)

1. El Owner/Admin solicita publicar; u7-admin compone la verificación de contenido mínimo (BR2.3) consultando u3-catalog (≥1 categoría, ≥1 producto) y u4-inventory (stock), y la precondición tributaria (BR4.4).
2. Si falta algo, la coordinación informa qué falta y no solicita la publicación (AC3.2.2).
3. Si todo se cumple, se pide a u1 el cambio a `published`; u1 valida `active` (BR2.2) y transiciona.

### 3.6 Registro de suscripción (US1.3)

1. El super-admin registra/actualiza `plan` (∈ {free, basic, pro}, BR5.4) y `paymentStatus` (∈ {current, overdue}).
2. u1 valida super_admin (BR5.1). `overdue` no suspende automáticamente (BR5.3).
3. La suscripción es visible solo al super-admin (BR5.2). Se audita el cambio (BR6.1).

### 3.7 Resolución de la configuración tributaria (US5.2/US7.1 — parte u1, contrato C2)

1. Un consumidor autorizado (u5-orders en el checkout, u3-catalog) solicita la TaxConfig aplicable a un producto.
2. u1 resuelve en cascada: producto → categoría (BR4.1); exención explícita → 0% (BR4.2).
3. Si no hay regla aplicable (BR4.3): error de configuración; u1 señala que la línea no tiene regla tributaria (bloquea publicación/checkout, BR4.4), sin inventar tasa.
4. u1 expone la **regla aplicable ya resuelta**; u5-orders la congela en el snapshot inmutable de la orden (no la recalcula retroactivamente).

## 4. Comportamiento de error (envelope uniforme)

Todas las operaciones usan el envelope de error uniforme del equipo (`error.code`, `error.message`, `details[]`, `requestId`, `correlationId`) y el mapeo de códigos: 400 (validación de sintaxis), 401/403 (auth/permisos), 404 (no encontrada), 409 (conflicto de estado: transición inválida, moneda bloqueada, colisión de subdominio agotada), 422 (regla de negocio: plan inválido, falta config tributaria). La entrada se valida en el límite (boundary validation); `tenantId` siempre del contexto, nunca del cuerpo.

## 5. Vista derivada — Diagrama entidad-relación

> Derivado de `entities.md` (fuente de verdad del modelo).

```mermaid
erDiagram
  STORE ||--|| SUBSCRIPTION : tiene
  STORE ||--o{ TAXCONFIG : define
  STORE {
    string storeId PK
    string subdomain UK
    string name
    string currency
    enum activationState
    enum publicationState
  }
  SUBSCRIPTION {
    string storeId PK
    enum plan
    enum paymentStatus
  }
  TAXCONFIG {
    string taxConfigId PK
    string storeId FK
    enum scope
    string scopeRef
    decimal ratePercent
    boolean isExempt
  }
```

> `TaxConfig.scopeRef` referencia por id a `Product`/`Category` (propiedad de u3-catalog); relación por contrato, sin acoplamiento de almacenamiento.

## 6. Vista derivada — Resumen de reglas

> Derivado de `rules.md` (fuente de verdad de las reglas). Agrupación: BR1 activación · BR2 publicación · BR3 subdominio · BR4 tributario · BR5 suscripción · BR6 auditoría/autorización · BR7 config básica · BR8 registro coordinado. Ver `rules.md` para el enunciado completo de cada una.

- **Activación (BR1.x)**: estado inicial `pending_activation`; solo super-admin transiciona; transiciones válidas acotadas; activar arranca cronómetro; reactivar conserva publicación.
- **Publicación (BR2.x)**: acción explícita; solo si `active`; requisitos de contenido compuestos por u7-admin; suspendida no opera aunque siga `published`.
- **Subdominio (BR3.x)**: autogenerado, reserva atómica, colisión con sufijo+reintento, inmutable.
- **Tributario (BR4.x)**: cascada producto→categoría sin acumular; exención explícita → 0%; sin tasa implícita; falta de regla bloquea publicación/checkout; unicidad por objetivo.
- **Suscripción (BR5.x)**: solo super-admin; visible solo al super-admin; `overdue` no suspende; `plan` del catálogo fijo.
- **Auditoría/autorización (BR6.x)**: auditar toda operación global; sin secretos/PII; autorización resuelta en el límite (ADR-008).
- **Config básica (BR7.x)**: validaciones en backend; moneda inmutable con órdenes.
- **Registro (BR8.x)**: u1 crea Store no identidades; fallo parcial + idempotencia.

## 7. Open Questions

- **OQ-SUB-1** — Momento exacto de creación de `Subscription` y asignación inicial de `plan`/`paymentStatus`. **Asunción de diseño (a confirmar):** la `Subscription` se crea junto con la `Store` en el registro, con `plan=free` y `paymentStatus=current`. No se introduce un tercer estado de `paymentStatus` sin aprobación.
- **OQ-US-1** — Consulta de orden del comprador invitado: no afecta a u1-tenants.
