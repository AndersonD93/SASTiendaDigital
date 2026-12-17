"""Pruebas unitarias de los casos de uso (Step 7) con el repositorio en memoria."""

from __future__ import annotations

import pytest
from u1_tenants.boundary.schemas import (
    RegisterSubscriptionInput,
    TaxConfigInput,
    UpdateStoreInput,
)
from u1_tenants.domain.enums import (
    ActivationState,
    PaymentStatus,
    PublicationState,
    SubscriptionPlan,
    TaxScope,
)
from u1_tenants.domain.errors import (
    CurrencyLockedError,
    ForbiddenError,
    InvalidStateTransitionError,
    NotFoundError,
)
from u1_tenants.usecases.service import TenantService

from ..conftest import make_create_input, owner_ctx


@pytest.fixture
def service(repository, audit) -> TenantService:
    return TenantService(repository, audit)


# --- create_store (BR1.1, BR8.1, BR3.x) ---


def test_create_store_sets_initial_states_and_audits(
    service, super_admin_ctx, audit_sink
):
    store = service.create_store(super_admin_ctx, make_create_input())
    assert store.activation_state == ActivationState.PENDING_ACTIVATION
    assert store.publication_state == PublicationState.UNPUBLISHED
    assert store.subdomain == "tienda-demo"
    assert any(e.action == "createStore" for e in audit_sink.events)


def test_create_store_requires_super_admin(service):
    with pytest.raises(ForbiddenError):
        service.create_store(owner_ctx("t1"), make_create_input())


def test_create_store_collision_generates_suffixed_candidate(service, super_admin_ctx):
    first = service.create_store(super_admin_ctx, make_create_input(name="Repetida"))
    second = service.create_store(super_admin_ctx, make_create_input(name="Repetida"))
    assert first.subdomain == "repetida"
    assert second.subdomain == "repetida-2"


def test_create_store_idempotent_by_registration_key(service, super_admin_ctx):
    data = make_create_input()
    first = service.create_store(super_admin_ctx, data)
    second = service.create_store(super_admin_ctx, data)
    assert first.store_id == second.store_id


# --- activación (BR1.2, BR1.3, BR1.4) ---


def test_activate_persists_activated_at(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    activated = service.activate_store(super_admin_ctx, store.store_id)
    assert activated.activation_state == ActivationState.ACTIVE
    assert activated.activated_at is not None


def test_activate_requires_super_admin(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    with pytest.raises(ForbiddenError):
        service.activate_store(owner_ctx(store.store_id), store.store_id)


def test_suspend_then_reactivate_preserves_publication(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    service.activate_store(super_admin_ctx, store.store_id)
    service.publish_store(owner_ctx(store.store_id), store.store_id)
    service.suspend_store(super_admin_ctx, store.store_id)
    reactivated = service.reactivate_store(super_admin_ctx, store.store_id)
    # BR1.5: conserva publicationState=published.
    assert reactivated.publication_state == PublicationState.PUBLISHED
    assert reactivated.activation_state == ActivationState.ACTIVE


def test_invalid_transition_pending_to_suspended(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    with pytest.raises(InvalidStateTransitionError):
        service.suspend_store(super_admin_ctx, store.store_id)


# --- publicación (BR2.2) ---


def test_publish_requires_active_store(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    with pytest.raises(InvalidStateTransitionError):
        service.publish_store(owner_ctx(store.store_id), store.store_id)


def test_publish_and_unpublish_active_store(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    service.activate_store(super_admin_ctx, store.store_id)
    published = service.publish_store(owner_ctx(store.store_id), store.store_id)
    assert published.publication_state == PublicationState.PUBLISHED
    unpublished = service.unpublish_store(owner_ctx(store.store_id), store.store_id)
    assert unpublished.publication_state == PublicationState.UNPUBLISHED


# --- update_store / moneda (BR7.2) ---


def test_update_currency_blocked_when_has_orders(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    data = UpdateStoreInput(currency="USD", has_orders=True)
    with pytest.raises(CurrencyLockedError):
        service.update_store(owner_ctx(store.store_id), store.store_id, data)


def test_update_currency_blocked_when_signal_missing(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    data = UpdateStoreInput(currency="USD")  # has_orders None => bloquea
    with pytest.raises(CurrencyLockedError):
        service.update_store(owner_ctx(store.store_id), store.store_id, data)


def test_update_currency_allowed_when_no_orders(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    data = UpdateStoreInput(currency="USD", has_orders=False)
    updated = service.update_store(owner_ctx(store.store_id), store.store_id, data)
    assert updated.currency == "USD"


def test_update_store_basic_fields(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    data = UpdateStoreInput(name="Nuevo", brand_colors={"primary": "#112233"})
    updated = service.update_store(owner_ctx(store.store_id), store.store_id, data)
    assert updated.name == "Nuevo"
    assert updated.brand_colors == {"primary": "#112233"}


# --- suscripción (BR5.x) ---


def test_register_subscription_overdue_does_not_suspend(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    service.activate_store(super_admin_ctx, store.store_id)
    sub = service.register_subscription(
        super_admin_ctx,
        store.store_id,
        RegisterSubscriptionInput(
            plan=SubscriptionPlan.PRO, payment_status=PaymentStatus.OVERDUE
        ),
    )
    assert sub.payment_status == PaymentStatus.OVERDUE
    # BR5.3: overdue no cambia la activación.
    refreshed = service.get_store_projection(super_admin_ctx, store.store_id)
    assert refreshed["activationState"] == ActivationState.ACTIVE.value


def test_subscription_visible_only_to_super_admin(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    with pytest.raises(ForbiddenError):
        service.get_subscription(owner_ctx(store.store_id), store.store_id)
    assert service.get_subscription(super_admin_ctx, store.store_id) is not None


# --- tax config / resolución (BR4.x) ---


def test_upsert_and_resolve_tax_cascade(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    ctx = owner_ctx(store.store_id)
    service.upsert_tax_config(
        ctx,
        store.store_id,
        TaxConfigInput(scope=TaxScope.CATEGORY, scope_ref="c1", rate_percent=19.0),
    )
    resolved = service.resolve_tax_config(ctx, store.store_id, "p1", "c1")
    assert resolved.scope == TaxScope.CATEGORY
    assert resolved.rate_percent == 19.0


def test_resolve_tax_missing_raises(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    ctx = owner_ctx(store.store_id)
    from u1_tenants.domain.errors import TaxConfigResolutionError

    with pytest.raises(TaxConfigResolutionError):
        service.resolve_tax_config(ctx, store.store_id, "p-none", "c-none")


# --- lecturas por contrato ---


def test_get_activation_status_projection(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    status = service.get_activation_status(super_admin_ctx, store.store_id)
    assert status == {
        "tenantId": store.store_id,
        "activationState": "pending_activation",
    }


def test_public_projection_excludes_subscription_and_pii(service, super_admin_ctx):
    store = service.create_store(super_admin_ctx, make_create_input())
    projection = service.get_public_projection(store)
    assert "plan" not in projection
    assert "paymentStatus" not in projection
    assert "contact" not in projection
    assert set(projection).issubset(
        {
            "storeId",
            "name",
            "currency",
            "logoRef",
            "brandColors",
            "activationState",
            "operational",
        }
    )


def test_operations_on_missing_store_raise_not_found(service, super_admin_ctx):
    with pytest.raises(NotFoundError):
        service.activate_store(super_admin_ctx, "does-not-exist")
