# Variables de la composición dev. Ningún secreto aquí: los ARNs/ids de recursos
# base de plataforma se proveen por tfvars o salidas del módulo de plataforma.

variable "aws_region" {
  description = "Región AWS del ambiente dev."
  type        = string
  default     = "us-east-1"
}

variable "lambda_artifact_path" {
  description = "Ruta al .zip del código de las Lambdas (producido por el build/CI)."
  type        = string
}

variable "http_api_id" {
  description = "ID de la API Gateway HTTP API compartida de plataforma."
  type        = string
}

variable "jwt_authorizer_id" {
  description = "ID del JWT authorizer (Cognito) compartido."
  type        = string
}

variable "cognito_user_pool_arn" {
  description = "ARN del User Pool compartido."
  type        = string
}

variable "kms_key_arn" {
  description = "ARN de la clave KMS de cifrado en reposo del ambiente dev."
  type        = string
}

variable "alarm_actions" {
  description = "ARNs de destino de alarmas (p. ej. SNS)."
  type        = list(string)
  default     = []
}
