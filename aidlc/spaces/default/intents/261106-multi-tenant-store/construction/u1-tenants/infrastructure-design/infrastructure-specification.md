# Especificación de infraestructura — u1-tenants (TenantComponent)

> Fase: Construction / Infrastructure Design (Bolt 1). Unidad: `u1-tenants` (service, M). Lead: AWS Platform Agent.
> Qué infraestructura se necesita y por qué (tabular). El IaC completo (módulos Terraform, políticas IAM detalladas) es de Code Generation. Región `us-east-1`; cuenta inicial **tienda-dev `547887911593`** (prd `790152345727` después). El agente nunca ejecuta `terraform apply`/`destroy`.

## Deployment

| Facet | Choice | Rationale |
|---|---|---|
| Compute model | **Serverless** — AWS Lambda (runtime **Python**, versión soportada a fijar), on-demand | Pago-por-uso, sin costo fijo; coherente con techo de 10 USD/mes en dev y baja concurrencia del MVP. |
| API / ingress | **API Gateway HTTP API (v2)** con **JWT authorizer** (Cognito) | ~70% más barato y menor latencia que REST API; authorizer JWT nativo; suficiente para las operaciones REST de u1 (Q1). |
| Networking topology | Lambdas gestionadas por AWS (sin VPC propia en el MVP salvo que un recurso lo exija); acceso a DynamoDB/S3 por endpoints de servicio; TLS 1.2+ en todos los límites | u1 no tiene dependencias que requieran VPC/NAT; evitar NAT Gateway (costo fijo) salvo necesidad futura. |
| Storage strategy | **DynamoDB on-demand** (tabla propia de u1, cifrada KMS) + **S3** privado (logos, cifrado KMS) | Aislamiento de datos por unidad; pago-por-uso (Q3, Q4). |
| Environments | **dev primero** (tienda-dev `547887911593`); prd (`790152345727`) tras validar dev + aprobación del owner; `allowed_account_ids` por ambiente | Promoción dev→prd gobernada; `allowed_account_ids` evita apuntar al ambiente equivocado. |
| IaC approach | **Terraform**, módulo `modules/u1-tenants/` compuesto desde `envs/dev`/`envs/prd`; estado en bucket S3 ya existente por cuenta | Estructura ya fijada; el agente prepara IaC y corre solo `fmt`/`validate`; el owner ejecuta `apply` tras revisar el plan (Q9). |
| Resource sizing | Lambda memoria/timeout por defecto conservadores (a afinar con mediciones NFR5); DynamoDB/S3/Lambda on-demand sin capacidad provisionada | Baja concurrencia; evitar costo fijo; afinar con mediciones (NFR5.5). |
| Deploy strategy | **Despliegue directo a dev** (sin blue/green/canary en MVP); smoke/health + pruebas de aislamiento tras deploy | Proporcional al tráfico y costo del MVP; blue/green/canary se reconsidera en deployment-pipeline (Q7). |

## Infrastructure Services

| Service | Role | Configuration | Notes |
|---|---|---|---|
| **DynamoDB** (tabla propia de u1) | database | on-demand; cifrado en reposo con **KMS**; ítem de unicidad de subdominio con escritura condicional atómica (`attribute_not_exists`) + `TransactWriteItems` para Store + unicidad | PK/SK/GSI en data-modelling; otras unidades consumen contratos de u1, no la tabla (regla de frontera). |
| **S3** (logos de tienda) | object-store | bucket privado; cifrado **KMS**; **bloqueo de acceso público**; subida por **URL prefirmada** generada por u1 (binario no pasa por la Lambda); versionado opcional (si el beneficio justifica el costo) | `logoRef` es referencia controlada, no URL/credencial; la clave del objeto no debe permitir acceso a otra tienda. |
| **CloudFront** (entrega de logos) | cdn | distribución con **Origin Access Control (OAC)** hacia el bucket privado; expone solo los recursos públicos del storefront | Sin acceso público directo a S3; políticas de caché/formatos en implementación. **Recurso compartido** (ver tabla inferior). |
| **API Gateway HTTP API** | load-balancer / ingress | HTTP API v2 con JWT authorizer (Cognito); rutas/CORS/throttling en Code Generation | **Recurso compartido** base del esqueleto (ver tabla inferior). |
| **Amazon Cognito User Pool** | auth (IdP) | User Pool con los 5 roles como perfiles de autorización; `tenantId`/rol en claims; el backend no asume que un claim de token largo sea la verdad actual de permisos (contempla cambios de rol/suspensión/revocación) | **Recurso compartido** base del esqueleto; contexto de tenant resuelto en la frontera (ADR-008), nunca del body (Q2). |
| **KMS** | encryption | clave(s) para cifrado en reposo de DynamoDB y S3 de u1; AWS-managed vs. CMK por servicio a decidir en implementación por costo/control; mínimo privilegio en uso de claves | Sin CMK por-tenant en MVP; TLS 1.2+ en tránsito. |
| **Secrets Manager / SSM** | other (secretos) | referencias a secretos que u1 pudiera requerir; **nunca** en claro ni en el repo | u1 no gestiona credenciales de pasarela (eso es u6). |
| **CloudWatch** | monitoring | logs, métricas, alarmas (ver `monitoring-design.md`) | Nativo serverless, bajo costo. |
| **AWS Budgets** | cost-control | techo **10 USD/mes en dev**, alerta al **80%**; **activo ANTES del primer despliegue** | **Recurso compartido** de plataforma; control de notificación, no corte automático de gasto. |

## Shared Infrastructure

> u1-tenants es la primera unidad del esqueleto; aprovisiona la infra transversal **mínima** para que el skeleton funcione end-to-end. La **propiedad lógica es de la plataforma**, no de u1 en exclusiva; las unidades siguientes **consumen sin duplicar**.

| Shared Resource | Módulo Terraform responsable | Propietario lógico | Unidades consumidoras | Dependencias / condiciones |
|---|---|---|---|---|
| API Gateway HTTP API (base) | módulo de plataforma (aprovisionado en Bolt 1) | plataforma | u1, u2, u3, u4, u5, u6, u7, u8, u9 (por sus rutas) | JWT authorizer depende del User Pool; cada unidad añade sus rutas sin recrear la API. |
| Cognito User Pool | módulo de plataforma (aprovisionado en Bolt 1) | plataforma | u2-auth (dueño funcional de identidad), u1 y demás como consumidores del authorizer | Los 5 roles fijos; estrategia de actualización de permisos/membresía en diseño de autenticación (u2). |
| CloudFront (entrega pública) | módulo de plataforma | plataforma | u8-storefront (principal), u1 (logos) | OAC hacia buckets privados; se consolida al construir u8. |
| AWS Budgets (dev 10 USD/mes, 80%) | módulo de plataforma | plataforma | todas | **Debe estar activa antes del primer despliegue**; el primer deploy no se autoriza sin este control verificado. |
| Observabilidad base de plataforma (namespaces/dashboards comunes) | módulo de plataforma | plataforma | todas | Dashboards y métricas comunes; cada unidad añade los suyos. |
| Bucket de estado Terraform (por cuenta) | **infra base del entorno (ya existente)** | plataforma / entorno | todas | **NO lo recrea u1**; preexistente por cuenta (dev/prd). |

## Sources

- [nfr-design] logical-components (LC1/LC2/LC3), security-design (cifrado/autz), scalability-design (on-demand), performance-design, reliability-design, observability-design.
- [components] TenantComponent y sus dependencias externas (DynamoDB, S3, etc.).
- [contract-summary] C1/C2/C9 (lecturas), C15 (super-admin).
- [team-practices / project.md] serverless, Terraform, cuentas, `allowed_account_ids`, presupuesto, secretos, cifrado, mínimo privilegio.
- Q1–Q10 de `infrastructure-design-questions.md`.

## Assumptions & Open Questions

- [assumption] IaC completo, políticas IAM detalladas y construcción de recursos → Code Generation.
- [assumption] Modelo físico fino DynamoDB (PK/SK/GSI) → data-modelling (OQ2).
- [assumption] El agente nunca ejecuta `apply`/`destroy`; el owner aplica tras revisar el plan.
- [assumption] La alarma de presupuesto debe estar activa antes del primer despliegue.
- [assumption] Recursos compartidos aprovisionados en Bolt 1 tienen propiedad lógica de plataforma; su consolidación definitiva al construir u2/u7/u8/u9.
