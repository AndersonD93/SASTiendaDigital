# Requisitos de seguridad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Requirements (Bolt 1). Unidad: `u1-tenants`.
> Deriva de NFR1 (aislamiento multi-tenant), NFR3 (protección de datos, Ley 1581), NFR4 (PCI reducido) y los mandatos de proyecto (cifrado, mínimo privilegio, sin PII/secretos en logs).
> Artefacto bajo revisión adversarial del architecture-reviewer.

## Autorización y aislamiento multi-tenant (NFR1)

| ID | Requisito | Verificación |
|---|---|---|
| NFR1.3 | Toda operación valida en el límite el **contexto de autorización** resuelto por u2-auth: identidad, rol y `tenantId`. u1 confía en ese contexto (ADR-008), no re-implementa autenticación. | Revisión de diseño; pruebas de autorización por operación. |
| NFR1.4 | **Autorización por rol**: operaciones administrativas sobre una tienda limitadas al `owner_admin` de ese tenant; operaciones globales (crear, activar, suspender, reactivar, administrar suscripción) reservadas al `super_admin`. | Pruebas de rol (positivas y negativas). |
| NFR1.5 | El `tenantId` se obtiene **del contexto confiable**, nunca de un valor del cuerpo de la solicitud (R3). | Revisión de código; pruebas con `tenantId` falsificado en el cuerpo → ignorado. |
| NFR1.6 | Operaciones cross-tenant **prohibidas**, salvo las operaciones globales del `super_admin`, que son explícitas y quedan **auditadas** (BR6.1). | Pruebas negativas + verificación de registro de auditoría. |
| NFR1.7 | **Pruebas negativas obligatorias** de aislamiento: un `owner_admin` del tenant A no puede consultar, modificar ni administrar información del tenant B por **ninguna** ruta. Forman parte de la Definición de Hecho de u1 y aportan a la prueba transversal R3 del walking skeleton (no sustituyen las de otras unidades). | Suite de pruebas negativas cross-tenant en verde. |
| NFR1.8 | **Mínimo privilegio IAM**: la Lambda de u1-tenants tiene permisos limitados a los recursos y operaciones que esta unidad necesita. | Revisión de política IAM (Terraform); escaneo de IaC en CI. |

> La otra mitad de NFR1.2 (trazabilidad/auditoría de operaciones sensibles) se detalla en **NFR1.10** en `observability-requirements.md` (auditoría de operaciones del super-admin, separada del log operativo). Aquí se cubre el mínimo privilegio IAM (NFR1.8); la auditoría vive en observabilidad.

## Protección de datos (NFR3, Ley 1581)

| ID | Requisito | Verificación |
|---|---|---|
| NFR3.4 | **Cifrado en reposo** (KMS/AES-256) de los datos de la tienda y **en tránsito** (TLS 1.2+). | Revisión de config de recursos (Terraform). |
| NFR3.5 | El `contact` del comercio y los datos del Owner/Admin se tratan como **datos personales** (Ley 1581) cuando corresponda: aviso de tratamiento en el flujo de registro, conforme a la política de tratamiento. | Revisión del flujo de registro; validación legal antes de operar. |
| NFR3.6 | **No** registrar datos personales, credenciales, secretos ni información tributaria sensible en los logs operativos. | Revisión de logging; pruebas que verifican ausencia de PII en logs. |
| NFR3.7 | **Minimización de datos**: almacenar solo los datos personales necesarios y limitar su acceso a quienes los requieren para su función. | Revisión de modelo y accesos. |
| NFR1.9 | La configuración sensible (tributaria) solo la consulta/edita el `owner_admin` (BR6.3). *(Es un control de autorización del grupo NFR1, situado aquí por su relación con los datos sensibles tributarios.)* | Pruebas de autorización sobre TaxConfig. |

## Seguridad de pagos (NFR4, PCI reducido)

| ID | Requisito | Verificación |
|---|---|---|
| NFR4.3 | u1-tenants **no** almacena ni procesa datos de tarjeta (PAN/CVV): el tratamiento de pagos/comprobantes es de u6-payments. PCI reducido N/A para esta unidad por diseño. | Revisión de alcance; ausencia de campos de tarjeta en el modelo de u1. |

## Nota de cumplimiento legal

Los textos de información al titular, finalidades, autorizaciones (cuando correspondan), conservación y demás obligaciones de la Ley 1581 deben **validarse con asesoría jurídica antes de la operación comercial**. El cumplimiento no se da por demostrado solo por incorporar un aviso en el formulario (A2).

## Sources

- [requirements] NFR1.1, NFR1.2, NFR3.1, NFR3.2, NFR3.3, NFR4.1, NFR4.2.
- [decisions] ADR-008 (autorización en el límite).
- [rules] BR6.1 (auditoría), BR6.3 (autorización en el límite), BR1.2 (solo super-admin transiciona).
- [project.md] mínimo privilegio IAM + auditoría; cifrado TLS/KMS; NEVER PII/secretos en logs; NEVER datos de tarjeta.
- Q5, Q6 de `nfr-requirements-questions.md`.

## Assumptions & Open Questions

- [assumption] La autorización la resuelve u2-auth; u1 la consume en el límite (ADR-008).
- [assumption] Los textos y políticas de protección de datos se validan legalmente antes de operar (A2).
- [assumption] El modelo físico de cifrado por recurso DynamoDB/S3 se concreta en Infrastructure Design.
