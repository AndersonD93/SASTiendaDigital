# Roles IAM de MÍNIMO PRIVILEGIO por grupo lógico (LC1/LC2/LC3).
# - LC3 (lecturas): solo lectura sobre la tabla de u1.
# - LC1 (gestión de tienda): lectura + escritura.
# - LC2 (super-admin): lectura + escritura; la auditoría del super-admin se emite a un
#   grupo de logs de CloudWatch SEPARADO (cubierto por la política de logs), no por una
#   sentencia DynamoDB de auditoría aparte (review-01 F-Minor).
# El permiso de invocación directa de las Lambdas se restringe a API Gateway.

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# --- Permisos reutilizables ---

data "aws_iam_policy_document" "dynamo_read" {
  statement {
    effect    = "Allow"
    actions   = ["dynamodb:GetItem", "dynamodb:Query", "dynamodb:BatchGetItem"]
    resources = [aws_dynamodb_table.tenants.arn, "${aws_dynamodb_table.tenants.arn}/index/*"]
  }
}

data "aws_iam_policy_document" "dynamo_write" {
  statement {
    effect = "Allow"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:Query",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
      "dynamodb:TransactWriteItems",
    ]
    resources = [aws_dynamodb_table.tenants.arn, "${aws_dynamodb_table.tenants.arn}/index/*"]
  }
}

data "aws_iam_policy_document" "kms_use" {
  statement {
    effect    = "Allow"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [var.kms_key_arn]
  }
}

locals {
  groups = {
    lc1 = { name = "store-mgmt", policy = data.aws_iam_policy_document.dynamo_write.json }
    lc2 = { name = "superadmin-ops", policy = data.aws_iam_policy_document.dynamo_write.json }
    lc3 = { name = "contract-reads", policy = data.aws_iam_policy_document.dynamo_read.json }
  }
}

resource "aws_iam_role" "group" {
  for_each           = local.groups
  name               = "${var.name_prefix}-${each.value.name}-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
  tags               = var.tags
}

# Logs mínimos para cada rol (grupo de logs propio de su Lambda).
resource "aws_iam_role_policy" "logs" {
  for_each = local.groups
  name     = "logs"
  role     = aws_iam_role.group[each.key].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource = "${aws_cloudwatch_log_group.group[each.key].arn}:*"
    }]
  })
}

resource "aws_iam_role_policy" "dynamo" {
  for_each = local.groups
  name     = "dynamo"
  role     = aws_iam_role.group[each.key].id
  policy   = each.value.policy
}

resource "aws_iam_role_policy" "kms" {
  for_each = local.groups
  name     = "kms"
  role     = aws_iam_role.group[each.key].id
  policy   = data.aws_iam_policy_document.kms_use.json
}
