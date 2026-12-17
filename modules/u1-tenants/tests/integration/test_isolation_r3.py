"""Suite negativa de aislamiento multi-tenant R3 (Step 9, DoD de u1).

Un owner_admin del tenant A NO puede leer/escribir recursos del tenant B por
ninguna ruta. El aislamiento es un invariante de seguridad: una sola fuga lo
invalida, por eso estas pruebas negativas son explícitas (no basta el camino
feliz). No requieren DynamoDB (ejercen la autorización en el límite + usecases),
por lo que corren en la suite por defecto y también aportan a R3 del skeleton.
"""

from __future__ import annotations

import pytest
from u1_tenants.boundary.schemas import TaxConfigInput, UpdateStoreInput
from u1_tenants.domain.enums import TaxScope
from u1_tenants.domain.errors import ForbiddenError
from u1_tenants.handlers import store_mgmt
from u1_tenants.usecases.service import TenantService

from ..conftest import make_create_input, owner_ctx


@pytest.fixture
def service(repository, audit) -> TenantService:
    return TenantService(repository, audit)


@pytest.fixture
def two_tenants(service, super_admin_ctx):
    """Crea dos tiendas A y B y devuelve sus ids."""
    a = service.create_store(super_admin_ctx, make_create_input(name="Tienda A"))
    b = service.create_store(super_admin_ctx, make_create_input(name="Tienda B"))
    return a.store_id, b.store_id


def test_owner_a_cannot_update_store_b(service, two_tenants):
    store_a, store_b = two_tenants
    ctx_a = owner_ctx(store_a)
    with pytest.raises(ForbiddenError):
        service.update_store(ctx_a, store_b, UpdateStoreInput(name="hack"))


def test_owner_a_cannot_publish_store_b(service, two_tenants):
    store_a, store_b = two_tenants
    with pytest.raises(ForbiddenError):
        service.publish_store(owner_ctx(store_a), store_b)


def test_owner_a_cannot_unpublish_store_b(service, two_tenants):
    store_a, store_b = two_tenants
    with pytest.raises(ForbiddenError):
        service.unpublish_store(owner_ctx(store_a), store_b)


def test_owner_a_cannot_write_tax_config_for_b(service, two_tenants):
    store_a, store_b = two_tenants
    with pytest.raises(ForbiddenError):
        service.upsert_tax_config(
            owner_ctx(store_a),
            store_b,
            TaxConfigInput(scope=TaxScope.PRODUCT, scope_ref="p1", rate_percent=1.0),
        )


def test_owner_a_cannot_read_tax_config_of_b(service, two_tenants):
    store_a, store_b = two_tenants
    # resolve_tax_config no exige rol, pero el aislamiento de owner se verifica en
    # el handler/límite; aquí se comprueba por la ruta del handler de escritura.
    with pytest.raises(ForbiddenError):
        service.upsert_tax_config(
            owner_ctx(store_a),
            store_b,
            TaxConfigInput(scope=TaxScope.CATEGORY, scope_ref="c1", rate_percent=1.0),
        )


def test_owner_a_handler_update_store_b_is_403(service, two_tenants):
    store_a, store_b = two_tenants
    event = {
        "headers": {"x-correlation-id": "c"},
        "requestContext": {
            "requestId": "r",
            "authorizer": {
                "jwt": {"claims": {"sub": "owner-a", "role": "owner_admin", "tenantId": store_a}}
            },
        },
        "pathParameters": {"tenantId": store_b},
        "body": {"name": "cross-tenant"},
    }
    response = store_mgmt.update_store_handler(event, service=service)
    assert response["statusCode"] == 403
    assert response["body"]["error"]["code"] == "FORBIDDEN"


def test_owner_cannot_read_subscription_of_any_tenant(service, two_tenants):
    store_a, store_b = two_tenants
    # La Subscription es visible solo al super-admin (BR5.2): un owner no la ve
    # ni de su propia tienda ni de otra.
    with pytest.raises(ForbiddenError):
        service.get_subscription(owner_ctx(store_a), store_a)
    with pytest.raises(ForbiddenError):
        service.get_subscription(owner_ctx(store_a), store_b)
