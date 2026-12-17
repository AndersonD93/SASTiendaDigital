"""Pruebas de los handlers delgados (Step 8): contexto, mapeo de envelope, status."""

from __future__ import annotations

import pytest
from u1_tenants.handlers import contract_reads, store_mgmt, superadmin_ops
from u1_tenants.usecases.service import TenantService

from ..conftest import make_create_input


@pytest.fixture
def service(repository, audit) -> TenantService:
    return TenantService(repository, audit)


def _event(
    *,
    role: str | None = None,
    tenant_id: str | None = None,
    path: dict | None = None,
    body: dict | None = None,
    query: dict | None = None,
) -> dict:
    claims: dict[str, object] = {}
    if role:
        claims = {"sub": "user-1", "role": role}
        if tenant_id:
            claims["tenantId"] = tenant_id
    return {
        "headers": {"x-correlation-id": "corr-test"},
        "requestContext": {
            "requestId": "req-1",
            "authorizer": {"jwt": {"claims": claims}} if claims else {},
        },
        "pathParameters": path or {},
        "queryStringParameters": query or {},
        "body": body,
    }


def test_create_store_handler_returns_201(service, super_admin_ctx):
    data = make_create_input()
    event = _event(
        role="super_admin",
        body={
            "name": data.name,
            "currency": "COP",
            "contact": {"email": "a@b.co"},
            "registration_key": "k-handler-1",
        },
    )
    response = superadmin_ops.create_store_handler(event, service=service)
    assert response["statusCode"] == 201
    assert response["body"]["subdomain"]


def test_create_store_handler_without_auth_is_401(service):
    event = _event(body={"name": "X", "currency": "COP"})
    response = superadmin_ops.create_store_handler(event, service=service)
    assert response["statusCode"] == 401
    assert response["body"]["error"]["code"] == "UNAUTHORIZED"


def test_create_store_handler_bad_body_is_400(service):
    event = _event(role="super_admin", body={"name": "X", "currency": "ZZZ"})
    response = superadmin_ops.create_store_handler(event, service=service)
    assert response["statusCode"] == 400
    assert response["body"]["error"]["code"] == "BAD_REQUEST"


def test_create_store_handler_rejects_tenant_in_body_403(service):
    event = _event(
        role="super_admin",
        body={
            "name": "X",
            "currency": "COP",
            "contact": {"email": "a@b.co"},
            "registration_key": "k-1",
            "tenantId": "t-evil",
        },
    )
    response = superadmin_ops.create_store_handler(event, service=service)
    assert response["statusCode"] == 403


def test_activate_handler_flow(service):
    create = superadmin_ops.create_store_handler(
        _event(
            role="super_admin",
            body={
                "name": "Tienda A",
                "currency": "COP",
                "contact": {"email": "a@b.co"},
                "registration_key": "k-act",
            },
        ),
        service=service,
    )
    store_id = create["body"]["storeId"]
    response = superadmin_ops.activate_store_handler(
        _event(role="super_admin", path={"storeId": store_id}), service=service
    )
    assert response["statusCode"] == 200
    assert response["body"]["activationState"] == "active"


def test_public_store_handler_no_auth_required(service):
    superadmin_ops.create_store_handler(
        _event(
            role="super_admin",
            body={
                "name": "Publica",
                "currency": "COP",
                "contact": {"email": "a@b.co"},
                "registration_key": "k-pub",
            },
        ),
        service=service,
    )
    response = contract_reads.get_public_store_handler(
        _event(path={"tenantSubdomain": "publica"}), service=service
    )
    assert response["statusCode"] == 200
    assert "plan" not in response["body"]


def test_public_store_handler_unknown_subdomain_404(service):
    response = contract_reads.get_public_store_handler(
        _event(path={"tenantSubdomain": "no-existe"}), service=service
    )
    assert response["statusCode"] == 404


def test_update_store_handler_owner_scope(service):
    create = superadmin_ops.create_store_handler(
        _event(
            role="super_admin",
            body={
                "name": "Tienda B",
                "currency": "COP",
                "contact": {"email": "a@b.co"},
                "registration_key": "k-upd",
            },
        ),
        service=service,
    )
    store_id = create["body"]["storeId"]
    response = store_mgmt.update_store_handler(
        _event(
            role="owner_admin",
            tenant_id=store_id,
            path={"tenantId": store_id},
            body={"name": "Renombrada"},
        ),
        service=service,
    )
    assert response["statusCode"] == 200
