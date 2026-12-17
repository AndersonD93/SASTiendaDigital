"""Esquemas Pydantic de validación en el límite (BR7.1).

Validan estructura, tipos y campos obligatorios de la entrada y la convierten a
tipo de dominio una sola vez. El `tenantId` NO aparece en estos esquemas de
cuerpo: se resuelve del contexto (ver `context.py`). Las validaciones corren en
backend, no solo en la UI.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..domain.enums import PaymentStatus, SubscriptionPlan, TaxScope

# Conjunto soportado ISO-4217 en el piloto (COP prioritario). Ampliable en diseño.
SUPPORTED_CURRENCIES = frozenset({"COP", "USD", "EUR", "MXN"})

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ContactSchema(BaseModel):
    """Datos de contacto de la tienda con formato validado (BR7.1)."""

    model_config = ConfigDict(extra="forbid")

    email: str
    phone: str | None = None

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        if not _EMAIL.match(value):
            raise ValueError("El email de contacto no tiene un formato válido.")
        return value


class CreateStoreInput(BaseModel):
    """Entrada de creación de tienda (operación global del super-admin, C15)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    currency: str
    contact: ContactSchema
    logo_ref: str | None = None
    brand_colors: dict[str, str] | None = None
    # Clave de idempotencia del registro (BR8.2); la fija la coordinación.
    registration_key: str = Field(min_length=1, max_length=200)

    @field_validator("currency")
    @classmethod
    def _supported_currency(cls, value: str) -> str:
        if value not in SUPPORTED_CURRENCIES:
            raise ValueError(
                f"Moneda no soportada: {value} (soportadas: {sorted(SUPPORTED_CURRENCIES)})."
            )
        return value

    @field_validator("brand_colors")
    @classmethod
    def _valid_colors(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return value
        for token, color in value.items():
            if not _HEX_COLOR.match(color):
                raise ValueError(
                    f"El color '{token}' no tiene formato hex válido (#RRGGBB): {color}."
                )
        return value


class UpdateStoreInput(BaseModel):
    """Entrada de actualización de configuración básica (US1.2)."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    currency: str | None = None
    contact: ContactSchema | None = None
    logo_ref: str | None = None
    brand_colors: dict[str, str] | None = None
    # Señal 'hasOrders' resuelta por la coordinación (BR7.2); None => bloquear moneda.
    has_orders: bool | None = None

    @field_validator("currency")
    @classmethod
    def _supported_currency(cls, value: str | None) -> str | None:
        if value is not None and value not in SUPPORTED_CURRENCIES:
            raise ValueError(
                f"Moneda no soportada: {value} (soportadas: {sorted(SUPPORTED_CURRENCIES)})."
            )
        return value

    @field_validator("brand_colors")
    @classmethod
    def _valid_colors(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return value
        for token, color in value.items():
            if not _HEX_COLOR.match(color):
                raise ValueError(
                    f"El color '{token}' no tiene formato hex válido (#RRGGBB): {color}."
                )
        return value


class RegisterSubscriptionInput(BaseModel):
    """Entrada de registro/actualización de suscripción (super-admin, BR5.x)."""

    model_config = ConfigDict(extra="forbid")

    plan: SubscriptionPlan
    payment_status: PaymentStatus


class TaxConfigInput(BaseModel):
    """Entrada para crear/actualizar una regla tributaria (BR4.5)."""

    model_config = ConfigDict(extra="forbid")

    scope: TaxScope
    scope_ref: str = Field(min_length=1)
    rate_percent: float = Field(ge=0, le=100)
    is_exempt: bool = False
