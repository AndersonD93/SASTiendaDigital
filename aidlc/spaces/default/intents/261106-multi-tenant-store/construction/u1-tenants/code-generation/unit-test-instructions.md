# Instrucciones de prueba — u1-tenants (TenantComponent)

> Unidad: `u1-tenants`. Runtime Python. Metodología `custom` (test-after general + test-alongside en módulos críticos: resolución de tenantId y reserva atómica de subdominio). Estrategia Standard: 5-8 tests por componente + stubs de integración en los límites clave.

## Framework y configuración

- **Framework de pruebas**: `pytest`.
- **Cobertura**: `pytest-cov` (medidor de cobertura).
- **Validación de datos**: `Pydantic` en el límite.
- **Lint/seguridad**: `Ruff` (incluye reglas de seguridad `S`).
- **Integración DynamoDB**: **DynamoDB Local** (alternativa por defecto; LocalStack NO es dependencia obligatoria del MVP, sujeto a verificar licencia/costo). Las pruebas de integración que requieren DynamoDB Local se marcan (p. ej. `@pytest.mark.integration`) para poder seleccionarlas/omitirlas si el runtime no está disponible; cuando no se ejecutan aquí, se registran como "no ejecutadas, razón: requiere DynamoDB Local" en code-summary.
- Configuración en `pyproject.toml` (o `pytest.ini`/`setup.cfg` equivalente) en la raíz del repo.

## Cómo ejecutar las pruebas DE ESTA UNIDAD (comando scoped)

Comando runnable de u1-tenants (scoped a la ruta de tests de la unidad; NO un comando global):

```
pytest modules/u1-tenants/tests -q
```

Con cobertura del código de la unidad:

```
pytest modules/u1-tenants/tests --cov=modules/u1-tenants/src --cov-report=term-missing -q
```

- Este comando es el que debe estar ejecutable **antes** del primer test (bootstrap del runner en Step 1 del plan).
- Para omitir las pruebas de integración si DynamoDB Local no está disponible localmente: `pytest modules/u1-tenants/tests -m "not integration" -q` (las de integración se ejecutan en CI/Build and Test con DynamoDB Local).

## Objetivos de cobertura

- **Piso global de 80% de cobertura de línea**: es un piso del proyecto completo, **verificado por Build and Test sobre la suite completa del proyecto ensamblado**, no sobre la corrida de una sola unidad. Una corrida scoped a u1-tenants puede no alcanzar el umbral global porque hay código que cubren otras unidades; eso **no** es un test fallido. El umbral global del runner no se baja para hacer pasar la corrida de una unidad.
- **Cobertura de ramas (branch) reforzada** en los módulos de dominio críticos de u1: resolución/validación de `tenantId` (aislamiento) y la reserva atómica de subdominio.
- Si el comando de cobertura sale distinto de cero **solo** por el umbral global de cobertura con todos los tests seleccionados en verde, se registra con los resultados de u1 como "no es un test fallido; el piso global lo verifica Build and Test en la suite completa".

## Guía de mocking/stubbing

- **Dominio y casos de uso**: pruebas unitarias puras, sin AWS; el repositorio se sustituye por un doble en memoria (puerto de repositorio).
- **Repositorio DynamoDB**: pruebas de **integración** contra **DynamoDB Local** (no mocks), para ejercitar la reserva atómica de subdominio y la concurrencia real (escritura condicional / `TransactWriteItems`). Es prueba de concurrencia, no unitaria con mocks.
- **Aislamiento (R3)**: pruebas negativas explícitas (tenant A no accede a recursos de tenant B por ninguna ruta); no basta el camino feliz.
- **Contexto de autorización**: se inyecta un contexto resuelto (identidad/rol/tenantId) como lo haría el authorizer; nunca se toma del cuerpo.

## Gestión de datos de prueba

- Datos de tienda/suscripción/tax de ejemplo construidos por factories en `tests/` (sin PII real).
- Las pruebas de integración crean/limpian su propia tabla en DynamoDB Local por prueba o por módulo (aislamiento de datos de prueba).
- Sin secretos reales ni credenciales en los datos de prueba (prohibición de secretos en repo).
