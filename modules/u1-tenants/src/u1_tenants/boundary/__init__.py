"""Capa de límite (boundary) de u1-tenants.

Responsable de:
- Resolver y validar el contexto de autorización (identidad/rol/tenantId) que el
  authorizer entrega, NUNCA tomándolo del cuerpo (módulo crítico R3, ADR-008).
- Validar la entrada con Pydantic y convertirla a tipos de dominio una sola vez.
- Construir el envelope de error uniforme y mapear a códigos HTTP.
"""
