"""Adaptador DynamoDB del repositorio de u1-tenants (MÓDULO CRÍTICO).

Implementa la reserva atómica de subdominio con `TransactWriteItems`: el ítem
Store, el ítem de unicidad de subdominio (escritura condicional
`attribute_not_exists`) y la Subscription se escriben todos o ninguno (BR3.2,
reliability-design §1). La idempotencia del registro (BR8.2) se apoya en un ítem
de registro indexado por la clave de idempotencia.

Modelo físico (single-table, patrón de clave con prefijo de tenant). NOTA: la
forma exacta de PK/SK e índices es responsabilidad de data-modelling (OQ2); el
patrón usado aquí es coherente con el team Code Style (prefijos `TENANT#...`) y
se concreta en esa etapa. No se usa el TTL de DynamoDB para invariantes de
negocio.

El aislamiento por tenant es estructural: toda clave incluye el `store_id`, de
modo que ninguna consulta puede omitir el filtro de tenant (security-design §2).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.entities import Store, Subscription, TaxConfig
from ..domain.enums import (
    ActivationState,
    PaymentStatus,
    PublicationState,
    SubscriptionPlan,
    TaxScope,
)
from ..domain.errors import SubdomainCollisionError


def _utcnow() -> datetime:
    return datetime.now(tz=UTC)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _parse_iso(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def store_pk(store_id: str) -> str:
    return f"TENANT#{store_id}"


def subdomain_pk(subdomain: str) -> str:
    return f"SUBDOMAIN#{subdomain}"


def registration_pk(registration_key: str) -> str:
    return f"REGKEY#{registration_key}"


def tax_sk(scope: str, scope_ref: str) -> str:
    return f"TAX#{scope}#{scope_ref}"


class DynamoDbTenantRepository:
    """Repositorio de u1-tenants sobre una tabla DynamoDB propia (cifrada KMS)."""

    def __init__(self, table_name: str, client: Any) -> None:
        """Recibe el nombre de tabla y un cliente DynamoDB (boto3) inyectado.

        El cliente se inyecta (Dependency Inversion) para poder apuntarlo a
        DynamoDB Local en pruebas de integración sin tocar el código.
        """
        self._table = table_name
        self._client = client

    # --- Creación atómica ------------------------------------------------

    def create_store_atomic(
        self,
        store: Store,
        subscription: Subscription,
        *,
        registration_key: str,
    ) -> Store:
        """Crea Store + unicidad de subdominio + Subscription + ítem de registro.

        Idempotente por `registration_key`: si ya existe un registro para esa
        clave, devuelve la Store existente sin duplicar (BR8.2). Ante colisión de
        subdominio, lanza `SubdomainCollisionError` para que el caso de uso
        genere un candidato alternativo (BR3.3).
        """
        existing = self.find_store_by_registration_key(registration_key)
        if existing is not None:
            return existing

        now = _utcnow()
        store.created_at = store.created_at or now
        store.updated_at = now
        subscription.updated_at = subscription.updated_at or now

        transact_items = [
            {
                # Ítem de unicidad de subdominio: solo se crea si no existe (BR3.2).
                "Put": {
                    "TableName": self._table,
                    "Item": {
                        "PK": {"S": subdomain_pk(store.subdomain)},
                        "SK": {"S": "RESERVATION"},
                        "storeId": {"S": store.store_id},
                        "entityType": {"S": "SubdomainReservation"},
                    },
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                "Put": {
                    "TableName": self._table,
                    "Item": self._store_item(store),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                "Put": {
                    "TableName": self._table,
                    "Item": self._subscription_item(subscription),
                    # Uniformidad "crear solo si no existe" en toda la transacción de
                    # creación: la Subscription es nueva junto con la Store (review-01 F-Minor).
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
            {
                # Ítem de idempotencia del registro (BR8.2).
                "Put": {
                    "TableName": self._table,
                    "Item": {
                        "PK": {"S": registration_pk(registration_key)},
                        "SK": {"S": "REGISTRATION"},
                        "storeId": {"S": store.store_id},
                        "entityType": {"S": "Registration"},
                    },
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            },
        ]

        try:
            self._client.transact_write_items(TransactItems=transact_items)
        except Exception as exc:  # noqa: BLE001 - se re-clasifica abajo
            if self._is_conditional_failure(exc):
                # La condición falló: subdominio (o store) ya existe → colisión.
                raise SubdomainCollisionError(
                    f"El subdominio '{store.subdomain}' ya está reservado."
                ) from exc
            raise

        return store

    # --- Lecturas / escrituras simples ----------------------------------

    def get_store(self, store_id: str) -> Store | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={"PK": {"S": store_pk(store_id)}, "SK": {"S": "STORE"}},
        )
        item = resp.get("Item")
        return self._store_from_item(item) if item else None

    def save_store(self, store: Store) -> Store:
        store.updated_at = _utcnow()
        self._client.put_item(TableName=self._table, Item=self._store_item(store))
        return store

    def get_subscription(self, store_id: str) -> Subscription | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={"PK": {"S": store_pk(store_id)}, "SK": {"S": "SUBSCRIPTION"}},
        )
        item = resp.get("Item")
        return self._subscription_from_item(item) if item else None

    def save_subscription(self, subscription: Subscription) -> Subscription:
        subscription.updated_at = _utcnow()
        self._client.put_item(
            TableName=self._table, Item=self._subscription_item(subscription)
        )
        return subscription

    def upsert_tax_config(self, config: TaxConfig) -> TaxConfig:
        now = _utcnow()
        config.created_at = config.created_at or now
        config.updated_at = now
        self._client.put_item(TableName=self._table, Item=self._tax_item(config))
        return config

    def get_tax_config(
        self, store_id: str, scope: str, scope_ref: str
    ) -> TaxConfig | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={
                "PK": {"S": store_pk(store_id)},
                "SK": {"S": tax_sk(scope, scope_ref)},
            },
        )
        item = resp.get("Item")
        return self._tax_from_item(item) if item else None

    def find_store_by_registration_key(self, registration_key: str) -> Store | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={
                "PK": {"S": registration_pk(registration_key)},
                "SK": {"S": "REGISTRATION"},
            },
        )
        item = resp.get("Item")
        if not item:
            return None
        return self.get_store(item["storeId"]["S"])

    def get_store_by_subdomain(self, subdomain: str) -> Store | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={"PK": {"S": subdomain_pk(subdomain)}, "SK": {"S": "RESERVATION"}},
        )
        item = resp.get("Item")
        if not item:
            return None
        return self.get_store(item["storeId"]["S"])

    # --- Mapeo item <-> entidad -----------------------------------------

    def _store_item(self, store: Store) -> dict[str, Any]:
        item: dict[str, Any] = {
            "PK": {"S": store_pk(store.store_id)},
            "SK": {"S": "STORE"},
            "entityType": {"S": "Store"},
            "storeId": {"S": store.store_id},
            "subdomain": {"S": store.subdomain},
            "name": {"S": store.name},
            "currency": {"S": store.currency},
            "contact": {"M": {k: {"S": v} for k, v in store.contact.items()}},
            "activationState": {"S": store.activation_state.value},
            "publicationState": {"S": store.publication_state.value},
        }
        if store.logo_ref:
            item["logoRef"] = {"S": store.logo_ref}
        if store.brand_colors:
            item["brandColors"] = {
                "M": {k: {"S": v} for k, v in store.brand_colors.items()}
            }
        if store.activated_at:
            item["activatedAt"] = {"S": _iso(store.activated_at)}
        if store.created_at:
            item["createdAt"] = {"S": _iso(store.created_at)}
        if store.updated_at:
            item["updatedAt"] = {"S": _iso(store.updated_at)}
        return item

    def _store_from_item(self, item: dict[str, Any]) -> Store:
        contact = {k: v["S"] for k, v in item.get("contact", {}).get("M", {}).items()}
        brand = item.get("brandColors", {}).get("M")
        return Store(
            store_id=item["storeId"]["S"],
            subdomain=item["subdomain"]["S"],
            name=item["name"]["S"],
            currency=item["currency"]["S"],
            contact=contact,
            activation_state=ActivationState(item["activationState"]["S"]),
            publication_state=PublicationState(item["publicationState"]["S"]),
            logo_ref=item.get("logoRef", {}).get("S"),
            brand_colors={k: v["S"] for k, v in brand.items()} if brand else None,
            activated_at=_parse_iso(item.get("activatedAt", {}).get("S")),
            created_at=_parse_iso(item.get("createdAt", {}).get("S")),
            updated_at=_parse_iso(item.get("updatedAt", {}).get("S")),
        )

    def _subscription_item(self, sub: Subscription) -> dict[str, Any]:
        item: dict[str, Any] = {
            "PK": {"S": store_pk(sub.store_id)},
            "SK": {"S": "SUBSCRIPTION"},
            "entityType": {"S": "Subscription"},
            "storeId": {"S": sub.store_id},
            "plan": {"S": sub.plan.value},
            "paymentStatus": {"S": sub.payment_status.value},
        }
        if sub.updated_at:
            item["updatedAt"] = {"S": _iso(sub.updated_at)}
        return item

    def _subscription_from_item(self, item: dict[str, Any]) -> Subscription:
        return Subscription(
            store_id=item["storeId"]["S"],
            plan=SubscriptionPlan(item["plan"]["S"]),
            payment_status=PaymentStatus(item["paymentStatus"]["S"]),
            updated_at=_parse_iso(item.get("updatedAt", {}).get("S")),
        )

    def _tax_item(self, config: TaxConfig) -> dict[str, Any]:
        item: dict[str, Any] = {
            "PK": {"S": store_pk(config.store_id)},
            "SK": {"S": tax_sk(config.scope.value, config.scope_ref)},
            "entityType": {"S": "TaxConfig"},
            "taxConfigId": {"S": config.tax_config_id},
            "storeId": {"S": config.store_id},
            "scope": {"S": config.scope.value},
            "scopeRef": {"S": config.scope_ref},
            "ratePercent": {"N": str(config.rate_percent)},
            "isExempt": {"BOOL": config.is_exempt},
        }
        if config.created_at:
            item["createdAt"] = {"S": _iso(config.created_at)}
        if config.updated_at:
            item["updatedAt"] = {"S": _iso(config.updated_at)}
        return item

    def _tax_from_item(self, item: dict[str, Any]) -> TaxConfig:
        return TaxConfig(
            tax_config_id=item["taxConfigId"]["S"],
            store_id=item["storeId"]["S"],
            scope=TaxScope(item["scope"]["S"]),
            scope_ref=item["scopeRef"]["S"],
            rate_percent=float(item["ratePercent"]["N"]),
            is_exempt=item["isExempt"]["BOOL"],
            created_at=_parse_iso(item.get("createdAt", {}).get("S")),
            updated_at=_parse_iso(item.get("updatedAt", {}).get("S")),
        )

    @staticmethod
    def _is_conditional_failure(exc: Exception) -> bool:
        """Detecta un fallo de condición de transacción (colisión) de forma portable.

        boto3 expone `TransactionCanceledException` con `CancellationReasons`; se
        inspecciona el nombre del error y las razones sin acoplar a una versión
        concreta del SDK.
        """
        name = exc.__class__.__name__
        if "ConditionalCheckFailed" in name or "TransactionCanceled" in name:
            return True
        response = getattr(exc, "response", None)
        if isinstance(response, dict):
            code = response.get("Error", {}).get("Code", "")
            if "ConditionalCheckFailed" in code or "TransactionCanceled" in code:
                return True
            reasons = response.get("CancellationReasons", [])
            return any(
                r.get("Code") == "ConditionalCheckFailed" for r in reasons if isinstance(r, dict)
            )
        return False
