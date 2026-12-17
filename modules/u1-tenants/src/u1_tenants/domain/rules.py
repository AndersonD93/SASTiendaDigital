"""Reglas de dominio puras de u1-tenants (fuente de verdad: `rules.md`).

Funciones sin efectos secundarios que aplican las invariantes de negocio sobre
las entidades. La persistencia y la autorización viven en otras capas; aquí solo
se decide qué transiciones y valores son válidos.
"""

from __future__ import annotations

from .entities import ResolvedTax, Store, TaxConfig
from .enums import ActivationState, PublicationState, TaxScope
from .errors import (
    CurrencyLockedError,
    InvalidStateTransitionError,
    TaxConfigResolutionError,
)

# --- BR1.3: transiciones válidas de activación ---
_VALID_ACTIVATION_TRANSITIONS: dict[ActivationState, frozenset[ActivationState]] = {
    ActivationState.PENDING_ACTIVATION: frozenset({ActivationState.ACTIVE}),
    ActivationState.ACTIVE: frozenset({ActivationState.SUSPENDED}),
    ActivationState.SUSPENDED: frozenset({ActivationState.ACTIVE}),
}


def assert_activation_transition(
    current: ActivationState, target: ActivationState
) -> None:
    """Valida una transición de activación (BR1.3).

    Permitidas: pending_activation→active, active→suspended, suspended→active.
    Cualquier otra (incl. pending_activation→suspended) es un conflicto 409.
    """
    allowed = _VALID_ACTIVATION_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidStateTransitionError(
            f"Transición de activación inválida: {current.value}→{target.value}.",
            details=[
                {
                    "field": "activationState",
                    "reason": f"No se permite {current.value}→{target.value}.",
                }
            ],
        )


def assert_can_publish(store: Store) -> None:
    """Valida que una tienda pueda pasar a `published` (BR2.2).

    Solo se publica una tienda `active`. La verificación de contenido mínimo
    (categorías/productos/tributario) la compone u7-admin antes de pedir a u1 la
    publicación (BR2.3); u1 valida al menos el estado de activación.
    """
    if store.activation_state != ActivationState.ACTIVE:
        raise InvalidStateTransitionError(
            "Solo se puede publicar una tienda activa.",
            details=[
                {
                    "field": "activationState",
                    "reason": (
                        "La tienda debe estar en estado 'active' para publicarse "
                        f"(actual: {store.activation_state.value})."
                    ),
                }
            ],
        )


def assert_currency_change_allowed(store: Store, has_orders: bool | None) -> None:
    """Valida un cambio de moneda (BR7.2): bloqueado si la tienda tiene órdenes.

    u1 NO consulta a u5-orders; la señal `has_orders` la aporta la coordinación.
    Si la señal falta (None), u1 adopta el valor seguro y bloquea el cambio para
    no corromper el snapshot de orden.
    """
    blocked = has_orders is None or has_orders
    if blocked:
        reason = (
            "No se puede cambiar la moneda: la tienda ya tiene órdenes registradas."
            if has_orders
            else "No se puede cambiar la moneda: la señal 'hasOrders' no está "
            "disponible; se adopta el valor seguro."
        )
        raise CurrencyLockedError(
            "Cambio de moneda bloqueado.",
            details=[{"field": "currency", "reason": reason}],
        )


def resolve_tax(
    product_config: TaxConfig | None, category_config: TaxConfig | None
) -> ResolvedTax:
    """Resuelve el impuesto por línea en cascada producto→categoría (BR4.1–BR4.4).

    1) Si existe TaxConfig de producto, se usa esa.
    2) Si no, si existe TaxConfig de categoría, se usa esa.
    Nunca se suman ambos niveles. La exención explícita produce tasa efectiva 0%
    (BR4.2). Si no hay ninguna regla aplicable, es un error de configuración que
    bloquea publicación y checkout (BR4.3/BR4.4); no se asume ninguna tasa.
    """
    applicable = product_config or category_config
    if applicable is None:
        raise TaxConfigResolutionError(
            "No hay configuración tributaria aplicable para la línea.",
            details=[
                {
                    "field": "taxConfig",
                    "reason": "Falta una regla de producto o de categoría; "
                    "configúrela para publicar u operar el checkout.",
                }
            ],
        )

    return ResolvedTax(
        scope=applicable.scope,
        scope_ref=applicable.scope_ref,
        rate_percent=applicable.rate_percent,
        is_exempt=applicable.is_exempt,
        effective_rate_percent=applicable.effective_rate_percent,
    )


def next_publication_state_on_reactivate(store: Store) -> PublicationState:
    """La reactivación conserva el `publicationState` previo (BR1.5)."""
    return store.publication_state


def is_tax_scope_product(scope: TaxScope) -> bool:
    """Ayudante de legibilidad para distinguir el alcance tributario."""
    return scope == TaxScope.PRODUCT
