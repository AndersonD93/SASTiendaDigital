"""Puerto de repositorio de u1-tenants (Dependency Inversion).

Los casos de uso dependen de esta abstracción, no del adaptador concreto. Todo
acceso está acotado por `store_id` (aislamiento por tenant): ninguna firma
permite leer o escribir sin el identificador de tienda, de modo que "olvidar el
filtro" no sea posible por construcción (security-design §2).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..domain.entities import Store, Subscription, TaxConfig


@runtime_checkable
class TenantRepository(Protocol):
    """Contrato de persistencia del agregado Tenant."""

    def create_store_atomic(
        self,
        store: Store,
        subscription: Subscription,
        *,
        registration_key: str,
    ) -> Store:
        """Crea Store + reserva atómica de subdominio + Subscription en una transacción.

        Debe:
        - Reservar el subdominio con una escritura condicional `attribute_not_exists`
          sobre la clave de unicidad (BR3.2).
        - Agrupar el ítem Store, el ítem de unicidad de subdominio y la Subscription
          en un `TransactWriteItems` (todos o ninguno).
        - Ser idempotente por `registration_key` (BR8.2): una repetición de la misma
          solicitud devuelve la Store ya creada sin duplicar tienda/subdominio.

        Lanza `SubdomainCollisionError` si el subdominio ya está tomado (para que el
        caso de uso genere un candidato con sufijo y reintente, BR3.3).
        """
        ...

    def get_store(self, store_id: str) -> Store | None:
        """Lee la Store por id (acotada por tenant)."""
        ...

    def save_store(self, store: Store) -> Store:
        """Persiste cambios en una Store existente (updatedAt, estados, config)."""
        ...

    def get_subscription(self, store_id: str) -> Subscription | None:
        """Lee la Subscription de una tienda (visible solo al super-admin)."""
        ...

    def save_subscription(self, subscription: Subscription) -> Subscription:
        """Persiste cambios en la Subscription."""
        ...

    def upsert_tax_config(self, config: TaxConfig) -> TaxConfig:
        """Crea o actualiza una TaxConfig (unicidad por (storeId, scope, scopeRef), BR4.5)."""
        ...

    def get_tax_config(
        self, store_id: str, scope: str, scope_ref: str
    ) -> TaxConfig | None:
        """Lee la TaxConfig aplicable a (storeId, scope, scopeRef) si existe."""
        ...

    def find_store_by_registration_key(self, registration_key: str) -> Store | None:
        """Recupera la Store asociada a una clave de idempotencia de registro (BR8.2)."""
        ...

    def get_store_by_subdomain(self, subdomain: str) -> Store | None:
        """Resuelve la Store por su subdominio (lectura pública C9 por subdominio)."""
        ...
