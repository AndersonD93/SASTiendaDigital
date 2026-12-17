"""Resolución y validación del contexto de autorización (MÓDULO CRÍTICO R3).

Defensa en profundidad (security-design §1): el contexto —identidad, rol y
tenantId— lo entrega el authorizer ya resuelto y SE TOMA DEL CONTEXTO, nunca del
cuerpo de la solicitud (BR6.3, ADR-008). Aquí se valida estructuralmente ese
contexto y se expone la autorización por operación (owner_admin de su propio
tenant; super_admin para operaciones globales). Falla cerrado.

El aislamiento multi-tenant (R3) es un invariante de seguridad: un `owner_admin`
del tenant A no puede operar sobre recursos del tenant B por ninguna ruta.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.enums import Role
from ..domain.errors import ForbiddenError, UnauthorizedError

# Clave del cuerpo que NUNCA debe usarse como fuente de autoridad del tenant.
_TENANT_BODY_KEY = "tenantId"


@dataclass(frozen=True)
class AuthContext:
    """Contexto de autorización resuelto en el límite (inmutable).

    Se construye a partir de lo que entrega el authorizer (p. ej. claims JWT ya
    validados por API Gateway). No se construye a partir de valores del cliente
    presentes en el cuerpo.
    """

    identity: str
    role: Role
    tenant_id: str | None
    correlation_id: str

    def requires_tenant(self) -> str:
        """Devuelve el tenantId del contexto o falla cerrado si no está presente."""
        if not self.tenant_id:
            raise ForbiddenError(
                "El contexto no tiene un tenantId para una operación con alcance de tenant."
            )
        return self.tenant_id


def resolve_context(
    authorizer_claims: dict[str, object] | None,
    *,
    correlation_id: str,
) -> AuthContext:
    """Construye el AuthContext a partir de los claims resueltos por el authorizer.

    Falla cerrado: sin claims válidos no se construye contexto (401). El rol debe
    pertenecer al conjunto conocido; cualquier otro valor se rechaza.
    """
    if not authorizer_claims:
        raise UnauthorizedError("Falta el contexto de autorización resuelto.")

    identity = _read_str(authorizer_claims, "sub") or _read_str(
        authorizer_claims, "identity"
    )
    role_raw = _read_str(authorizer_claims, "role")
    tenant_raw = _read_str(authorizer_claims, "tenantId")

    if not identity:
        raise UnauthorizedError("El contexto no identifica al principal.")
    if not role_raw:
        raise ForbiddenError("El contexto no trae un rol de autorización.")

    try:
        role = Role(role_raw)
    except ValueError as exc:
        # Rol desconocido → falla cerrado (no se infiere un rol por defecto).
        raise ForbiddenError(f"Rol de autorización no reconocido: {role_raw}.") from exc

    return AuthContext(
        identity=identity,
        role=role,
        tenant_id=tenant_raw or None,
        correlation_id=correlation_id,
    )


def _read_str(claims: dict[str, object], key: str) -> str | None:
    """Lee un claim como string si existe y no está vacío."""
    value = claims.get(key)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def reject_tenant_in_body(body: dict[str, object] | None) -> None:
    """Rechaza explícitamente un `tenantId` presente en el cuerpo (invariante R3).

    El tenant SIEMPRE se resuelve desde el contexto. Un `tenantId` en el cuerpo es
    un intento de suplantar el alcance de tenant y se rechaza con 403.
    """
    if body and _TENANT_BODY_KEY in body and body.get(_TENANT_BODY_KEY) not in (None, ""):
        raise ForbiddenError(
            "El tenantId no se acepta desde el cuerpo; se resuelve del contexto.",
            details=[
                {
                    "field": _TENANT_BODY_KEY,
                    "reason": "Fuente de autoridad inválida (debe venir del contexto).",
                }
            ],
        )


def require_super_admin(ctx: AuthContext) -> None:
    """Autoriza una operación global del super-admin (BR1.2/BR5.1). Falla cerrado."""
    if ctx.role != Role.SUPER_ADMIN:
        raise ForbiddenError("La operación requiere el rol super_admin.")


def require_owner_admin_for_tenant(ctx: AuthContext, target_tenant_id: str) -> None:
    """Autoriza una operación de owner_admin sobre SU PROPIO tenant (R3, BR6.3).

    Un owner_admin solo opera sobre su tenant; cualquier acceso cross-tenant por
    parte de un owner_admin se deniega (aislamiento multi-tenant). El super_admin
    sí puede operar cross-tenant (sus operaciones quedan auditadas).
    """
    if ctx.role == Role.SUPER_ADMIN:
        return
    if ctx.role != Role.OWNER_ADMIN:
        raise ForbiddenError("La operación requiere el rol owner_admin.")

    effective_tenant = ctx.requires_tenant()
    if effective_tenant != target_tenant_id:
        # Acceso cross-tenant de un owner_admin → denegación sistemática (R3).
        raise ForbiddenError(
            "Acceso cross-tenant denegado: el recurso no pertenece a su tenant."
        )
