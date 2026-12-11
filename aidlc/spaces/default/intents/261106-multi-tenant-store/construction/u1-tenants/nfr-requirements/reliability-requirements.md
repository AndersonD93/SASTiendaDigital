# Requisitos de confiabilidad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants`.
> Deriva de NFR2 (consistencia) y NFR5 (estabilidad). Sin SLA numérico estricto en dev/MVP.

## Requisitos

| ID | Requisito | Target / comportamiento |
|---|---|---|
| NFR2.3 | **Idempotencia** en la creación de tienda y en la reserva de subdominio | Un reintento del registro no crea tiendas, subdominios ni identidades duplicados (BR3.2, BR3.3, BR8.2). |
| NFR2.4 | **Consistencia de los cambios de estado** de la tienda | Las transiciones de activación/publicación siguen la máquina de estados (BR1.x, BR2.x); un estado no alcanzable no se produce. |
| NFR2.5 | **Manejo controlado de fallos de dependencias** | Fallos temporales de dependencias (p. ej. almacén de datos) se manejan sin dejar estados corruptos; errores tipados de dominio vs. fatales (team Code Style). |
| NFR2.6 | **Protección frente a registros duplicados y fallos parciales** | Fallo parcial del registro (tienda creada, identidad no): la tienda queda en `pending_activation`, sin publicar; recuperación/limpieza a cargo de la coordinación (BR8.2). |
| NFR5.9 | **Disponibilidad** (dev/MVP) | Sin SLA numérico estricto en dev; se apoya en la disponibilidad gestionada de los servicios serverless (Lambda/DynamoDB/API Gateway multi-AZ en la región). |
| NFR5.10 | **Durabilidad de datos** | La nativa de DynamoDB (replicación multi-AZ); sin multi-región ni DR formal en el MVP. |
| NFR2.7 | **Trazabilidad y recuperación** de operaciones críticas | Operaciones críticas (ciclo de vida de tienda, reserva de subdominio) quedan trazadas; recuperación controlada ante operaciones incompletas. |

## Límites explícitos del MVP

- **No** se implementa estrategia multi-región ni plan formal de Disaster Recovery en el MVP.
- La disponibilidad gestionada de AWS **no** sustituye respaldos, políticas de recuperación ni pruebas de restauración; estos se definen antes de producción.
- **SLO de producción, RTO/RPO y estrategia de backup/restauración** se definen antes de la salida a producción, considerando costo y criticidad (NFR Design / pre-producción).

## Sources

- [requirements] NFR2.2 (consistencia), NFR5.1 (estabilidad).
- [rules] BR3.2, BR3.3 (reserva atómica/idempotente de subdominio), BR8.2 (fallo parcial e idempotencia), BR1.x/BR2.x (máquinas de estado).
- Q9 de `nfr-requirements-questions.md`.

## Assumptions & Open Questions

- [assumption] Sin SLA/SLO numérico en dev; se formaliza antes de producción.
- [assumption] La disponibilidad gestionada no exime de backups/pruebas de restauración (a definir pre-producción).
