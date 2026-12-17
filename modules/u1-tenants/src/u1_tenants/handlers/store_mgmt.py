"""LC1 — Gestión de tienda: operaciones del Owner/Admin sobre su propia tienda.

Rutas (C15 admin autenticado): updateStore, publish/unpublish, upsert TaxConfig.
Autorización: owner_admin del propio tenant (la refuerza el caso de uso).
"""

from __future__ import annotations

from typing import Any

from ..boundary.context import AuthContext
from ..boundary.schemas import TaxConfigInput, UpdateStoreInput
from .common import parse_body, path_param, run_handler
from .wiring import build_service


def update_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """PUT /v1/tenants/{tenantId}/store — actualiza la configuración básica (US1.2)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        data = parse_body(UpdateStoreInput, event.get("body"))
        store = svc.update_store(ctx, store_id, data)
        return 200, {
            "storeId": store.store_id,
            "updatedAt": store.updated_at.isoformat() if store.updated_at else None,
        }

    return run_handler(event, "updateStore", action)


def publish_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """POST /v1/tenants/{tenantId}/store/publish — publica la tienda (US3.2)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        store = svc.publish_store(ctx, store_id)
        return 200, {
            "storeId": store.store_id,
            "publicationState": store.publication_state.value,
        }

    return run_handler(event, "publishStore", action)


def unpublish_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """POST /v1/tenants/{tenantId}/store/unpublish — despublica la tienda."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        store = svc.unpublish_store(ctx, store_id)
        return 200, {
            "storeId": store.store_id,
            "publicationState": store.publication_state.value,
        }

    return run_handler(event, "unpublishStore", action)


def upsert_tax_config_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """PUT /v1/tenants/{tenantId}/tax-config — crea/actualiza una regla tributaria (US7.1)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        data = parse_body(TaxConfigInput, event.get("body"))
        config = svc.upsert_tax_config(ctx, store_id, data)
        return 200, {
            "taxConfigId": config.tax_config_id,
            "scope": config.scope.value,
            "scopeRef": config.scope_ref,
        }

    return run_handler(event, "upsertTaxConfig", action)
