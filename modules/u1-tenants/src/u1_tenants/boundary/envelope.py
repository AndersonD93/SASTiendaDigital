"""Envelope de error uniforme y mapeo a códigos HTTP (team Code Style).

Forma del sobre (idéntico desde la primera Lambda, contrato cruzado entre
unidades):

    {
      "error": {
        "code": "<máquina>",
        "message": "<humano>",
        "details": [ { "field": "...", "reason": "..." } ]
      },
      "requestId": "...",
      "correlationId": "..."
    }

El mapeo HTTP lo aporta cada error tipado de dominio (`http_status`). La
validación Pydantic (400) se traduce aquí a la misma forma.
"""

from __future__ import annotations

from typing import Any

from ..domain.errors import DomainError


def error_envelope(
    *,
    code: str,
    message: str,
    request_id: str,
    correlation_id: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Construye el cuerpo del envelope de error uniforme."""
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
        },
        "requestId": request_id,
        "correlationId": correlation_id,
    }


def envelope_from_domain_error(
    exc: DomainError,
    *,
    request_id: str,
    correlation_id: str,
) -> tuple[int, dict[str, Any]]:
    """Mapea un error de dominio tipado a (status HTTP, cuerpo envelope)."""
    body = error_envelope(
        code=exc.code,
        message=exc.message,
        request_id=request_id,
        correlation_id=correlation_id,
        details=exc.details,
    )
    return exc.http_status, body


def validation_error_envelope(
    details: list[dict[str, str]],
    *,
    request_id: str,
    correlation_id: str,
) -> tuple[int, dict[str, Any]]:
    """Construye el envelope para un fallo de validación de sintaxis (HTTP 400)."""
    body = error_envelope(
        code="BAD_REQUEST",
        message="Una o más entradas no superaron la validación.",
        request_id=request_id,
        correlation_id=correlation_id,
        details=details,
    )
    return 400, body
