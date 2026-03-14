# Infraestrutura Terraform — duFood
#
# CONCEITO (Infrastructure as Code — IaC):
#   Terraform permite definir infraestrutura como código declarativo.
#   Em vez de criar recursos manualmente no console AWS, descrevemos
#   o "estado desejado" e o Terraform cria/atualiza/destrói os recursos.
#
# Uso:
#   cd infra/
#   terraform init      # Baixa providers e inicializa backend
#   terraform plan      # Mostra o que será criado/alterado
#   terraform apply     # Aplica as mudanças na AWS
#   terraform destroy   # Remove toda a infraestrutura

terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # CONCEITO (Backend S3):
  #   O state do Terraform registra quais recursos ele já criou.
  #   Sem backend remoto, o state fica só na máquina que executou — o CI
  #   começa do zero a cada run e tenta recriar recursos que já existem.
  #   Com o backend S3, o state é compartilhado entre todas as máquinas.
  backend "s3" {
    bucket = "dufood-tfstate-710857569810"
    key    = "dufood/terraform.tfstate"
    region = "us-east-1"
  }
}

# CONCEITO (Provider):
#   O provider define qual cloud/serviço o Terraform gerencia.
#   Aqui usamos o provider AWS com a região configurável.
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "duFood"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

# Data source para obter o ID da conta AWS atual
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  # Nomes dos buckets usando o sufixo do ambiente (dev ou prod)
  s3_bucket_name     = "${var.project_name}-data-${var.environment}"
  vector_bucket_name = "${var.project_name}-vectors-${var.environment}"
}
