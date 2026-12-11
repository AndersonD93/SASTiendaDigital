# Diseño de seguridad — u1-tenants (TenantComponent)

> Fase: Construction / NFR Design (Bolt 1). Unidad: `u1-tenants`.
> Traduce los requisitos de seguridad (NFR1.x, NFR3.x, NFR4.x de nfr-requirements) en patrones de diseño. Artefacto bajo revisión adversarial.
> Patrones, no código. El mapeo a recursos AWS (authorizer, política IAM, CMK) se concreta en Infrastructure Design.

## 1. Autorización en el límite — defensa en profundidad (Q4=A · cubre NFR1.3–1.9)

Cuatro capas independientes, cada una **falla cerrado**:

1. **Autenticación (API Gateway)**: valida el token mediante un authorizer (Cognito u otro proveedor, a fijar en Infrastructure Design). Una petición sin token válido no llega al handler.
2. **Contexto confiable**: el mecanismo de autorización entrega identidad, `role` y `tenantId` ya resueltos. El contexto **no** se construye a partir de valores del cliente. (ADR-008: u1 confía en el contexto resuelto, no llama a u2 para autorizar.)
3. **Validación estructural (Pydantic)**: el handler valida en el límite que el contexto y el cuerpo tengan estructura, tipos y campos obligatorios esperados, convirtiéndolos a tipo de dominio una sola vez.
4. **Autorización por operación**: antes de invocar el caso de uso, el handler comprueba explícitamente el rol requerido (`owner_admin` para operaciones de su tienda; `super_admin` para operaciones globales). El caso de uso recibe un contexto ya validado y autorizado y preserva el alcance de tenant; no re-valida (boundary validation).

**Reglas invariantes:**
- El `tenantId` **nunca** se acepta como fuente de autoridad desde el cuerpo de la solicitud (se toma del contexto).
- Un `owner_admin` solo opera sobre su propio tenant.
- Las operaciones cross-tenant están reservadas al `super_admin`, son explícitas y quedan **auditadas**.
- Los casos de uso y repositorios conservan el alcance del tenant en todo acceso a datos; ninguna consulta omite el filtro de aislamiento.
- Los permisos de **invocación directa** de las Lambdas se restringen para que un consumidor no pueda eludir la capa de entrada.
- Pydantic **no** sustituye la autorización; el authorizer **no** sustituye el chequeo por operación.

## 2. Aislamiento multi-tenant (R3 · NFR1.1)

- El `tenantId` efectivo se resuelve una sola vez en el límite (contexto para rutas autenticadas; subdominio para la lectura pública C9) y se propaga al dominio; nunca se re-deriva de datos no verificados.
- Toda consulta/escritura de u1 está acotada por `tenantId`; el patrón de acceso a datos lo impone estructuralmente (p. ej. la clave incluye el tenant), de modo que "olvidar el filtro" no sea posible por construcción. El detalle de claves es de data-modelling.
- **Pruebas negativas obligatorias** (DoD de u1): un `owner_admin` del tenant A no puede leer/escribir recursos del tenant B por ninguna ruta → denegación sistemática. Aportan a R3 del walking skeleton.
- Las operaciones globales del `super_admin` son la única excepción, auditadas (ver §5).

## 3. Cifrado (Q8=A · NFR3.4, NFR4.2)

- **En reposo**: cifrado compatible con AWS KMS para los datos de u1 en DynamoDB y los objetos en S3 (`logoRef` si aplica). La elección **AWS-managed key vs. customer-managed key (CMK)** y la política de rotación se deciden en Infrastructure Design según costo/control/auditoría. **Sin CMK por-tenant en el MVP** (fuera de alcance aprobado).
- **En tránsito**: TLS 1.2+ en todos los límites de comunicación.
- **Mínimo privilegio** en el uso de claves KMS (solo las operaciones necesarias).
- **Separación de responsabilidades**: cifrado de datos vs. gestión de secretos. Los secretos que la unidad pudiera requerir van por referencia a **Secrets Manager/SSM**, nunca en claro. u1 **no** gestiona credenciales de pasarela (eso es u6-payments).

## 4. Protección de datos personales (NFR3.5–3.7, Ley 1581)

- El `contact` del comercio y los datos del Owner/Admin se tratan como datos personales: **aviso de tratamiento** en el flujo de registro, conforme a la política de tratamiento.
- **Minimización**: se almacena solo lo necesario; el acceso se limita a quien lo requiere por su función.
- **No** se registran datos personales, credenciales, secretos ni información tributaria sensible en los logs operativos.
- La configuración sensible (tributaria) solo la consulta/edita el `owner_admin`.
- **PCI reducido**: u1 no procesa ni almacena datos de tarjeta (N/A por diseño; verificado contra el modelo de entidades).
- **Nota legal**: los textos de información al titular, finalidades, autorizaciones, conservación y demás obligaciones de la Ley 1581 se validan con asesoría jurídica **antes de operar** (A2); el aviso en el formulario no demuestra cumplimiento por sí solo.

## 5. Auditoría de operaciones del super-admin (NFR1.2 / NFR1.10)

- Flujo de auditoría **separado** del log operativo, **append-only**, con acceso restringido y protección frente a modificaciones no autorizadas (el detalle de almacenamiento/retención se concreta en Infrastructure Design).
- Cada registro incluye: actor (super-admin), acción, `storeId`, timestamp, resultado y cambio de estado (valor anterior→nuevo) cuando aplique.
- **Sin** PII innecesaria, contraseñas, tokens ni secretos.

## 6. Diagrama de capas de autorización

```mermaid
flowchart LR
  C[Cliente] -->|token| GW[API Gateway + Authorizer]
  GW -->|contexto resuelto: identidad, role, tenantId| H[Handler u1]
  H -->|Pydantic: valida estructura| H2[Chequeo de rol por operacion]
  H2 -->|contexto validado y autorizado| UC[Caso de uso dominio]
  UC -->|acceso acotado por tenantId| DB[(DynamoDB u1)]
  H2 -. denegacion falla-cerrado .-> X[403/401 envelope uniforme]
```

## Sources

- [security-requirements] NFR1.3–1.10, NFR3.4–3.7, NFR4.3.
- [tech-stack-decisions] Python + Pydantic (validación en el límite), API Gateway.
- [functional-spec] operaciones y máquinas de estado de u1; [rules] BR6.1, BR6.3.
- [decisions] ADR-008 (autorización en el límite).
- Q4, Q8 de `nfr-design-questions.md`.

## Assumptions & Open Questions

- [assumption] El proveedor de identidad (Cognito u otro) y el detalle del authorizer se fijan en Infrastructure Design.
- [assumption] La elección AWS-managed vs. CMK y la rotación se deciden en Infrastructure Design; sin CMK por-tenant en MVP.
- [assumption] Textos y políticas Ley 1581 validados jurídicamente antes de operar (A2).
