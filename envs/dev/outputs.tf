# Salidas de la composición dev (re-exporta las del módulo para inspección).

output "u1_dynamodb_table_name" {
  description = "Tabla DynamoDB de u1-tenants en dev."
  value       = module.u1_tenants.dynamodb_table_name
}

output "u1_lambda_function_arns" {
  description = "ARNs de las Lambdas de u1-tenants en dev."
  value       = module.u1_tenants.lambda_function_arns
}

output "u1_audit_log_group_name" {
  description = "Grupo de logs de auditoría del super-admin en dev."
  value       = module.u1_tenants.audit_log_group_name
}
