"""Observabilidad de u1-tenants: logging estructurado y auditoría del super-admin.

- Logs operativos JSON con `correlationId`, en fronteras de operación, SIN PII,
  tokens ni secretos (observability-design §2, project.md).
- Auditoría del super-admin en un flujo SEPARADO, append-only (BR6.1, §6).
"""
