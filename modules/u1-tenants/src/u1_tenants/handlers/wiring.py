"""Composición de dependencias de los handlers (composition root por Lambda).

Construye el `TenantService` con el adaptador DynamoDB y el sink de auditoría a
partir de variables de entorno. Los nombres de tabla/recursos vienen de la
infraestructura (Terraform) por variable de entorno; NUNCA se codifican secretos
en el repo. El cliente boto3 se crea perezosamente para no penalizar cold starts
de los tests que inyectan su propio doble.
"""

from __future__ import annotations

import os
from typing import Any

from ..observability.audit import AuditEvent, AuditLogger, AuditSink
from ..repository.dynamodb import DynamoDbTenantRepository
from ..usecases.service import TenantService


class CloudWatchAuditSink:
    """Sink de auditoría append-only mínimo que escribe a un flujo separado.

    En el MVP emite el registro a un logger dedicado de auditoría (grupo de logs
    separado del operativo). El almacenamiento append-only con acceso restringido
    y retención se concreta en Infrastructure Design; el sink es sustituible.
    """

    def __init__(self) -> None:
        import json
        import logging

        self._json = json
        self._logger = logging.getLogger("u1_tenants.audit")
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.INFO)

    def append(self, event: AuditEvent) -> None:
        self._logger.info(self._json.dumps(event.to_record(), sort_keys=True))


def build_service(client: Any | None = None) -> TenantService:
    """Construye el TenantService para una invocación Lambda.

    `client` se inyecta en pruebas; en runtime se crea un cliente boto3 DynamoDB.
    """
    table_name = os.environ.get("U1_TENANTS_TABLE", "")
    if client is None:  # pragma: no cover - requiere entorno AWS real
        import boto3

        client = boto3.client("dynamodb")

    repository = DynamoDbTenantRepository(table_name, client)
    sink: AuditSink = CloudWatchAuditSink()
    audit = AuditLogger(sink)

    default_plan = os.environ.get("U1_DEFAULT_PLAN", "free")
    default_payment_status = os.environ.get("U1_DEFAULT_PAYMENT_STATUS", "current")
    return TenantService(
        repository,
        audit,
        default_plan=default_plan,
        default_payment_status=default_payment_status,
    )
