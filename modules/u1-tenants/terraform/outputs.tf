# Salidas del módulo u1-tenants (consumidas por la composición del ambiente y por
# otras unidades que integran sus rutas en la API compartida).

output "dynamodb_table_name" {
  description = "Nombre de la tabla DynamoDB de u1-tenants."
  value       = aws_dynamodb_table.tenants.name
}

output "dynamodb_table_arn" {
  description = "ARN de la tabla DynamoDB de u1-tenants."
  value       = aws_dynamodb_table.tenants.arn
}

output "logos_bucket_name" {
  description = "Nombre del bucket S3 privado de logos."
  value       = aws_s3_bucket.logos.bucket
}

output "lambda_function_arns" {
  description = "ARNs de las Lambdas por grupo lógico (LC1/LC2/LC3)."
  value       = { for k, fn in aws_lambda_function.group : k => fn.arn }
}

output "audit_log_group_name" {
  description = "Grupo de logs append-only de auditoría del super-admin."
  value       = aws_cloudwatch_log_group.audit.name
}
