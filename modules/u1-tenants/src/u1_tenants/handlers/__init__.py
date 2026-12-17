"""Handlers Lambda de u1-tenants, agrupados por componente lógico (LC1/LC2/LC3).

Handlers DELGADOS (code-generation-guide): resuelven el contexto, validan la
entrada con Pydantic, invocan el caso de uso y mapean el resultado o el error al
envelope uniforme. No contienen lógica de negocio (vive en usecases/domain).
"""
