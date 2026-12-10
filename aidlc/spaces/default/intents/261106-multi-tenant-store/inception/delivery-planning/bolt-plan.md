# Plan de Bolts — Plataforma de tienda virtual multi-negocio

> Fase: Inception / Delivery Planning. Fecha: 2026-11-12. Un **Bolt** es una pasada de construcción sobre una unidad de trabajo que termina en algo que corre, con su Definición de Hecho (DoD) y una hipótesis de confianza (lo que su entrega demuestra). Esta etapa fija el **rationale económico** de la secuencia; el motor construye según el DAG de unidades y la elección de iteración (unit-major, serial). Reordenar este archivo no cambia la unidad que el motor construye primero.
> Entradas upstream: `requirements.md`, `stories.md`, `mockups.md`, `components.md`, `unit-of-work.md`, `unit-of-work-dependency.md`, `unit-of-work-story-map.md`, `contract-summary.md`, `team-practices.md`.
>
> Heurística de secuencia: **walking-skeleton-first + riesgo-primero** (R3 aislamiento → R1 no sobreventa → R2 consistencia orden↔pago), respetando el DAG. Ritmo **unit-major en serie** (un Bolt en vuelo). El **walking skeleton** es un hito vertical integrado (no un Bolt ni una unidad aparte): la primera pasada de cada unidad implementa el mínimo para el corte end-to-end; sus pruebas R1/R2/R3 en verde + aprobación del owner son su compuerta de salida.

## Resumen de la secuencia

| # | Bolt | Unidad | Walking skeleton (mín.) | Mob |
|---|---|---|---|---|
| 1 | B1 | u1-tenants | 🟢 sí (crear/activar tienda) | aidlc-developer-agent |
| 2 | B2 | u2-auth | 🟢 sí (identidad + TenantContext/R3) | aidlc-developer-agent |
| 3 | B3 | u3-catalog | 🟢 sí (producto mínimo) | aidlc-developer-agent |
| 4 | B4 | u4-inventory | 🟢 sí (reserva/liberación/R1) | aidlc-developer-agent |
| 5 | B5 | u5-orders | 🟢 sí (checkout + estados/R2) | aidlc-developer-agent |
| 6 | B6 | u6-payments | 🟢 sí (pago manual + idempotencia/R2) | aidlc-developer-agent |
| — | **Hito: walking skeleton verificado** | u1–u6 (+u8 mín.) | **compuerta R1/R2/R3 en verde + aprobación owner** | — |
| 7 | B7 | u8-storefront | parcial (render público mínimo en el skeleton) | aidlc-developer-agent |
| 8 | B8 | u3-catalog (profundización) | — | aidlc-developer-agent |
| 9 | B9 | u4-inventory (profundización) | — | aidlc-developer-agent |
| 10 | B10 | u5-orders (profundización) | — | aidlc-developer-agent |
| 11 | B11 | u6-payments (pasarela + webhook) | — | aidlc-developer-agent |
| 12 | B12 | u7-admin | — | aidlc-developer-agent |
| 13 | B13 | u8-storefront (completar) | — | aidlc-developer-agent |
| 14 | B14 | u9-frontend | — | aidlc-developer-agent |

> El motor construye por el DAG de `unit-of-work-dependency.md`; esta tabla es el orden económico recomendado. Las "profundizaciones" (B8–B11) completan las capacidades de las unidades cuya primera pasada fue mínima para el skeleton; pueden intercalarse con el orden del DAG según el checkpoint, siempre unit-major y en serie.

## Bolts del walking skeleton (corte integrado mínimo)

### B1 — u1-tenants (mínimo) 🟢
- **Unidad:** u1-tenants.
- **Alcance mínimo:** crear tienda al registrarse; estado de activación del tenant; activación por super-admin. Lo mínimo para que exista un tenant activable (US1.1, US1.4).
- **DoD:** una tienda se crea y el super-admin la activa; el estado de activación es legible por contrato (C1); pruebas de la transición de activación en verde.
- **Hipótesis de confianza:** el modelo de tenant y su activación sostienen el resto del flujo; el `tenantId` existe como raíz del aislamiento.
- **Demo esperada:** registrar un comercio → activarlo → queda operable.

### B2 — u2-auth (mínimo) 🟢
- **Unidad:** u2-auth.
- **Alcance mínimo:** identidad Owner/Admin creada al registrarse; resolución y validación de `tenant_id` en el límite (**TenantContext**); pruebas negativas de aislamiento (R3).
- **DoD:** un usuario del tenant A no puede leer/escribir recursos del tenant B por ninguna ruta; ninguna consulta omite el filtro de `tenant_id`; **pruebas negativas de R3 en verde**.
- **Hipótesis de confianza:** el aislamiento multi-tenant (R3) se sostiene en un único punto transversal — el riesgo más grave queda ejercitado temprano.
- **Demo esperada:** intento cross-tenant denegado sistemáticamente (prueba negativa).

### B3 — u3-catalog (mínimo) 🟢
- **Unidad:** u3-catalog.
- **Alcance mínimo:** crear un producto con stock inicial y categoría; publicarlo. Lo mínimo para tener algo que comprar (US3.1 parcial).
- **DoD:** un producto con SKU y precio queda disponible para el checkout; legible por contrato (C5).
- **Hipótesis de confianza:** el catálogo provee el SKU/precio que inventario y órdenes necesitan.
- **Demo esperada:** alta de un producto con stock.

### B4 — u4-inventory (mínimo) 🟢
- **Unidad:** u4-inventory.
- **Alcance mínimo:** reserva de stock al crear la orden; liberación por vencimiento explícita (sin TTL); idempotencia de crear/confirmar/liberar (R1).
- **DoD:** ante N reservas concurrentes sobre stock M (N>M), exactamente M tienen éxito sin stock negativo; una reserva vencida se libera una sola vez; **pruebas de concurrencia R1 en verde**.
- **Hipótesis de confianza:** no hay sobreventa bajo concurrencia — el segundo riesgo crítico queda ejercitado.
- **Demo esperada:** prueba de concurrencia que demuestra exactamente M reservas exitosas.

### B5 — u5-orders (mínimo) 🟢
- **Unidad:** u5-orders.
- **Alcance mínimo:** carrito, checkout que crea la orden en `pending_payment` con reserva y snapshot; máquina de estados de la orden; confirmación de reserva (C6) antes de `paid`; consumo idempotente del evento de pago (R2).
- **DoD:** la orden transiciona correctamente (`pending_payment`→`paid` solo con pago aprobado **y** reserva confirmada; `expired` por vencimiento); eventos duplicados/tardíos idempotentes; estados terminales no retroceden; **pruebas de consistencia R2 (lado orden) en verde**.
- **Hipótesis de confianza:** la consistencia orden↔pago se sostiene; la orden nunca queda en estado incoherente.
- **Demo esperada:** checkout → orden `pending_payment` con stock reservado y snapshot.

### B6 — u6-payments (mínimo, pago manual) 🟢
- **Unidad:** u6-payments.
- **Alcance mínimo:** pago manual por transferencia con comprobante; aprobación/rechazo por Owner/Admin o staff de órdenes; publicación del resultado consolidado como evento (C11); idempotencia (R2). **La pasarela NO entra aquí** (va en B11).
- **DoD:** un comprobante aprobado lleva el pago a `approved` y, vía evento, la orden a `paid` (con reserva confirmada); un rechazo deja la orden en `pending_payment`; reenvío del mismo evento = un solo efecto; **pruebas de idempotencia R2 (pago manual) en verde**.
- **Hipótesis de confianza:** el flujo de pago manual end-to-end es consistente e idempotente — se puede completar una venta real sin pasarela.
- **Demo esperada:** subir comprobante → aprobar → orden `paid`; reenvío del evento no duplica el efecto.

### Hito: walking skeleton verificado 🟢
- **Composición:** B1–B6 (+ el render público mínimo de u8 para cerrar el recorrido del comprador).
- **Compuerta de salida (obligatoria):** pruebas **R1 (u4), R2 (u5+u6), R3 (u2)** end-to-end **en verde** + **aprobación del owner**. No se avanza solo porque el flujo visual funcione.
- **Demo end-to-end:** crear tienda → activar → cargar producto con stock → publicar → comprar con reserva → pagar por transferencia → aprobar → orden `paid`.
- **Comando de verificación:** diferido (greenfield); el checkpoint del skeleton pedirá el comando real cuando exista la suite ejecutable.

## Bolts posteriores (profundización y resto del MVP)

### B7 — u8-storefront (presentación pública)
- **DoD:** tienda pública por subdominio con catálogo, detalle, carrito y checkout usables; plantilla predeterminada funcional. **Hipótesis:** el comprador completa el recorrido público real.

### B8 — u3-catalog (profundización)
- **DoD:** variantes/SKU completos, categorías, imágenes, precedencia tributaria producto-sobre-categoría. **Hipótesis:** el catálogo soporta el cálculo tributario correcto.

### B9 — u4-inventory (profundización)
- **DoD:** movimientos auditables completos; barrido/reclamo de vencimiento robustecido. **Hipótesis:** el inventario es auditable y consistente en operación sostenida.

### B10 — u5-orders (profundización)
- **DoD:** descuento opcional, totales completos, snapshot ampliado (moneda, impuestos, descuento). **Hipótesis:** el cálculo de la orden es correcto y su historia es inmutable.

### B11 — u6-payments (pasarela + webhook)
- **DoD:** pago por pasarela (checkout alojado/tokenización), webhook firmado e idempotente, historial de intentos y estado consolidado; fallo definitivo vs. desconocido por timeout. **Hipótesis:** la pasarela integra sin romper la consistencia orden↔pago. **Dependencia externa:** selección de pasarela + credenciales + tarifas (ver `external-dependency-map.md`); si se retrasa, este Bolt se pospone y el MVP opera con pago manual.

### B12 — u7-admin (paneles)
- **DoD:** paneles de comercio y super-admin por rol; cola de revisión de comprobantes; operaciones globales del super-admin auditadas. **Hipótesis:** el comercio opera su tienda y el super-admin la plataforma.

### B13 — u8-storefront (completar)
- **DoD:** personalización (tokens de marca), estados completos, accesibilidad AA en público/checkout. **Hipótesis:** la tienda pública es presentable y accesible.

### B14 — u9-frontend (UI administrativa)
- **DoD:** interfaces administrativas (comercio + super-admin) sobre los contratos publicados. **Hipótesis:** la administración es usable end-to-end.

## Sources

- [unit-of-work] / [unit-of-work-dependency] 9 unidades y DAG; [unit-of-work-story-map] historias→unidad.
- [stories] historias 🟢 del walking skeleton; [contract-summary] C1/C5/C6/C11 (reserva, evento de pago).
- [team-practices] walking-skeleton-first, unit-major, el riesgo tiene prioridad sobre el valor visible.
- Q1–Q8 de `delivery-planning-questions.md`.

## Assumptions & Open Questions

- [assumption] La secuencia es el rationale económico; el motor construye por el DAG + iteración unit-major serial.
- [assumption] El walking skeleton es un hito integrado (no Bolt/unidad aparte); primera pasada de cada unidad al mínimo.
- [assumption] El comando de verificación se difiere (greenfield); se fija en el primer checkpoint.
- OQ-US-1 — consulta de orden del invitado: abierta; el MVP usa consulta solo autenticada.
