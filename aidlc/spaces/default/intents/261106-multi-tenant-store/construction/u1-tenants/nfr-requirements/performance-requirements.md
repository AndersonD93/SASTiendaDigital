# Requisitos de rendimiento — u1-tenants (TenantComponent)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants`.
> Deriva de NFR5 (inception) y resuelve OQ1 para esta unidad. IDs `NFRx.y` que heredan de su NFR de inception.
> Metas de **MVP en dev**, no SLA contractuales; afinables en NFR Design y antes de producción.

## Requisitos

| ID | Requisito | Target | Medición |
|---|---|---|---|
| NFR5.1 | Latencia de operaciones de **lectura** (getTenantActivationStatus C1, getStore/getTaxConfig C2, lectura pública C9) | **p95 < 300 ms**, **p99 < 600 ms** | Medido en la ejecución del backend (duración de la función), separando la latencia total percibida por el cliente. |
| NFR5.2 | Latencia de operaciones de **escritura** (createStore, updateStore, activate, suspend, reactivate, registrar plan/estado de pago) | **p95 < 600 ms**, **p99 < 1000 ms** | Igual que NFR5.1; incluye el costo del arranque en frío **amortizado**, no por petición. |
| NFR5.3 | Reporte de **arranque en frío vs. caliente** | Las mediciones diferencian ejecuciones con cold start de las warm; los cold starts NO se ocultan, se reportan como dimensión adicional. | Métrica/dimensión separada en la telemetría. |
| NFR5.4 | Significancia estadística de los percentiles | Los percentiles se calculan sobre una carga representativa con volumen suficiente de solicitudes. | Pruebas de carga representativa (herramienta en diseño). |
| NFR5.5 | Procedimiento ante desviación | Si las mediciones se desvían de las metas, se analizan primero causas e impacto económico **antes** de introducir optimizaciones o capacidad provisionada. | Política de respuesta; prioriza el equilibrio rendimiento/costo/confiabilidad bajo el techo de 10 USD/mes en dev. |

## Notas

- Estas metas son objetivos iniciales del MVP; su cumplimiento se verifica con pruebas de carga representativas y se ajustan en NFR Design/antes de producción (OQ1).
- u1-tenants no es una ruta de alto tráfico; el objetivo es correctitud y estabilidad con latencia razonable, no mínima latencia a cualquier costo.

## Sources

- [functional-spec] Las operaciones cuyos targets de latencia se fijan aquí (lecturas C1/C2/C9: getTenantActivationStatus, getStore, getTaxConfig; escrituras: createStore, updateStore, activate, suspend, reactivate) están definidas en `functional-spec.md` de u1-tenants (§3 flujos de caso de uso y §2 máquinas de estado).
- [rules] Las reglas que estas operaciones ejecutan (BR1.x activación, BR3.x subdominio, BR4.x tributario) condicionan el costo de cada operación.
- [requirements] NFR5.1 (estabilidad/correctitud; umbrales diferidos a esta etapa), OQ1.
- [team-practices] techo de 10 USD/mes en dev; pago-por-uso.
- Q3 de `nfr-requirements-questions.md`.

## Assumptions & Open Questions

- [assumption] Los umbrales son metas de MVP en dev, afinables en NFR Design y antes de producción.
- [OQ1] Umbrales de NFR5 definidos inicialmente aquí; se validan y ajustan en NFR Design.
