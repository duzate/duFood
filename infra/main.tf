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
  #   O state do Terraform pode ser armazenado remotamente no S3,
  #   permitindo que múltiplos desenvolvedores compartilhem o estado.
  #   Para uso local/estudo, pode comentar este bloco.
  #
  # backend "s3" {
  #   bucket = "seu-bucket-terraform-state"
  #   key    = "dufood/terraform.tfstate"
  #   region = "us-east-1"
  # }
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
