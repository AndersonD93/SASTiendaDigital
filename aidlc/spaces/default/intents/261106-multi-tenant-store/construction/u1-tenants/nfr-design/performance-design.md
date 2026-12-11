# Diseño de rendimiento — u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants`.
> Traduce NFR5.1–5.5 (nfr-requirements) en patrones de diseño. Patrones, no código.

## 1. Acceso a datos eficiente (Q3=A)

- Lecturas por **clave primaria** (acceso directo), recuperando **solo los atributos** que requiere cada contrato (proyección mínima): C1 (activation-status), C2 (store + tax-config), C9 (proyección pública). Evita escaneos y lecturas sobredimensionadas.
- Las respuestas de cada operación se limitan a la información que necesita su consumidor (menor payload → menor latencia y costo).

## 2. Sin caché dedicada en el MVP (Q3=A)

- **No** se introduce caché (ni en memoria de Lambda, ni Redis/ElastiCache, ni capa dedicada) en el MVP: DynamoDB on-demand con lectura por clave es de baja latencia y el perfil de carga es bajo (10–50 req/s).
- **Punto de extensión documentado**: si las mediciones de NFR5 muestran que las lecturas afectan latencia/costo, se añade caché en una iteración posterior.
- **Requisito de consistencia si se añade caché**: una caché del estado de activación **debe invalidarse o actualizarse inmediatamente** ante `activate`/`suspend`, para que una tienda suspendida no se siga tratando como activa por información desactualizada.

## 3. Presupuesto de latencia y perfil de arranque

- Metas (de performance-requirements): lecturas p95<300ms/p99<600ms; escrituras p95<600ms/p99<1000ms.
- **Arranque en frío**: se reporta como dimensión separada (no se oculta). Mitigaciones de bajo costo sin capacidad provisionada: paquete de despliegue pequeño, dependencias mínimas, inicialización perezosa de clientes AWS fuera del hot path cuando ayude. **Sin** concurrencia provisionada en el MVP (costo fijo); se reconsidera solo si las mediciones lo exigen (NFR5.5).
- **Reutilización de conexión/cliente**: el cliente del SDK de AWS se inicializa una vez por contenedor de ejecución y se reutiliza entre invocaciones calientes.

## 4. Operaciones y su costo

- Las lecturas (C1/C2/C9) son single-item get → el camino más rápido.
- Las escrituras de registro usan una **escritura transaccional** (Store + ítem de unicidad, ver reliability/security): costo mayor que un put simple pero acotado y poco frecuente (createStore no es ruta de alto tráfico).

## Sources

- [performance-requirements] NFR5.1–5.5.
- [functional-spec] operaciones C1/C2/C9 y escrituras de u1.
- [scalability-requirements] on-demand, baja concurrencia.
- Q3 de `nfr-design-questions.md`.

## Assumptions & Open Questions

- [assumption] Sin caché ni concurrencia provisionada en MVP; se revisa con mediciones (NFR5.5).
- [assumption] El detalle de claves/índices que habilita la lectura por clave es de data-modelling.
