"""Pruebas del MÓDULO CRÍTICO de resolución de contexto (R3, test-alongside).

Cobertura de ramas reforzada: el tenantId SIEMPRE del contexto, nunca del cuerpo;
autorización por operación falla cerrado; aislamiento cross-tenant denegado.
"""

from __future__ import annotations

import pytest
from u1_tenants.boundary.context import (
    reject_tenant_in_body,
    require_owner_admin_for_tenant,
    require_super_admin,
    resolve_context,
)
from u1_tenants.domain.enums import Role
from u1_tenants.domain.errors import ForbiddenError, UnauthorizedError


def test_given_valid_claims_when_resolve_then_context_built():
    ctx = resolve_context(
        {"sub": "u1", "role": "owner_admin", "tenantId": "t1"},
        correlation_id="c1",
    )
    assert ctx.identity == "u1"
    assert ctx.role == Role.OWNER_ADMIN
    assert ctx.tenant_id == "t1"


def test_given_no_claims_when_resolve_then_unauthorized():
    with pytest.raises(UnauthorizedError):
        resolve_context(None, correlation_id="c1")


def test_given_missing_identity_when_resolve_then_unauthorized():
    with pytest.raises(UnauthorizedError):
        resolve_context({"role": "owner_admin"}, correlation_id="c1")


def test_given_missing_role_when_resolve_then_forbidden():
    with pytest.raises(ForbiddenError):
        resolve_context({"sub": "u1"}, correlation_id="c1")


def test_given_unknown_role_when_resolve_then_forbidden_fail_closed():
    with pytest.raises(ForbiddenError):
        resolve_context(
            {"sub": "u1", "role": "hacker", "tenantId": "t1"}, correlation_id="c1"
        )


# --- Invariante: tenantId nunca del cuerpo (R3) ---


def test_given_tenant_in_body_when_rejected_then_forbidden():
    with pytest.raises(ForbiddenError):
        reject_tenant_in_body({"tenantId": "t-evil", "name": "x"})


def test_given_no_tenant_in_body_when_rejected_then_passes():
    reject_tenant_in_body({"name": "x"})
    reject_tenant_in_body({"tenantId": ""})
    reject_tenant_in_body(None)


# --- Autorización por operación ---


def test_require_super_admin_passes_for_super_admin():
    ctx = resolve_context({"sub": "sa", "role": "super_admin"}, correlation_id="c1")
    require_super_admin(ctx)


def test_require_super_admin_rejects_owner():
    ctx = resolve_context(
        {"sub": "o", "role": "owner_admin", "tenantId": "t1"}, correlation_id="c1"
    )
    with pytest.raises(ForbiddenError):
        require_super_admin(ctx)


def test_owner_admin_allowed_on_own_tenant():
    ctx = resolve_context(
        {"sub": "o", "role": "owner_admin", "tenantId": "t1"}, correlation_id="c1"
    )
    require_owner_admin_for_tenant(ctx, "t1")


def test_owner_admin_denied_cross_tenant():
    # R3: owner_admin del tenant A no opera sobre el tenant B por ninguna ruta.
    ctx = resolve_context(
        {"sub": "o", "role": "owner_admin", "tenantId": "A"}, correlation_id="c1"
    )
    with pytest.raises(ForbiddenError):
        require_owner_admin_for_tenant(ctx, "B")


def test_super_admin_allowed_cross_tenant():
    ctx = resolve_context({"sub": "sa", "role": "super_admin"}, correlation_id="c1")
    require_owner_admin_for_tenant(ctx, "any-tenant")


def test_owner_admin_without_tenant_is_forbidden():
    ctx = resolve_context(
        {"sub": "o", "role": "owner_admin"}, correlation_id="c1"
    )
    with pytest.raises(ForbiddenError):
        require_owner_admin_for_tenant(ctx, "B")
