"""Servicio de casos de uso de u1-tenants.

Reúne las operaciones del agregado Tenant sobre el puerto de repositorio. Cada
operación global del super-admin se audita (BR6.1). Las lecturas por contrato
(C1/C2/C9) aplican el límite de exposición: C9 nunca expone Subscription/admin/PII.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from ..boundary.context import (
    AuthContext,
    require_owner_admin_for_tenant,
    require_super_admin,
)
from ..boundary.schemas import (
    CreateStoreInput,
    RegisterSubscriptionInput,
    TaxConfigInput,
    UpdateStoreInput,
)
from ..domain import rules
from ..domain.entities import ResolvedTax, Store, Subscription, TaxConfig
from ..domain.enums import ActivationState, PublicationState, TaxScope
from ..domain.errors import NotFoundError
from ..domain.subdomain import candidate_for_attempt, normalize_slug
from ..observability.audit import AuditEvent, AuditLogger
from ..repository.port import TenantRepository

# Reintentos máximos de generación de candidato de subdominio ante colisión (BR3.3).
MAX_SUBDOMAIN_ATTEMPTS = 10


def _utcnow() -> datetime:
    return datetime.now(tz=UTC)


class TenantService:
    """Casos de uso de u1-tenants."""

    def __init__(
        self,
        repository: TenantRepository,
        audit: AuditLogger,
        *,
        default_plan: str = "free",
        default_payment_status: str = "current",
    ) -> None:
        self._repo = repository
        self._audit = audit
        # Valores iniciales de Subscription (OQ-SUB-1, asunción de diseño a confirmar).
        # Inyectables para no fijarlos por defecto sin señal explícita.
        self._default_plan = default_plan
        self._default_payment_status = default_payment_status

    # --- LC1 / LC2: escrituras ------------------------------------------

    def create_store(self, ctx: AuthContext, data: CreateStoreInput) -> Store:
        """Crea la Store (operación global del super-admin, C15). u1 NO crea identidad.

        Deriva el slug del nombre (BR3.1), reserva atómicamente el subdominio
        (BR3.2) y, ante colisión, genera candidatos con sufijo hasta agotar los
        reintentos (BR3.3). Crea la Subscription asociada (OQ-SUB-1). Audita (BR6.1).
        """
        require_super_admin(ctx)

        base_slug = normalize_slug(data.name)
        store_id = str(uuid.uuid4())

        from ..domain.enums import PaymentStatus, SubscriptionPlan

        subscription = Subscription(
            store_id=store_id,
            plan=SubscriptionPlan(self._default_plan),
            payment_status=PaymentStatus(self._default_payment_status),
        )

        last_error: Exception | None = None
        for attempt in range(MAX_SUBDOMAIN_ATTEMPTS):
            candidate = candidate_for_attempt(base_slug, attempt)
            store = Store(
                store_id=store_id,
                subdomain=candidate,
                name=data.name,
                currency=data.currency,
                contact=data.contact.model_dump(exclude_none=True),
                logo_ref=data.logo_ref,
                brand_colors=data.brand_colors,
                activation_state=ActivationState.PENDING_ACTIVATION,
                publication_state=PublicationState.UNPUBLISHED,
            )
            try:
                created = self._repo.create_store_atomic(
                    store, subscription, registration_key=data.registration_key
                )
                self._audit.record(
                    AuditEvent(
                        actor=ctx.identity,
                        action="createStore",
                        store_id=created.store_id,
                        result="success",
                        correlation_id=ctx.correlation_id,
                        new_value=created.subdomain,
                    )
                )
                return created
            except Exception as exc:  # noqa: BLE001 - se re-clasifica por tipo
                from ..domain.errors import SubdomainCollisionError

                if isinstance(exc, SubdomainCollisionError):
                    last_error = exc
                    continue
                raise

        # Agotados los reintentos: error controlado (BR3.3), sin tienda incompleta.
        self._audit.record(
            AuditEvent(
                actor=ctx.identity,
                action="createStore",
                store_id=store_id,
                result="error",
                correlation_id=ctx.correlation_id,
            )
        )
        from ..domain.errors import SubdomainCollisionError

        raise SubdomainCollisionError(
            "No se pudo reservar un subdominio único tras varios intentos; reintente el registro."
        ) from last_error

    def update_store(
        self, ctx: AuthContext, store_id: str, data: UpdateStoreInput
    ) -> Store:
        """Actualiza la configuración básica (US1.2). owner_admin de su propio tenant.

        La moneda es inmutable si la tienda tiene órdenes (BR7.2): la señal
        `has_orders` la aporta la coordinación; si falta, u1 bloquea el cambio.
        El subdominio es inmutable (BR3.4): no se acepta en la entrada.
        """
        require_owner_admin_for_tenant(ctx, store_id)
        store = self._load_store(store_id)

        if data.currency is not None and data.currency != store.currency:
            rules.assert_currency_change_allowed(store, data.has_orders)
            store.currency = data.currency

        if data.name is not None:
            store.name = data.name
        if data.contact is not None:
            store.contact = data.contact.model_dump(exclude_none=True)
        if data.logo_ref is not None:
            store.logo_ref = data.logo_ref
        if data.brand_colors is not None:
            store.brand_colors = data.brand_colors

        return self._repo.save_store(store)

    def publish_store(self, ctx: AuthContext, store_id: str) -> Store:
        """Publica la tienda (US3.2 parte u1). Valida que esté active (BR2.2)."""
        require_owner_admin_for_tenant(ctx, store_id)
        store = self._load_store(store_id)
        rules.assert_can_publish(store)
        store.publication_state = PublicationState.PUBLISHED
        return self._repo.save_store(store)

    def unpublish_store(self, ctx: AuthContext, store_id: str) -> Store:
        """Despublica la tienda (owner_admin)."""
        require_owner_admin_for_tenant(ctx, store_id)
        store = self._load_store(store_id)
        store.publication_state = PublicationState.UNPUBLISHED
        return self._repo.save_store(store)

    def activate_store(self, ctx: AuthContext, store_id: str) -> Store:
        """Activa la tienda (super-admin, BR1.x). Persiste activatedAt (NFR9.1)."""
        return self._transition_activation(
            ctx, store_id, ActivationState.ACTIVE, action="activate"
        )

    def suspend_store(self, ctx: AuthContext, store_id: str) -> Store:
        """Suspende la tienda (super-admin, BR1.3)."""
        return self._transition_activation(
            ctx, store_id, ActivationState.SUSPENDED, action="suspend"
        )

    def reactivate_store(self, ctx: AuthContext, store_id: str) -> Store:
        """Reactiva la tienda (super-admin); conserva publicationState (BR1.5)."""
        return self._transition_activation(
            ctx, store_id, ActivationState.ACTIVE, action="reactivate"
        )

    def register_subscription(
        self, ctx: AuthContext, store_id: str, data: RegisterSubscriptionInput
    ) -> Subscription:
        """Registra/actualiza plan y estado de pago (super-admin, BR5.x).

        `overdue` NO suspende automáticamente (BR5.3).
        """
        require_super_admin(ctx)
        self._load_store(store_id)  # 404 si la tienda no existe
        subscription = Subscription(
            store_id=store_id,
            plan=data.plan,
            payment_status=data.payment_status,
        )
        saved = self._repo.save_subscription(subscription)
        self._audit.record(
            AuditEvent(
                actor=ctx.identity,
                action="registerSubscription",
                store_id=store_id,
                result="success",
                correlation_id=ctx.correlation_id,
                new_value=f"{data.plan.value}/{data.payment_status.value}",
            )
        )
        return saved

    def upsert_tax_config(
        self, ctx: AuthContext, store_id: str, data: TaxConfigInput
    ) -> TaxConfig:
        """Crea/actualiza una regla tributaria del Owner/Admin (US7.1, BR4.5)."""
        require_owner_admin_for_tenant(ctx, store_id)
        self._load_store(store_id)
        existing = self._repo.get_tax_config(
            store_id, data.scope.value, data.scope_ref
        )
        config = TaxConfig(
            tax_config_id=existing.tax_config_id if existing else str(uuid.uuid4()),
            store_id=store_id,
            scope=data.scope,
            scope_ref=data.scope_ref,
            rate_percent=data.rate_percent,
            is_exempt=data.is_exempt,
            created_at=existing.created_at if existing else None,
        )
        return self._repo.upsert_tax_config(config)

    # --- LC3: lecturas por contrato -------------------------------------

    # Nota de confianza (review-01 F-Minor): las lecturas por contrato C1/C2 son
    # contratos de SERVICIO INTERNO (consumidos por u2-auth / u3-catalog), no rutas
    # de Owner/Admin. Su confianza recae en la autenticación de servicio y en el
    # `tenantId` resuelto por el authorizer en el límite; por eso no exigen
    # `require_owner_admin_for_tenant`. Ninguna ruta de Owner/Admin debe reutilizar
    # estas lecturas sin el chequeo de pertenencia; el modelo de autz de servicio se
    # confirma en operación (Infrastructure/Environment Provisioning).
    def get_activation_status(self, ctx: AuthContext, store_id: str) -> dict[str, str]:
        """C1: estado de activación del tenant (servicio interno, para u2-auth)."""
        store = self._load_store(store_id)
        return {
            "tenantId": store.store_id,
            "activationState": store.activation_state.value,
        }

    def get_store_projection(self, ctx: AuthContext, store_id: str) -> dict[str, object]:
        """C2: datos de tienda y estado operativo (para u3-catalog)."""
        store = self._load_store(store_id)
        return {
            "storeId": store.store_id,
            "name": store.name,
            "currency": store.currency,
            "activationState": store.activation_state.value,
            "publicationState": store.publication_state.value,
            "operational": store.operational,
        }

    def resolve_tax_config(
        self, ctx: AuthContext, store_id: str, product_id: str, category_id: str | None
    ) -> ResolvedTax:
        """C2: resuelve la TaxConfig aplicable en cascada producto→categoría (BR4.1–4.4)."""
        self._load_store(store_id)
        product_cfg = self._repo.get_tax_config(
            store_id, TaxScope.PRODUCT.value, product_id
        )
        category_cfg = (
            self._repo.get_tax_config(store_id, TaxScope.CATEGORY.value, category_id)
            if category_id
            else None
        )
        return rules.resolve_tax(product_cfg, category_cfg)

    def get_public_projection(self, subdomain_store: Store) -> dict[str, object]:
        """C9: proyección PÚBLICA de la tienda (storefront por subdominio).

        NUNCA expone Subscription (plan/paymentStatus), datos administrativos ni
        PII (logical-components §2). Solo datos públicos y el indicador operativo.
        """
        return {
            "storeId": subdomain_store.store_id,
            "name": subdomain_store.name,
            "currency": subdomain_store.currency,
            "logoRef": subdomain_store.logo_ref,
            "brandColors": subdomain_store.brand_colors,
            "activationState": subdomain_store.activation_state.value,
            "operational": subdomain_store.operational,
        }

    def repository_get_store_by_subdomain(self, subdomain: str) -> Store | None:
        """Resuelve la Store por subdominio para la lectura pública C9 (por subdominio)."""
        return self._repo.get_store_by_subdomain(subdomain)

    def get_subscription(self, ctx: AuthContext, store_id: str) -> Subscription:
        """Lee la Subscription (visible SOLO al super-admin, BR5.2)."""
        require_super_admin(ctx)
        subscription = self._repo.get_subscription(store_id)
        if subscription is None:
            raise NotFoundError(f"No existe suscripción para la tienda {store_id}.")
        return subscription

    # --- Internos --------------------------------------------------------

    def _load_store(self, store_id: str) -> Store:
        store = self._repo.get_store(store_id)
        if store is None:
            raise NotFoundError(f"No existe la tienda {store_id}.")
        return store

    def _transition_activation(
        self,
        ctx: AuthContext,
        store_id: str,
        target: ActivationState,
        *,
        action: str,
    ) -> Store:
        """Aplica una transición de activación auditada (BR1.2/BR1.3/BR1.5/BR6.1)."""
        require_super_admin(ctx)
        store = self._load_store(store_id)
        previous = store.activation_state
        rules.assert_activation_transition(previous, target)

        store.activation_state = target
        if (
            action == "activate"
            and previous == ActivationState.PENDING_ACTIVATION
            and store.activated_at is None
        ):
            store.activated_at = _utcnow()
        # Reactivar conserva publicationState (BR1.5): no se toca aquí.

        saved = self._repo.save_store(store)
        self._audit.record(
            AuditEvent(
                actor=ctx.identity,
                action=action,
                store_id=store_id,
                result="success",
                correlation_id=ctx.correlation_id,
                previous_value=previous.value,
                new_value=target.value,
            )
        )
        return saved
