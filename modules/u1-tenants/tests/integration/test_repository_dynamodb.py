"""Integración del repositorio DynamoDB contra DynamoDB Local (MÓDULO CRÍTICO).

Ejercita la reserva atómica de subdominio con `TransactWriteItems` y la
concurrencia real de la unicidad (no mocks). Estas pruebas requieren DynamoDB
Local y están marcadas `integration`: se omiten con `-m "not integration"` cuando
el runtime no está disponible y se ejecutan en CI/Build and Test.

Para correrlas localmente:
    1. Levantar DynamoDB Local (p. ej. `java -Djava.library.path=... -jar
       DynamoDBLocal.jar -inMemory -port 8000`).
    2. Exportar DYNAMODB_LOCAL_ENDPOINT=http://localhost:8000
    3. pytest modules/u1-tenants/tests -m integration
"""

from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from u1_tenants.domain.entities import Store, Subscription
from u1_tenants.domain.enums import (
    ActivationState,
    PaymentStatus,
    PublicationState,
    SubscriptionPlan,
)
from u1_tenants.domain.errors import SubdomainCollisionError
from u1_tenants.repository.dynamodb import DynamoDbTenantRepository

pytestmark = pytest.mark.integration

_ENDPOINT = os.environ.get("DYNAMODB_LOCAL_ENDPOINT", "http://localhost:8000")


@pytest.fixture
def dynamo_client():
    boto3 = pytest.importorskip("boto3")
    return boto3.client(
        "dynamodb",
        endpoint_url=_ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="local",  # noqa: S106 - credenciales ficticias de DynamoDB Local
        aws_secret_access_key="local",  # noqa: S106 - idem; no son secretos reales
    )


@pytest.fixture
def table(dynamo_client):
    """Crea una tabla de prueba por módulo y la elimina al final (aislamiento)."""
    name = f"u1-tenants-test-{uuid.uuid4().hex[:8]}"
    dynamo_client.create_table(
        TableName=name,
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    waiter = dynamo_client.get_waiter("table_exists")
    waiter.wait(TableName=name)
    yield name
    dynamo_client.delete_table(TableName=name)


def _store(subdomain: str, store_id: str | None = None) -> Store:
    return Store(
        store_id=store_id or str(uuid.uuid4()),
        subdomain=subdomain,
        name="Integration Store",
        currency="COP",
        contact={"email": "owner@example.com"},
        activation_state=ActivationState.PENDING_ACTIVATION,
        publication_state=PublicationState.UNPUBLISHED,
    )


def _subscription(store_id: str) -> Subscription:
    return Subscription(
        store_id=store_id,
        plan=SubscriptionPlan.FREE,
        payment_status=PaymentStatus.CURRENT,
    )


def test_create_store_atomic_persists_store_and_reservation(dynamo_client, table):
    repo = DynamoDbTenantRepository(table, dynamo_client)
    store = _store("alpha")
    repo.create_store_atomic(store, _subscription(store.store_id), registration_key="rk-1")

    loaded = repo.get_store(store.store_id)
    assert loaded is not None
    assert loaded.subdomain == "alpha"
    assert repo.get_store_by_subdomain("alpha").store_id == store.store_id


def test_duplicate_subdomain_raises_collision(dynamo_client, table):
    repo = DynamoDbTenantRepository(table, dynamo_client)
    repo.create_store_atomic(_store("beta"), _subscription("x"), registration_key="rk-a")
    with pytest.raises(SubdomainCollisionError):
        repo.create_store_atomic(
            _store("beta"), _subscription("y"), registration_key="rk-b"
        )


def test_registration_key_is_idempotent(dynamo_client, table):
    repo = DynamoDbTenantRepository(table, dynamo_client)
    store = _store("gamma")
    first = repo.create_store_atomic(
        store, _subscription(store.store_id), registration_key="rk-same"
    )
    second = repo.create_store_atomic(
        _store("gamma-other"), _subscription("z"), registration_key="rk-same"
    )
    assert first.store_id == second.store_id
    assert second.subdomain == "gamma"


def test_concurrent_same_subdomain_exactly_one_wins(dynamo_client, table):
    """N solicitudes concurrentes por el MISMO subdominio: exactamente una gana."""
    repo = DynamoDbTenantRepository(table, dynamo_client)

    def attempt(index: int) -> bool:
        try:
            repo.create_store_atomic(
                _store("concurrent"),
                _subscription(str(uuid.uuid4())),
                registration_key=f"rk-concurrent-{index}",
            )
            return True
        except SubdomainCollisionError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(8)))

    # Exactamente una reserva debe tener éxito (sin duplicar subdominio).
    assert results.count(True) == 1
