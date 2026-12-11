# Diseño de confiabilidad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants`.
> Traduce NFR2.3–2.7, NFR5.9–5.10 (nfr-requirements) en patrones de resiliencia. Patrones, no código.

## 1. Reserva atómica de subdominio (Q1=A · BR3.2 · unicidad bajo concurrencia)

- **Ítem de unicidad dedicado**: un registro cuya clave canónica es el subdominio normalizado.
- **Escritura condicional** `attribute_not_exists` sobre esa clave: solo crea si el subdominio no existe.
- **Escritura transaccional** (`TransactWriteItems`) que agrupa el ítem `Store` y el ítem de unicidad: ambos tienen éxito o ninguno (no quedan tiendas sin reserva ni reservas huérfanas).
- Ante colisión (condición falla) → generar candidato con sufijo y reintentar de forma controlada (BR3.3); si se agotan los reintentos → error de negocio controlado, sin tienda incompleta.
- Compatible con la idempotencia del registro: una repetición de la misma solicitud se distingue de un intento de crear una tienda distinta (ver §2).

## 2. Registro coordinado tienda↔identidad (Q2=A · BR8.2 · fallo parcial)

- **Saga / orquestación simple en el borde**, con **clave de idempotencia estable** del proceso de registro.
- Flujo: (1) la coordinación fija la clave de idempotencia; (2) `createStore` en u1 (crea Store `pending_activation` + reserva subdominio, asocia la clave al resultado); (3) crear identidad en u2 asociada al `storeId`; (4) confirmación cuando ambos terminan.
- **Fallo parcial**: si (3) falla, la Store queda en `pending_activation` (estado seguro, no publicable). El reintento con la **misma clave** recupera el resultado de `createStore` (no duplica tienda ni subdominio) y continúa el paso pendiente.
- **Timeout ambiguo** (una escritura pudo completarse): antes de repetir, se consulta el resultado asociado a la clave.
- La misma clave de idempotencia **no** se reutiliza para solicitudes con contenido incompatible.
- **Sin 2PC** entre unidades. Función coordinadora sencilla primero; **Step Functions** solo si el diseño técnico demuestra que su orquestación/recuperación/seguimiento justifica costo y complejidad.

## 3. Política de reintentos y clasificación de errores (Q5=A)

- **Reintentos del SDK de AWS** (backoff exponencial + jitter, intentos acotados) solo para **errores transitorios** (throttling, 5xx de servicio); **no** una segunda capa indiscriminada de reintentos.
- **Clasificación explícita de errores**:
  - Transitorio de infraestructura → reintento acotado (SDK).
  - Colisión de subdominio → conflicto de negocio: generar otro candidato, no repetir la misma solicitud indefinidamente.
  - Validación / autorización → **no** se reintenta automáticamente.
  - Conflicto de estado (transición inválida) → se resuelve por la regla de negocio.
  - Timeout / resultado ambiguo → consultar por clave de idempotencia antes de repetir una escritura.
- **Idempotencia** garantizada en `createStore` y en la reserva de subdominio.
- **Errores tipados de dominio** + **envelope de error uniforme**: informan fallos de negocio y de infraestructura sin revelar detalles internos sensibles; fail-fast para no recuperables, dejando el estado consistente.

## 4. Sin circuit breaker/bulkheads en el MVP (Q5=A)

- u1 **no** depende de servicios externos inestables; su única dependencia es DynamoDB (gestionado). No se incorporan circuit breaker ni bulkheads dedicados.
- Se revisa si aparecen nuevas dependencias o fallos en cascada que lo justifiquen.

## 5. Disponibilidad y durabilidad (NFR5.9–5.10)

- **Sin SLA numérico** en dev; se apoya en la disponibilidad gestionada de Lambda/DynamoDB/API Gateway (multi-AZ en la región).
- **Durabilidad**: la nativa de DynamoDB (replicación multi-AZ).
- **Sin** multi-región ni DR formal en el MVP. SLO/RTO/RPO/estrategia de backup-restauración se definen **antes de producción** (la disponibilidad gestionada no exime de backups ni pruebas de restauración).

## Sources

- [reliability-requirements] NFR2.3–2.7, NFR5.9–5.10.
- [rules] BR3.2, BR3.3 (reserva de subdominio), BR8.2 (fallo parcial), BR1.x (estados).
- [team Code Style] errores tipados, envelope uniforme, idempotencia en consumidores.
- Q1, Q2, Q5 de `nfr-design-questions.md`.

## Assumptions & Open Questions

- [assumption] El detalle de TransactWriteItems/claves es de data-modelling.
- [assumption] SLO/RTO/RPO/backup antes de producción.
