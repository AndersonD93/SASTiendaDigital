# Requisitos de versión del módulo Terraform de u1-tenants.
# El agente ejecuta solo `terraform fmt`/`validate`; el owner ejecuta `apply`.
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40"
    }
  }
}
