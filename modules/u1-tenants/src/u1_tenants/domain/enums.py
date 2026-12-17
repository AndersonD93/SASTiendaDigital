"""Enumeraciones de dominio de u1-tenants (valores de la fuente de verdad `entities.md`)."""

from __future__ import annotations

from enum import StrEnum


class ActivationState(StrEnum):
    """Estado de activación del tenant (máquina de estado BR1.x)."""

    PENDING_ACTIVATION = "pending_activation"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class PublicationState(StrEnum):
    """Estado de publicación de la tienda (máquina de estado BR2.x)."""

    UNPUBLISHED = "unpublished"
    PUBLISHED = "published"


class SubscriptionPlan(StrEnum):
    """Catálogo fijo de planes (BR5.4)."""

    FREE = "free"
    BASIC = "basic"
    PRO = "pro"


class PaymentStatus(StrEnum):
    """Estado de pago informativo de la suscripción (BR5.3)."""

    CURRENT = "current"
    OVERDUE = "overdue"


class TaxScope(StrEnum):
    """Nivel de aplicación de una configuración tributaria (BR4.1)."""

    PRODUCT = "product"
    CATEGORY = "category"


class Role(StrEnum):
    """Roles relevantes para la autorización en el límite (ADR-008)."""

    OWNER_ADMIN = "owner_admin"
    SUPER_ADMIN = "super_admin"
