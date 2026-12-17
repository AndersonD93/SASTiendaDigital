# Grupos de logs y alarmas de CloudWatch por grupo lógico.
# Alarmas: incremento anómalo de 5xx y fallos persistentes de operaciones
# críticas. Los umbrales/ventanas son conservadores y afinables (observability §4).

resource "aws_cloudwatch_log_group" "group" {
  for_each          = local.groups
  name              = "/aws/lambda/${var.name_prefix}-${each.value.name}"
  retention_in_days = var.log_retention_days
  kms_key_id        = var.kms_key_arn
  tags              = var.tags
}

# Grupo de logs SEPARADO para la auditoría del super-admin (append-only, acceso
# restringido vía política de recurso fuera de este módulo). Flujo distinto del
# operativo (observability-design §6).
resource "aws_cloudwatch_log_group" "audit" {
  name              = "/u1-tenants/${var.environment}/superadmin-audit"
  retention_in_days = max(var.log_retention_days, 365)
  kms_key_id        = var.kms_key_arn
  tags              = merge(var.tags, { Purpose = "superadmin-audit" })
}

resource "aws_cloudwatch_metric_alarm" "errors" {
  for_each            = local.groups
  alarm_name          = "${var.name_prefix}-${each.value.name}-errors"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Sum"
  threshold           = 5
  alarm_description   = "Incremento anómalo de errores en ${each.value.name} (u1-tenants)."
  treat_missing_data  = "notBreaching"

  dimensions = {
    FunctionName = aws_lambda_function.group[each.key].function_name
  }

  alarm_actions = var.alarm_actions
  ok_actions    = var.alarm_actions
  tags          = var.tags
}
