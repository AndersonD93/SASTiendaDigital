# Tabla DynamoDB propia de u1-tenants (aislamiento de datos por unidad).
# On-demand (sin capacidad provisionada; baja concurrencia del MVP), cifrada con
# KMS. Patrón single-table (PK/SK); la reserva atómica de subdominio usa
# TransactWriteItems con escritura condicional sobre el ítem de unicidad.

resource "aws_dynamodb_table" "tenants" {
  name         = "${var.name_prefix}-tenants"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "PK"
  range_key    = "SK"

  attribute {
    name = "PK"
    type = "S"
  }

  attribute {
    name = "SK"
    type = "S"
  }

  server_side_encryption {
    enabled     = true
    kms_key_arn = var.kms_key_arn
  }

  point_in_time_recovery {
    enabled = true
  }

  tags = merge(var.tags, {
    Unit        = "u1-tenants"
    Environment = var.environment
  })
}
