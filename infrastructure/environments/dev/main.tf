# Dev Environment - duFood
#
# Composição do ambiente de Desenvolvimento utilizando os módulos de Storage e API.

terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    # ATENÇÃO: A configuração deste backend DEVE manter-se exatamente igual à antiga
    # arquitetura root em `infra/` para garantir a migração (state retention).
    bucket = "dufood-tfstate-710857569810"
    key    = "dufood/terraform.tfstate"
    region = "us-east-1"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

# ── Composição Módulo: Storage ───────────────────────────────────────────────
module "storage" {
  source = "../../modules/storage"

  project_name           = var.project_name
  environment            = var.environment
  aws_region             = var.aws_region
  vector_index_name      = var.vector_index_name
  vector_dimension       = var.vector_dimension
  vector_distance_metric = var.vector_distance_metric
}

# ── Composição Módulo: API ───────────────────────────────────────────────────
module "api" {
  source = "../../modules/api"

  project_name               = var.project_name
  environment                = var.environment
  aws_region                 = var.aws_region
  
  s3_bucket_id               = module.storage.s3_bucket_id
  s3_bucket_arn              = module.storage.s3_bucket_arn
  vector_bucket_name         = module.storage.vector_bucket_name
  vector_index_name          = module.storage.vector_index_name
  package_type               = var.package_type
  image_uri                  = var.image_uri
  vector_dimension           = var.vector_dimension

  bedrock_embedding_model_id = var.bedrock_embedding_model_id
  bedrock_llm_model_id       = var.bedrock_llm_model_id
  lambda_memory_size         = var.lambda_memory_size
  lambda_zip_path            = var.lambda_zip_path
  llm_max_tokens             = var.llm_max_tokens
  top_k_default              = var.top_k_default
  cors_allowed_origins       = ["*"]
}

# (Import ECR foi movido para o pipeline CI/CD via 'terraform import' 
# para suportar flexibilidade entre ambientes Zip/Image).
