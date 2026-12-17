"""LC2 — Operaciones globales del super-admin (C15 /v1/platform/...).

Rutas: crear/activar/suspender/reactivar tienda y registrar suscripción.
Autorización: super_admin (cross-tenant explícita y AUDITADA; lo refuerza el
caso de uso). Cada operación se audita (BR6.1).
"""

from __future__ import annotations

from typing import Any

from ..boundary.context import AuthContext
from ..boundary.schemas import CreateStoreInput, RegisterSubscriptionInput
from .common import parse_body, path_param, run_handler
from .wiring import build_service


def create_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """POST /v1/platform/stores — crea una tienda (super-admin, C15)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        data = parse_body(CreateStoreInput, event.get("body"))
        store = svc.create_store(ctx, data)
        return 201, {
            "storeId": store.store_id,
            "subdomain": store.subdomain,
            "activationState": store.activation_state.value,
        }

    return run_handler(event, "superAdminCreateStore", action)


def activate_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """POST /v1/platform/stores/{storeId}/activate — activa la tienda (super-admin)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "storeId")
        store = svc.activate_store(ctx, store_id)
        return 200, {
            "storeId": store.store_id,
            "activationState": store.activation_state.value,
            "activatedAt": store.activated_at.isoformat() if store.activated_at else None,
        }

    return run_handler(event, "superAdminActivateStore", action)


def suspend_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """POST /v1/platform/stores/{storeId}/suspend — suspende la tienda (super-admin)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "storeId")
        store = svc.suspend_store(ctx, store_id)
        return 200, {
            "storeId": store.store_id,
            "activationState": store.activation_state.value,
        }

    return run_handler(event, "superAdminSuspendStore", action)


def reactivate_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """POST /v1/platform/stores/{storeId}/reactivate — reactiva la tienda (super-admin)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "storeId")
        store = svc.reactivate_store(ctx, store_id)
        return 200, {
            "storeId": store.store_id,
            "activationState": store.activation_state.value,
            "publicationState": store.publication_state.value,
        }

    return run_handler(event, "superAdminReactivateStore", action)


def register_subscription_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """PUT /v1/platform/stores/{storeId}/subscription — registra plan/estado (super-admin)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "storeId")
        data = parse_body(RegisterSubscriptionInput, event.get("body"))
        subscription = svc.register_subscription(ctx, store_id, data)
        return 200, {
            "storeId": subscription.store_id,
            "plan": subscription.plan.value,
            "paymentStatus": subscription.payment_status.value,
        }

    return run_handler(event, "registerSubscription", action)
