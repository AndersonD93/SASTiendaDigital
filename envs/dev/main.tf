# Composición del ambiente dev: instancia el módulo u1-tenants con los recursos
# base de plataforma del esqueleto. El provider fija `allowed_account_ids` con la
# cuenta tienda-dev 547887911593 para que un `apply` NO pueda dirigirse a otra
# cuenta (team.md / project.md).
#
# El owner ejecuta `terraform apply` tras revisar el plan completo (especialmente
# recursos marcados destroy/replace). El agente nunca ejecuta apply/destroy.

terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40"
    }
  }

  # Estado remoto en bucket S3 ya existente por cuenta (NO lo crea u1).
  # backend "s3" { ... }  # configurado por el owner/plataforma en init.
}

provider "aws" {
  region = var.aws_region
  # Cerrojo de cuenta: dev = tienda-dev. Un apply contra otra cuenta falla.
  allowed_account_ids = ["547887911593"]

  default_tags {
    tags = {
      Project     = "tienda-digital-comercial"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}

module "u1_tenants" {
  source = "../../modules/u1-tenants/terraform"

  name_prefix = "tienda-dev-u1"
  environment = "dev"
  aws_region  = var.aws_region

  lambda_artifact_path = var.lambda_artifact_path

  # Recursos base de plataforma (se reciben, no se crean aquí).
  http_api_id           = var.http_api_id
  jwt_authorizer_id     = var.jwt_authorizer_id
  cognito_user_pool_arn = var.cognito_user_pool_arn
  kms_key_arn           = var.kms_key_arn

  log_retention_days = 30
  alarm_actions      = var.alarm_actions

  tags = {
    CostCenter = "mvp-dev"
  }
}
