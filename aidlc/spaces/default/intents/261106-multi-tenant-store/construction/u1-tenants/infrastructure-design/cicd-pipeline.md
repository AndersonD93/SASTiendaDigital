# Pipeline CI/CD — u1-tenants (TenantComponent)

> Fase: Construction / Infrastructure Design (Bolt 1). Unidad: `u1-tenants`. Artefacto bajo revisión adversarial.
> Plataforma: **GitHub Actions** (el repo está en GitHub). Principio rector: **el pipeline valida, NO despliega**. El agente nunca ejecuta `terraform apply`/`destroy`; el owner aplica tras revisar el plan.

## 1. Disparadores

- **Pull request** hacia `main`: corre el pipeline de validación completo (gate de merge).
- **Push a `main`** (tras merge): corre validación + genera un `terraform plan` revisable del ambiente dev.
- Monorepo: el pipeline puede acotar jobs por rutas cambiadas (`modules/u1-tenants/**`, código de u1) para eficiencia; el gate de merge global sigue aplicando.

## 2. Etapas del pipeline y mapeo a gates

| Stage | Acción | Gate |
|---|---|---|
| Lint | **Ruff** (lint + formato + reglas de seguridad familia `S`) sobre el código Python de u1 | bloquea merge si falla |
| Test + Cobertura | **pytest** + **pytest-cov**; piso **80% de línea** (branch reforzada en lógica crítica); pruebas de aislamiento/autorización de u1 | bloquea merge si falla o si la cobertura decrece/incumple el piso |
| Escaneo de secretos | detector de secretos (pre-commit + CI) | bloquea merge si detecta secretos |
| Escaneo de dependencias | análisis de vulnerabilidades de dependencias Python | bloquea merge ante críticos/altos |
| IaC: formato/validación | `terraform fmt -check` + `terraform validate` | bloquea merge si falla |
| IaC: escaneo de seguridad | **Checkov** o **tfsec** (equivalente) sobre los módulos Terraform | bloquea merge ante críticos/altos |
| IaC: plan (solo revisión) | `terraform plan` contra **dev**, publicado como artefacto/comentario revisable | **no** bloquea ni aplica; es insumo para la revisión del owner |

> El `terraform plan` se ejecuta con el rol de CI de **planificación** (ver §4): NO tiene permisos de `apply`/`destroy` ni de modificación de infraestructura.

## 3. Despliegue (fuera del pipeline automático en el MVP)

- El pipeline **no** ejecuta `terraform apply` ni `terraform destroy` y **no** tiene permisos para desplegar.
- El **owner** revisa el `terraform plan` (con atención a recursos marcados `destroy`/`replace`) y ejecuta **manualmente** `terraform apply` en dev.
- **Precondición obligatoria del primer despliegue**: la alarma de **AWS Budgets (10 USD/mes dev, 80%)** debe estar **activa y verificada** antes del primer `apply`; el primer deploy no se autoriza sin ese control.
- Tras el deploy: **smoke/health check** del endpoint de salud de u1 + pruebas de aislamiento/autorización aplicables.
- Promoción a **prod**: tras validar dev, con **aprobación manual adicional del owner** y `allowed_account_ids` de la cuenta prd.
- Paradas obligatorias: cambios en autenticación, aislamiento multi-tenant, pagos e IAM, ante fallos, y antes de cualquier `terraform apply`.

## 4. Autenticación CI → AWS (OIDC)

- **Federación OIDC** GitHub Actions → rol IAM en **tienda-dev**; **sin** access keys de larga vida.
- La confianza OIDC restringe el rol al **repositorio, ramas/eventos autorizados**; `allowed_account_ids` en Terraform como protección adicional.
- El rol de CI es de **planificación sin permisos de modificación de infraestructura** (no "solo lectura" estricto): puede leer el estado en S3, usar la **clave KMS** del estado y crear/eliminar el **lock** del backend, lo necesario para `terraform plan`/`validate`. **No** tiene `apply`/`destroy` ni administración general.
- El rol de `apply` del owner es **distinto** y se usa fuera del CI, bajo revisión manual.

## 5. Rollback (tres aspectos)

| Aspecto | Procedimiento |
|---|---|
| **Código / configuración** | Revertir el commit o desplegar la versión estable anterior de la aplicación, por el procedimiento manual aprobado del owner. |
| **Infraestructura** | Revisar el `terraform plan` y re-aplicar la configuración anterior **cuando sea seguro** y compatible con el estado actual. El versionado del estado TF en S3 permite recuperar versiones del **archivo de estado**, pero no restaura automáticamente recursos ni datos. |
| **Datos / esquema** | Revertir Terraform **no** restaura datos. Los cambios de esquema deben ser **compatibles hacia atrás** siempre que sea posible, con un procedimiento específico de recuperación/corrección. Backups/restore de datos se concretan antes de producción. |

## 6. Gestión de secretos en CI/CD

- **Nunca** secretos ni credenciales en el repo (ya prohibido): escaneo de secretos como red de seguridad (pre-commit + CI).
- Credenciales AWS por **OIDC** (temporales), no access keys.
- Secretos de aplicación por referencia a **Secrets Manager/SSM**, nunca en claro ni en el pipeline.

## 7. Nota de rigor

Las herramientas concretas, versiones y comandos ejecutables (p. ej. la elección final Checkov vs. tfsec, versiones de acciones) se fijan al cerrar la implementación del pipeline. **No se inventan comandos** ni se declara una verificación como exitosa sin haberla ejecutado.

## Sources

- [team-practices / project.md] deploy a dev primero; agente no ejecuta `apply`; `allowed_account_ids`; presupuesto; secretos; escaneos en CI; mínimo privilegio.
- [nfr-requirements] stack de calidad (pytest/pytest-cov/Ruff), piso 80%.
- [nfr-design] security-design (OIDC, mínimo privilegio), reliability-design (idempotencia).
- Q5, Q6, Q7 de `infrastructure-design-questions.md`.

## Assumptions & Open Questions

- [assumption] CD automatizado (apply en pipeline) exige decisión/aprobación nuevas del owner; no se habilita por defecto en el MVP.
- [assumption] Blue/green o canary diferidos a deployment-pipeline si se justifican.
- [OQ] Elección final del escáner IaC (Checkov vs. tfsec) y versiones de acciones, al implementar el pipeline.
