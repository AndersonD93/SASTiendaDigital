# Lambdas por grupo lógico (LC1 store-mgmt, LC2 superadmin-ops, LC3 contract-reads).
# Tres funciones = tres dominios de fallo acotados (logical-components §3).
# El permiso de invocación se otorga solo a la API Gateway HTTP API compartida.

locals {
  lambda_handlers = {
    lc1 = "u1_tenants.handlers.store_mgmt.update_store_handler"
    lc2 = "u1_tenants.handlers.superadmin_ops.create_store_handler"
    lc3 = "u1_tenants.handlers.contract_reads.get_store_handler"
  }
}

resource "aws_lambda_function" "group" {
  for_each = local.groups

  function_name = "${var.name_prefix}-${each.value.name}"
  role          = aws_iam_role.group[each.key].arn
  runtime       = var.lambda_runtime
  handler       = local.lambda_handlers[each.key]
  filename      = var.lambda_artifact_path
  memory_size   = var.lambda_memory_mb
  timeout       = var.lambda_timeout_s

  environment {
    variables = {
      U1_TENANTS_TABLE = aws_dynamodb_table.tenants.name
      LOG_LEVEL        = "INFO"
      # Ningún secreto en variables de entorno: referencias por Secrets Manager/SSM
      # se resuelven en runtime cuando se requieran.
    }
  }

  tags = merge(var.tags, { Unit = "u1-tenants", Group = each.value.name })
}

resource "aws_lambda_permission" "api_gw" {
  for_each      = local.groups
  statement_id  = "AllowInvokeFromHttpApi"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.group[each.key].function_name
  principal     = "apigateway.amazonaws.com"
  # Restringe la invocación a la API HTTP compartida (no invocación directa libre).
  source_arn = "arn:aws:execute-api:${var.aws_region}:*:${var.http_api_id}/*"
}
