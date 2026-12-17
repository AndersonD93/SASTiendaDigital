"""Errores tipados de dominio para u1-tenants.

Cada error de negocio esperado se modela como un tipo explícito con un `code`
legible por máquina y un `http_status` sugerido, para que el límite (handlers)
lo mapee de forma determinista al envelope de error uniforme sin tragar
excepciones en silencio (team Code Style: errores tipados + fail-fast).

El mapeo de códigos sigue el acordado por el equipo:
400 validación de sintaxis, 401/403 auth/permisos, 404 no encontrado,
409 conflicto de estado, 422 regla de negocio.
"""

from __future__ import annotations


class DomainError(Exception):
    """Error base de dominio con código estable y estado HTTP sugerido.

    `details` permite acompañar el error con una lista de detalles por campo,
    que el envelope de error uniforme expone en `error.details[]`.
    """

    code: str = "DOMAIN_ERROR"
    http_status: int = 422

    def __init__(
        self,
        message: str,
        *,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details: list[dict[str, str]] = details or []


class ValidationError(DomainError):
    """Validación de dominio fallida (campo inválido o faltante). HTTP 422."""

    code = "VALIDATION_FAILED"
    http_status = 422


class NotFoundError(DomainError):
    """Recurso no encontrado (p. ej. Store inexistente). HTTP 404."""

    code = "NOT_FOUND"
    http_status = 404


class UnauthorizedError(DomainError):
    """Credenciales ausentes o inválidas (no autenticado). HTTP 401."""

    code = "UNAUTHORIZED"
    http_status = 401


class ForbiddenError(DomainError):
    """Autenticado pero sin permiso para la operación o fuera de su tenant. HTTP 403."""

    code = "FORBIDDEN"
    http_status = 403


class ConflictError(DomainError):
    """Conflicto de estado (transición inválida, moneda bloqueada, colisión). HTTP 409."""

    code = "CONFLICT"
    http_status = 409


class InvalidStateTransitionError(ConflictError):
    """Transición de máquina de estado no permitida (BR1.3 / BR2.2)."""

    code = "INVALID_STATE_TRANSITION"


class CurrencyLockedError(ConflictError):
    """Cambio de moneda bloqueado por existencia de órdenes (BR7.2)."""

    code = "CURRENCY_LOCKED"


class SubdomainCollisionError(ConflictError):
    """Colisión de subdominio no resuelta tras agotar los reintentos (BR3.3)."""

    code = "SUBDOMAIN_RESERVATION_EXHAUSTED"


class TaxConfigResolutionError(DomainError):
    """No existe regla tributaria aplicable; es un error de configuración (BR4.3/BR4.4).

    HTTP 422: bloquea publicación y checkout hasta que el Owner/Admin la complete.
    """

    code = "TAX_CONFIG_MISSING"
    http_status = 422
