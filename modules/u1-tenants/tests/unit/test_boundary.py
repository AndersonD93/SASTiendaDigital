"""Pruebas del envelope de error uniforme y la validación Pydantic (Step 5)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError as PydanticValidationError
from u1_tenants.boundary.envelope import (
    envelope_from_domain_error,
    validation_error_envelope,
)
from u1_tenants.boundary.schemas import (
    ContactSchema,
    CreateStoreInput,
    TaxConfigInput,
    UpdateStoreInput,
)
from u1_tenants.domain.enums import TaxScope
from u1_tenants.domain.errors import ConflictError


def test_envelope_from_domain_error_maps_code_and_status():
    status, body = envelope_from_domain_error(
        ConflictError("conflicto", details=[{"field": "x", "reason": "y"}]),
        request_id="r1",
        correlation_id="c1",
    )
    assert status == 409
    assert body["error"]["code"] == "CONFLICT"
    assert body["error"]["details"] == [{"field": "x", "reason": "y"}]
    assert body["requestId"] == "r1"
    assert body["correlationId"] == "c1"


def test_validation_error_envelope_is_400():
    status, body = validation_error_envelope(
        [{"field": "email", "reason": "inválido"}],
        request_id="r1",
        correlation_id="c1",
    )
    assert status == 400
    assert body["error"]["code"] == "BAD_REQUEST"


def test_create_store_input_rejects_unsupported_currency():
    with pytest.raises(PydanticValidationError):
        CreateStoreInput(
            name="X",
            currency="XYZ",
            contact=ContactSchema(email="a@b.co"),
            registration_key="k1",
        )


def test_create_store_input_rejects_bad_email():
    with pytest.raises(PydanticValidationError):
        CreateStoreInput(
            name="X",
            currency="COP",
            contact=ContactSchema(email="not-an-email"),
            registration_key="k1",
        )


def test_create_store_input_rejects_bad_brand_color():
    with pytest.raises(PydanticValidationError):
        CreateStoreInput(
            name="X",
            currency="COP",
            contact=ContactSchema(email="a@b.co"),
            registration_key="k1",
            brand_colors={"primary": "red"},
        )


def test_create_store_input_accepts_valid_payload():
    data = CreateStoreInput(
        name="Tienda",
        currency="COP",
        contact=ContactSchema(email="a@b.co", phone="+57 3000000000"),
        registration_key="k1",
        brand_colors={"primary": "#aabbcc"},
    )
    assert data.currency == "COP"


def test_create_store_input_forbids_extra_fields():
    # extra='forbid' impide que un tenantId cuele por el cuerpo.
    with pytest.raises(PydanticValidationError):
        CreateStoreInput(
            name="X",
            currency="COP",
            contact=ContactSchema(email="a@b.co"),
            registration_key="k1",
            tenantId="t-evil",
        )


def test_update_store_input_optional_fields():
    data = UpdateStoreInput(name="Nuevo nombre")
    assert data.currency is None
    assert data.has_orders is None


def test_tax_config_input_rate_bounds():
    with pytest.raises(PydanticValidationError):
        TaxConfigInput(scope=TaxScope.PRODUCT, scope_ref="p1", rate_percent=120.0)
    valid = TaxConfigInput(scope=TaxScope.CATEGORY, scope_ref="c1", rate_percent=19.0)
    assert valid.is_exempt is False
