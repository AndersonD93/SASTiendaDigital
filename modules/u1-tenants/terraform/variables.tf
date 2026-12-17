# Variables del módulo u1-tenants. Los nombres de recurso derivan de name_prefix
# para no colisionar entre ambientes. Ningún secreto se declara aquí.

variable "name_prefix" {
  description = "Prefijo de nombres de recurso (p. ej. tienda-dev-u1)."
  type        = string
}

variable "environment" {
  description = "Nombre del ambiente (dev | prd)."
  type        = string
}

variable "aws_region" {
  description = "Región AWS."
  type        = string
  default     = "us-east-1"
}

variable "lambda_runtime" {
  description = "Runtime de las Lambdas Python."
  type        = string
  default     = "python3.11"
}

variable "lambda_memory_mb" {
  description = "Memoria por defecto de las Lambdas (afinable con mediciones NFR5)."
  type        = number
  default     = 256
}

variable "lambda_timeout_s" {
  description = "Timeout por defecto de las Lambdas."
  type        = number
  default     = 10
}

variable "lambda_artifact_path" {
  description = "Ruta al paquete .zip del código de las Lambdas (lo produce el build/CI)."
  type        = string
}

variable "http_api_id" {
  description = "ID de la API Gateway HTTP API compartida de plataforma (recurso base del esqueleto)."
  type        = string
}

variable "jwt_authorizer_id" {
  description = "ID del JWT authorizer (Cognito) compartido de plataforma."
  type        = string
}

variable "cognito_user_pool_arn" {
  description = "ARN del User Pool compartido (contexto/roles); consumido, no creado por u1."
  type        = string
}

variable "kms_key_arn" {
  description = "ARN de la clave KMS para cifrado en reposo (DynamoDB y S3)."
  type        = string
}

variable "cloudfront_logo_oac_id" {
  description = "ID del Origin Access Control de CloudFront para el bucket de logos."
  type        = string
  default     = ""
}

variable "log_retention_days" {
  description = "Retención de los grupos de logs de CloudWatch."
  type        = number
  default     = 30
}

variable "alarm_actions" {
  description = "ARNs de destino de las alarmas (p. ej. SNS). Vacío desactiva notificación."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Etiquetas comunes."
  type        = map(string)
  default     = {}
}
