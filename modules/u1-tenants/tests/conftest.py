"""Fixtures y dobles de prueba para u1-tenants.

Incluye un doble en memoria del puerto de repositorio (para unitarias puras sin
AWS) y factories de entidades/entrada construidas desde los tipos de dominio, de
modo que fallen si la forma real cambia (code-generation-guide).
"""

from __future__ import annotations

import uuid

import pytest
from u1_tenants.boundary.context import AuthContext
from u1_tenants.boundary.schemas import ContactSchema, CreateStoreInput
from u1_tenants.domain.entities import Store, Subscription, TaxConfig
from u1_tenants.domain.enums import (
    ActivationState,
    PaymentStatus,
    PublicationState,
    Role,
    SubscriptionPlan,
    TaxScope,
)
from u1_tenants.domain.errors import SubdomainCollisionError
from u1_tenants.observability.audit import AuditEvent, AuditLogger


class InMemoryAuditSink:
    """Sink de auditoría en memoria que conserva los eventos para aserciones."""

    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def append(self, event: AuditEvent) -> None:
        self.events.append(event)


class InMemoryTenantRepository:
    """Doble en memoria del puerto `TenantRepository` (unitarias sin AWS).

    El aislamiento por tenant es estructural (clave por store_id), igual que el
    adaptador DynamoDB, para que las pruebas de aislamiento sean representativas.
    """

    def __init__(self) -> None:
        self._stores: dict[str, Store] = {}
        self._subs: dict[str, Subscription] = {}
        self._tax: dict[tuple[str, str, str], TaxConfig] = {}
        self._subdomains: dict[str, str] = {}
        self._reg_keys: dict[str, str] = {}

    def create_store_atomic(
        self, store: Store, subscription: Subscription, *, registration_key: str
    ) -> Store:
        if registration_key in self._reg_keys:
            return self._stores[self._reg_keys[registration_key]]
        if store.subdomain in self._subdomains:
            raise SubdomainCollisionError(f"'{store.subdomain}' ya reservado.")
        self._stores[store.store_id] = store
        self._subs[store.store_id] = subscription
        self._subdomains[store.subdomain] = store.store_id
        self._reg_keys[registration_key] = store.store_id
        return store

    def get_store(self, store_id: str) -> Store | None:
        return self._stores.get(store_id)

    def save_store(self, store: Store) -> Store:
        self._stores[store.store_id] = store
        return store

    def get_subscription(self, store_id: str) -> Subscription | None:
        return self._subs.get(store_id)

    def save_subscription(self, subscription: Subscription) -> Subscription:
        self._subs[subscription.store_id] = subscription
        return subscription

    def upsert_tax_config(self, config: TaxConfig) -> TaxConfig:
        key = (config.store_id, config.scope.value, config.scope_ref)
        self._tax[key] = config
        return config

    def get_tax_config(self, store_id: str, scope: str, scope_ref: str) -> TaxConfig | None:
        return self._tax.get((store_id, scope, scope_ref))

    def find_store_by_registration_key(self, registration_key: str) -> Store | None:
        store_id = self._reg_keys.get(registration_key)
        return self._stores.get(store_id) if store_id else None

    def get_store_by_subdomain(self, subdomain: str) -> Store | None:
        store_id = self._subdomains.get(subdomain)
        return self._stores.get(store_id) if store_id else None


@pytest.fixture
def repository() -> InMemoryTenantRepository:
    return InMemoryTenantRepository()


@pytest.fixture
def audit_sink() -> InMemoryAuditSink:
    return InMemoryAuditSink()


@pytest.fixture
def audit(audit_sink: InMemoryAuditSink) -> AuditLogger:
    return AuditLogger(audit_sink)


@pytest.fixture
def super_admin_ctx() -> AuthContext:
    return AuthContext(
        identity="sa-1",
        role=Role.SUPER_ADMIN,
        tenant_id=None,
        correlation_id="corr-sa",
    )


def owner_ctx(tenant_id: str) -> AuthContext:
    """Construye un contexto owner_admin para un tenant dado (factory)."""
    return AuthContext(
        identity=f"owner-{tenant_id}",
        role=Role.OWNER_ADMIN,
        tenant_id=tenant_id,
        correlation_id=f"corr-{tenant_id}",
    )


def make_create_input(name: str = "Tienda Demo", currency: str = "COP") -> CreateStoreInput:
    """Factory de entrada de creación válida, tipada contra el esquema real."""
    return CreateStoreInput(
        name=name,
        currency=currency,
        contact=ContactSchema(email="owner@example.com", phone="+57 3000000000"),
        registration_key=str(uuid.uuid4()),
    )


def make_store(
    store_id: str,
    *,
    subdomain: str = "demo",
    activation: ActivationState = ActivationState.PENDING_ACTIVATION,
    publication: PublicationState = PublicationState.UNPUBLISHED,
) -> Store:
    """Factory de Store de dominio."""
    return Store(
        store_id=store_id,
        subdomain=subdomain,
        name="Tienda Demo",
        currency="COP",
        contact={"email": "owner@example.com"},
        activation_state=activation,
        publication_state=publication,
    )


def make_subscription(store_id: str) -> Subscription:
    return Subscription(
        store_id=store_id,
        plan=SubscriptionPlan.FREE,
        payment_status=PaymentStatus.CURRENT,
    )


def make_tax_config(
    store_id: str,
    scope: TaxScope,
    scope_ref: str,
    *,
    rate: float = 19.0,
    exempt: bool = False,
) -> TaxConfig:
    return TaxConfig(
        tax_config_id=str(uuid.uuid4()),
        store_id=store_id,
        scope=scope,
        scope_ref=scope_ref,
        rate_percent=rate,
        is_exempt=exempt,
    )
