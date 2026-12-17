"""Entidades de dominio de u1-tenants (fuente de verdad: `entities.md`).

Son dataclasses puras (sin dependencia de AWS ni de Pydantic). La validación
estructural de la entrada se hace en el límite (boundary/) con Pydantic; estas
entidades representan el estado ya validado del dominio.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .enums import (
    ActivationState,
    PaymentStatus,
    PublicationState,
    SubscriptionPlan,
    TaxScope,
)


@dataclass
class Store:
    """Raíz de agregado de la unidad: la tienda (tenant).

    Mantiene identidad pública (subdominio inmutable), configuración de marca,
    moneda y las dos máquinas de estado independientes (activación y publicación).
    """

    store_id: str
    subdomain: str
    name: str
    currency: str
    contact: dict[str, str]
    activation_state: ActivationState = ActivationState.PENDING_ACTIVATION
    publication_state: PublicationState = PublicationState.UNPUBLISHED
    logo_ref: str | None = None
    brand_colors: dict[str, str] | None = None
    activated_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def operational(self) -> bool:
        """Indicador derivado expuesto por C2/C9 (BR2.4).

        operational = (activationState=active AND publicationState=published).
        El consumidor público lo usa para decidir si opera la tienda; usa
        `activation_state` para el aviso coherente cuando está suspendida.
        """
        return (
            self.activation_state == ActivationState.ACTIVE
            and self.publication_state == PublicationState.PUBLISHED
        )


@dataclass
class Subscription:
    """Suscripción manual de la tienda, gestionada solo por el super-admin (BR5.x).

    Relación 1—1 con Store (misma `store_id`). Visible solo al super-admin.
    """

    store_id: str
    plan: SubscriptionPlan
    payment_status: PaymentStatus
    updated_at: datetime | None = None


@dataclass
class TaxConfig:
    """Configuración tributaria con alcance de producto o categoría (BR4.x).

    `scope_ref` referencia por id a un Product/Category propiedad de u3-catalog
    (sin acoplamiento de almacenamiento).
    """

    tax_config_id: str
    store_id: str
    scope: TaxScope
    scope_ref: str
    rate_percent: float
    is_exempt: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def effective_rate_percent(self) -> float:
        """Tasa efectiva de cálculo: 0% si la regla es de exención (BR4.2)."""
        return 0.0 if self.is_exempt else self.rate_percent


@dataclass
class ResolvedTax:
    """Resultado de la resolución tributaria en cascada para una línea (BR4.1)."""

    scope: TaxScope
    scope_ref: str
    rate_percent: float
    is_exempt: bool
    effective_rate_percent: float = field(default=0.0)
