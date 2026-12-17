"""LC3 — Lecturas por contrato: proyecciones para consumidores (C1/C2/C9).

- C1: getTenantActivationStatus (servicio interno autenticado → u2-auth).
- C2: getStore / getTaxConfig (rol autorizado → u3-catalog).
- C9: proyección PÚBLICA por subdominio (→ u8-storefront); el tenant se resuelve
  por el subdominio en el límite, nunca del cuerpo, y la respuesta NUNCA expone
  Subscription/admin/PII.

La ruta de lectura está separada de las escrituras (dominio de fallo acotado).
"""

from __future__ import annotations

from typing import Any

from ..boundary.context import AuthContext
from ..domain.errors import NotFoundError
from .common import extract_correlation_id, http_response, path_param, run_handler
from .wiring import build_service


def get_activation_status_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """GET /v1/tenants/{tenantId}/activation-status — C1 para u2-auth."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        return 200, svc.get_activation_status(ctx, store_id)

    return run_handler(event, "getTenantActivationStatus", action)


def get_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """GET /v1/tenants/{tenantId}/store — C2 (datos de tienda + estado operativo)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        return 200, svc.get_store_projection(ctx, store_id)

    return run_handler(event, "getStore", action)


def get_tax_config_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """GET /v1/tenants/{tenantId}/tax-config — C2 (resolución tributaria en cascada)."""
    svc = service or build_service()

    def action(ctx: AuthContext) -> tuple[int, dict[str, Any]]:
        store_id = path_param(event, "tenantId")
        query = event.get("queryStringParameters") or {}
        product_id = query.get("productId", "")
        category_id = query.get("categoryId")
        resolved = svc.resolve_tax_config(ctx, store_id, product_id, category_id)
        return 200, {
            "scope": resolved.scope.value,
            "scopeRef": resolved.scope_ref,
            "ratePercent": resolved.rate_percent,
            "isExempt": resolved.is_exempt,
            "effectiveRatePercent": resolved.effective_rate_percent,
        }

    return run_handler(event, "getTaxConfig", action)


def get_public_store_handler(
    event: dict[str, Any], _context: Any = None, *, service: Any | None = None
) -> dict[str, Any]:
    """GET /v1/storefront/{tenantSubdomain} — C9 proyección PÚBLICA (sin autenticación).

    No resuelve contexto de autorización: el tenant se identifica por el subdominio
    de la ruta. La respuesta solo contiene datos públicos (ningún dato de
    Subscription, administrativo ni PII).
    """
    svc = service or build_service()
    correlation_id = extract_correlation_id(event)
    request_id = (
        event.get("requestContext", {}).get("requestId") or correlation_id
    )

    from ..boundary.envelope import envelope_from_domain_error, error_envelope
    from ..domain.errors import DomainError
    from ..observability.logging import log_operation

    try:
        subdomain = path_param(event, "tenantSubdomain")
        store = svc.repository_get_store_by_subdomain(subdomain)
        if store is None:
            raise NotFoundError("Tienda no publicada o no encontrada.")
        projection = svc.get_public_projection(store)
        log_operation(
            operation="getPublicStore",
            result="success",
            correlation_id=correlation_id,
        )
        return http_response(200, projection)
    except DomainError as exc:
        status, body = envelope_from_domain_error(
            exc, request_id=request_id, correlation_id=correlation_id
        )
        log_operation(
            operation="getPublicStore",
            result="error",
            correlation_id=correlation_id,
            error_code=exc.code,
        )
        return http_response(status, body)
    except Exception:  # noqa: BLE001 - catch-all SOLO en el límite del handler
        log_operation(
            operation="getPublicStore",
            result="error",
            correlation_id=correlation_id,
            error_code="INTERNAL_ERROR",
        )
        body = error_envelope(
            code="INTERNAL_ERROR",
            message="Ocurrió un error interno al procesar la solicitud.",
            request_id=request_id,
            correlation_id=correlation_id,
        )
        return http_response(500, body)
