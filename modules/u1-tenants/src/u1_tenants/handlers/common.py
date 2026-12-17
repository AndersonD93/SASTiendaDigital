"""Utilidades compartidas por los handlers (resolución de contexto, mapeo de errores).

Un handler delgado sigue el patrón:
1. Resolver `correlationId` (conservar si llega válido, generar si no).
2. Resolver el contexto de autorización del authorizer (NUNCA del cuerpo).
3. Validar la entrada con Pydantic (400 si falla).
4. Invocar el caso de uso.
5. Mapear el resultado a 2xx, o cualquier `DomainError` al envelope uniforme.

No se tragan excepciones: un error inesperado se registra y se devuelve 500 con
un envelope genérico que NO revela detalles internos.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from ..boundary.context import AuthContext, reject_tenant_in_body, resolve_context
from ..boundary.envelope import (
    envelope_from_domain_error,
    error_envelope,
    validation_error_envelope,
)
from ..domain.errors import DomainError
from ..observability.logging import log_operation

# Encabezado estándar del contrato de tenant: correlationId para trazar.
_CORRELATION_HEADER = "x-correlation-id"


def extract_correlation_id(event: dict[str, Any]) -> str:
    """Conserva el correlationId entrante si es válido; genera uno si no (observability §1)."""
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    incoming = headers.get(_CORRELATION_HEADER)
    if isinstance(incoming, str) and incoming.strip():
        return incoming.strip()
    return str(uuid.uuid4())


def extract_authorizer_claims(event: dict[str, Any]) -> dict[str, object] | None:
    """Lee los claims resueltos por el JWT authorizer de API Gateway HTTP API (v2)."""
    authorizer = (
        event.get("requestContext", {}).get("authorizer", {}) if event else {}
    )
    jwt = authorizer.get("jwt", {}) if isinstance(authorizer, dict) else {}
    claims = jwt.get("claims") if isinstance(jwt, dict) else None
    if isinstance(claims, dict):
        return claims
    # Compatibilidad con un authorizer que exponga el contexto directo.
    return authorizer if isinstance(authorizer, dict) and authorizer else None


def build_context(event: dict[str, Any]) -> AuthContext:
    """Resuelve el AuthContext a partir del evento (contexto, nunca cuerpo)."""
    correlation_id = extract_correlation_id(event)
    claims = extract_authorizer_claims(event)
    return resolve_context(claims, correlation_id=correlation_id)


def parse_body(model: type[BaseModel], body: dict[str, Any] | None) -> BaseModel:
    """Valida el cuerpo con Pydantic; rechaza un tenantId en el cuerpo primero."""
    reject_tenant_in_body(body)
    return model.model_validate(body or {})


def http_response(status: int, body: dict[str, Any]) -> dict[str, Any]:
    """Construye la respuesta HTTP API (v2) con el cuerpo JSON-serializable."""
    return {"statusCode": status, "body": body}


def run_handler(
    event: dict[str, Any],
    operation: str,
    action: Callable[[AuthContext], tuple[int, dict[str, Any]]],
) -> dict[str, Any]:
    """Ejecuta el patrón de handler delgado con mapeo de errores y logging.

    `action` recibe el contexto ya resuelto y devuelve (status, body). Cualquier
    `DomainError` se mapea al envelope uniforme; un fallo de validación Pydantic a
    400; un error inesperado a 500 sin filtrar detalles internos.
    """
    correlation_id = extract_correlation_id(event)
    request_id = (
        event.get("requestContext", {}).get("requestId")
        if event
        else None
    ) or str(uuid.uuid4())

    try:
        ctx = build_context(event)
        status, body = action(ctx)
        log_operation(
            operation=operation,
            result="success" if status < 400 else "error",
            correlation_id=ctx.correlation_id,
            tenant_id=ctx.tenant_id,
        )
        return http_response(status, body)
    except PydanticValidationError as exc:
        details = [
            {"field": ".".join(str(p) for p in err["loc"]), "reason": err["msg"]}
            for err in exc.errors()
        ]
        status, body = validation_error_envelope(
            details, request_id=request_id, correlation_id=correlation_id
        )
        log_operation(
            operation=operation,
            result="error",
            correlation_id=correlation_id,
            error_code="BAD_REQUEST",
            level=logging.WARNING,
        )
        return http_response(status, body)
    except DomainError as exc:
        status, body = envelope_from_domain_error(
            exc, request_id=request_id, correlation_id=correlation_id
        )
        log_operation(
            operation=operation,
            result="denied" if status in (401, 403) else "error",
            correlation_id=correlation_id,
            error_code=exc.code,
            level=logging.WARNING,
        )
        return http_response(status, body)
    except Exception:  # noqa: BLE001 - catch-all SOLO en el límite del handler
        log_operation(
            operation=operation,
            result="error",
            correlation_id=correlation_id,
            error_code="INTERNAL_ERROR",
            level=logging.ERROR,
        )
        body = error_envelope(
            code="INTERNAL_ERROR",
            message="Ocurrió un error interno al procesar la solicitud.",
            request_id=request_id,
            correlation_id=correlation_id,
        )
        return http_response(500, body)


def path_param(event: dict[str, Any], name: str) -> str:
    """Lee un parámetro de ruta obligatorio."""
    params = event.get("pathParameters") or {}
    value = params.get(name)
    if not value:
        raise DomainError(f"Falta el parámetro de ruta '{name}'.")
    return value
