# u1-tenants (TenantComponent)

Unidad base del DAG de la plataforma de tienda virtual multi-tenant. Posee las
entidades **Store**, **Subscription** y **TaxConfig**, sus reglas de dominio
(BR1.x–BR8.x), el repositorio DynamoDB con reserva atómica de subdominio, los
casos de uso y los handlers Lambda agrupados por componente lógico.

> Código e identificadores en **inglés**; prosa/documentación en **español**.

## Estructura

```
modules/u1-tenants/
  src/u1_tenants/
    domain/          # entidades, enums, reglas puras, slug de subdominio, errores tipados
    boundary/        # resolución de contexto (R3), envelope de error, validación Pydantic
    repository/      # puerto + adaptador DynamoDB (TransactWriteItems, reserva atómica)
    usecases/        # servicio de casos de uso (coordinación de dominio + repositorio)
    handlers/        # handlers Lambda delgados: LC1 store-mgmt, LC2 superadmin-ops, LC3 contract-reads
    observability/   # logging JSON con correlationId + auditoría append-only del super-admin
  tests/
    unit/            # dominio, reglas, subdominio, contexto, boundary, usecases, handlers
    integration/     # repositorio contra DynamoDB Local + suite negativa de aislamiento R3
  terraform/         # módulo IaC (Lambdas, DynamoDB, S3+CloudFront, IAM, log groups, alarmas)
docs/openapi.u1-tenants.yaml   # contratos C1/C2/C9 + superficie C15 del super-admin
envs/dev/                      # composición del módulo con allowed_account_ids de tienda-dev
```

## Componentes lógicos (LC)

- **LC1 — Gestión de tienda** (`owner_admin` del propio tenant): updateStore,
  publish/unpublish, upsert TaxConfig.
- **LC2 — Operaciones globales del super-admin** (`super_admin`, auditado):
  create/activate/suspend/reactivate, registrar suscripción.
- **LC3 — Lecturas por contrato**: C1 (activation-status), C2 (store + tax-config),
  C9 (proyección pública por subdominio, sin datos de Subscription/admin/PII).

## Requisitos de desarrollo

- Python 3.11+
- Dependencias dev: `pip install -e ".[dev]"` desde la raíz del repo (instala
  pytest, pytest-cov, boto3, ruff y pydantic).

## Cómo construir

El paquete de la Lambda se arma empaquetando `src/u1_tenants` junto con sus
dependencias de runtime (pydantic; boto3 lo provee el runtime de AWS). Ejemplo:

```
pip install -r requirements.txt -t build/
cp -r modules/u1-tenants/src/u1_tenants build/
(cd build && zip -r ../u1-tenants.zip .)
```

El `.zip` resultante se pasa a Terraform por `var.lambda_artifact_path`.

## Cómo probar

Comando scoped de la unidad (desde la raíz del repo):

```
pytest modules/u1-tenants/tests -q
```

Con cobertura del código de la unidad:

```
pytest modules/u1-tenants/tests --cov=modules/u1-tenants/src --cov-report=term-missing -q
```

Omitir las pruebas de integración si **DynamoDB Local** no está disponible:

```
pytest modules/u1-tenants/tests -m "not integration" -q
```

Las pruebas de integración (reserva atómica de subdominio y concurrencia real)
requieren DynamoDB Local en `DYNAMODB_LOCAL_ENDPOINT` (por defecto
`http://localhost:8000`) y están marcadas `@pytest.mark.integration`. En CI se
ejecutan contra DynamoDB Local (Build and Test).

> **Piso de cobertura**: el piso global del 80% de línea lo verifica Build and
> Test sobre la **suite completa del proyecto ensamblado**, no sobre la corrida
> de una sola unidad. Una corrida scoped a u1 puede no alcanzar el umbral global;
> eso no es un test fallido.

## Lint y seguridad

```
ruff check modules/u1-tenants
```

Ruff incluye las reglas de seguridad `S` (shift-left); su fallo bloquea el merge.

## Terraform (el OWNER aplica; el agente nunca ejecuta apply/destroy)

El agente ejecuta únicamente validación:

```
terraform -chdir=envs/dev init -backend=false
terraform -chdir=envs/dev fmt -recursive
terraform -chdir=envs/dev validate
```

El **owner** ejecuta el despliegue tras revisar el plan completo (con atención a
recursos marcados `destroy`/`replace`) y con la **alarma de presupuesto activa**:

```
# RECOMENDADO (ejecútalo tú, el owner; NO lo ejecuta el agente):
terraform -chdir=envs/dev plan -out tfplan
terraform -chdir=envs/dev apply tfplan
```

El provider de `envs/dev` fija `allowed_account_ids = ["547887911593"]`
(tienda-dev), de modo que un `apply` no pueda dirigirse a la cuenta equivocada.

## Notas de cumplimiento

- Sin secretos en el repo: referencias a Secrets Manager/SSM.
- Sin PII, tokens ni secretos en logs; auditoría del super-admin en flujo separado.
- Cifrado KMS en reposo (DynamoDB, S3) y TLS en tránsito; IAM de mínimo privilegio.
- u1 no procesa ni almacena datos de tarjeta (N/A por diseño).
