"""Casos de uso de u1-tenants (Service Layer).

Coordinan el dominio y el repositorio; reciben un contexto YA validado y
autorizado desde el handler (boundary validation: no re-validan autorización
estructural, pero sí aplican las reglas de negocio y la autorización por
operación donde la regla lo exige, p. ej. super_admin). u1 NO crea identidades
(ADR-008) ni consulta a u5-orders (BR7.2).
"""
