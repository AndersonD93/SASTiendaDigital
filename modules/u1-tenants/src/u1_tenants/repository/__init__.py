"""Capa de repositorio de u1-tenants: puerto + adaptador DynamoDB.

El puerto (`TenantRepository`) es la abstracción que usan los casos de uso; el
adaptador DynamoDB implementa la reserva atómica de subdominio con
`TransactWriteItems` (módulo crítico R3/concurrencia). Un doble en memoria para
pruebas unitarias vive en los tests.
"""
