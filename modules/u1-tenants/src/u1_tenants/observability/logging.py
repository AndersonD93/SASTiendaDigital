"""Logging operativo estructurado en JSON (observability-design §2).

Se registra en fronteras de operación (inicio/éxito/fallo), nunca dentro de
bucles. NUNCA se registran PII, credenciales, tokens ni secretos: el logger
acepta solo campos de baja sensibilidad (correlationId, tenantId técnico, tipo
de operación, resultado, código de error).
"""

from __future__ import annotations

import json
import logging
import sys

# Conjunto de claves cuya inclusión está prohibida en los logs (defensa adicional).
_FORBIDDEN_KEYS = frozenset(
    {
        "password",
        "token",
        "secret",
        "authorization",
        "pan",
        "cvv",
        "email",
        "phone",
        "contact",
    }
)

_logger = logging.getLogger("u1_tenants")
if not _logger.handlers:
    _handler = logging.StreamHandler(stream=sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)
    _logger.setLevel(logging.INFO)


def _sanitize(fields: dict[str, object]) -> dict[str, object]:
    """Elimina por construcción cualquier campo sensible del registro."""
    return {
        key: value
        for key, value in fields.items()
        if key.lower() not in _FORBIDDEN_KEYS
    }


def log_operation(
    *,
    operation: str,
    result: str,
    correlation_id: str,
    tenant_id: str | None = None,
    error_code: str | None = None,
    level: int = logging.INFO,
) -> dict[str, object]:
    """Emite un log estructurado JSON de una frontera de operación.

    Devuelve el registro emitido (útil para pruebas). `result` es uno de
    success|error|denied. `tenant_id` es un identificador técnico, no PII.
    """
    record: dict[str, object] = {
        "level": logging.getLevelName(level),
        "unit": "u1-tenants",
        "operation": operation,
        "result": result,
        "correlationId": correlation_id,
    }
    if tenant_id:
        record["tenantId"] = tenant_id
    if error_code:
        record["errorCode"] = error_code

    safe = _sanitize(record)
    _logger.log(level, json.dumps(safe, sort_keys=True))
    return safe
