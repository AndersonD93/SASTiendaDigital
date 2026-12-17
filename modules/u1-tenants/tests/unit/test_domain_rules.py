"""Pruebas unitarias del dominio: reglas y máquinas de estado (BR1.x–BR7.x).

Cobertura de ramas reforzada en las máquinas de estado de activación/publicación
y en la cascada tributaria (módulos de dominio críticos).
"""

from __future__ import annotations

import pytest
from u1_tenants.domain import rules
from u1_tenants.domain.entities import TaxConfig
from u1_tenants.domain.enums import ActivationState, PublicationState, TaxScope
from u1_tenants.domain.errors import (
    CurrencyLockedError,
    InvalidStateTransitionError,
    TaxConfigResolutionError,
)

from ..conftest import make_store, make_tax_config

# --- BR1.3: transiciones de activación ---


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ActivationState.PENDING_ACTIVATION, ActivationState.ACTIVE),
        (ActivationState.ACTIVE, ActivationState.SUSPENDED),
        (ActivationState.SUSPENDED, ActivationState.ACTIVE),
    ],
)
def test_given_valid_transition_when_asserted_then_passes(current, target):
    # Given una transición permitida / When se valida / Then no lanza.
    rules.assert_activation_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ActivationState.PENDING_ACTIVATION, ActivationState.SUSPENDED),
        (ActivationState.ACTIVE, ActivationState.PENDING_ACTIVATION),
        (ActivationState.SUSPENDED, ActivationState.SUSPENDED),
        (ActivationState.ACTIVE, ActivationState.ACTIVE),
    ],
)
def test_given_invalid_transition_when_asserted_then_raises_conflict(current, target):
    # Given una transición no permitida / When se valida / Then 409.
    with pytest.raises(InvalidStateTransitionError) as exc:
        rules.assert_activation_transition(current, target)
    assert exc.value.http_status == 409


# --- BR2.2: publicación solo si active ---


def test_given_active_store_when_assert_publish_then_passes():
    store = make_store("s1", activation=ActivationState.ACTIVE)
    rules.assert_can_publish(store)


@pytest.mark.parametrize(
    "state",
    [ActivationState.PENDING_ACTIVATION, ActivationState.SUSPENDED],
)
def test_given_non_active_store_when_assert_publish_then_raises(state):
    store = make_store("s1", activation=state)
    with pytest.raises(InvalidStateTransitionError):
        rules.assert_can_publish(store)


# --- BR7.2: moneda inmutable con órdenes ---


def test_given_no_orders_when_currency_change_then_allowed():
    store = make_store("s1")
    rules.assert_currency_change_allowed(store, has_orders=False)


def test_given_has_orders_when_currency_change_then_blocked():
    store = make_store("s1")
    with pytest.raises(CurrencyLockedError):
        rules.assert_currency_change_allowed(store, has_orders=True)


def test_given_missing_signal_when_currency_change_then_blocked_safe_value():
    # Señal ausente (None) => valor seguro: bloquear (BR7.2).
    store = make_store("s1")
    with pytest.raises(CurrencyLockedError):
        rules.assert_currency_change_allowed(store, has_orders=None)


# --- BR4.1/BR4.2/BR4.3: cascada tributaria ---


def test_given_product_and_category_config_when_resolve_then_product_wins():
    product = make_tax_config("s1", TaxScope.PRODUCT, "p1", rate=5.0)
    category = make_tax_config("s1", TaxScope.CATEGORY, "c1", rate=19.0)
    resolved = rules.resolve_tax(product, category)
    assert resolved.scope == TaxScope.PRODUCT
    assert resolved.rate_percent == 5.0
    assert resolved.effective_rate_percent == 5.0


def test_given_only_category_config_when_resolve_then_category_used():
    category = make_tax_config("s1", TaxScope.CATEGORY, "c1", rate=19.0)
    resolved = rules.resolve_tax(None, category)
    assert resolved.scope == TaxScope.CATEGORY
    assert resolved.rate_percent == 19.0


def test_given_exempt_config_when_resolve_then_effective_rate_zero():
    product = make_tax_config("s1", TaxScope.PRODUCT, "p1", rate=19.0, exempt=True)
    resolved = rules.resolve_tax(product, None)
    assert resolved.is_exempt is True
    assert resolved.effective_rate_percent == 0.0


def test_given_no_applicable_config_when_resolve_then_raises_config_error():
    # BR4.3/BR4.4: sin regla aplicable es error de configuración, no tasa inventada.
    with pytest.raises(TaxConfigResolutionError) as exc:
        rules.resolve_tax(None, None)
    assert exc.value.http_status == 422


# --- BR1.5: reactivar conserva publicationState ---


def test_given_published_store_when_reactivate_then_publication_preserved():
    store = make_store(
        "s1",
        activation=ActivationState.SUSPENDED,
        publication=PublicationState.PUBLISHED,
    )
    assert (
        rules.next_publication_state_on_reactivate(store)
        == PublicationState.PUBLISHED
    )


# --- operational derivado (BR2.4) ---


def test_given_active_published_store_when_operational_then_true():
    store = make_store(
        "s1",
        activation=ActivationState.ACTIVE,
        publication=PublicationState.PUBLISHED,
    )
    assert store.operational is True


@pytest.mark.parametrize(
    ("activation", "publication"),
    [
        (ActivationState.SUSPENDED, PublicationState.PUBLISHED),
        (ActivationState.ACTIVE, PublicationState.UNPUBLISHED),
        (ActivationState.PENDING_ACTIVATION, PublicationState.UNPUBLISHED),
    ],
)
def test_given_not_fully_active_store_when_operational_then_false(activation, publication):
    store = make_store("s1", activation=activation, publication=publication)
    assert store.operational is False


def test_tax_config_entity_effective_rate_respects_exemption():
    cfg = TaxConfig(
        tax_config_id="t1",
        store_id="s1",
        scope=TaxScope.PRODUCT,
        scope_ref="p1",
        rate_percent=19.0,
        is_exempt=True,
    )
    assert cfg.effective_rate_percent == 0.0


def test_scope_helper_identifies_product():
    assert rules.is_tax_scope_product(TaxScope.PRODUCT) is True
    assert rules.is_tax_scope_product(TaxScope.CATEGORY) is False
