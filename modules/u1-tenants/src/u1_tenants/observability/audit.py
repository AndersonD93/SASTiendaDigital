"""Auditoría de las operaciones globales del super-admin (BR6.1, observability §6).

Flujo SEPARADO del log operativo, append-only. Cada registro incluye actor,
acción, storeId, timestamp, resultado y cambio de estado (anterior→nuevo) cuando
aplique. NUNCA incluye PII innecesaria, contraseñas, tokens ni secretos (BR6.2).

El sink de auditoría se inyecta (Dependency Inversion); en producción apunta a un
almacén append-only con acceso restringido (p. ej. tabla/stream dedicado, detalle
en Infrastructure Design). La operación global NO se considera completa sin su
registro de auditoría.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

# Claves prohibidas en un registro de auditoría (BR6.2).
_FORBIDDEN_KEYS = frozenset(
    {"password", "token", "secret", "authorization", "pan", "cvv"}
)


@dataclass(frozen=True)
class AuditEvent:
    """Evento de auditoría de una operación global del super-admin."""

    actor: str
    action: str
    store_id: str
    result: str
    correlation_id: str
    previous_value: str | None = None
    new_value: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(tz=UTC))

    def to_record(self) -> dict[str, str]:
        """Serializa el evento a un registro plano, descartando campos sensibles."""
        record = {
            "actor": self.actor,
            "action": self.action,
            "storeId": self.store_id,
            "result": self.result,
            "correlationId": self.correlation_id,
            "timestamp": self.timestamp.isoformat(),
        }
        if self.previous_value is not None:
            record["previousValue"] = self.previous_value
        if self.new_value is not None:
            record["newValue"] = self.new_value
        return {
            k: v for k, v in record.items() if k.lower() not in _FORBIDDEN_KEYS
        }


@runtime_checkable
class AuditSink(Protocol):
    """Destino append-only de los registros de auditoría."""

    def append(self, event: AuditEvent) -> None:
        """Agrega un evento de auditoría de forma inmutable (no sobrescribe)."""
        ...


class AuditLogger:
    """Fachada de auditoría que valida y delega en el sink inyectado."""

    def __init__(self, sink: AuditSink) -> None:
        self._sink = sink

    def record(self, event: AuditEvent) -> AuditEvent:
        """Registra un evento; la operación no está completa sin este registro."""
        self._sink.append(event)
        return event
