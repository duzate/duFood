# Prod Environment - duFood

terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket = "dufood-tfstate-710857569810"
    key    = "dufood/prod/terraform.tfstate"
    region = "us-east-1"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = "prod"
      ManagedBy   = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

module "storage" {
  source = "../../modules/storage"

  project_name           = var.project_name
  environment            = "prod"
  aws_region             = var.aws_region
  vector_index_name      = var.vector_index_name
  vector_dimension       = var.vector_dimension
  vector_distance_metric = var.vector_distance_metric
}

module "api" {
  source = "../../modules/api"

  project_name               = var.project_name
  environment                = "prod"
  aws_region                 = var.aws_region
  
  s3_bucket_id               = module.storage.s3_bucket_id
  s3_bucket_arn              = module.storage.s3_bucket_arn
  vector_bucket_name         = module.storage.vector_bucket_name
  vector_index_name          = module.storage.vector_index_name
  vector_dimension           = var.vector_dimension

  bedrock_embedding_model_id = var.bedrock_embedding_model_id
  bedrock_llm_model_id       = var.bedrock_llm_model_id
  lambda_memory_size         = var.lambda_memory_size
  lambda_zip_path            = var.lambda_zip_path
  llm_max_tokens             = var.llm_max_tokens
  top_k_default              = var.top_k_default
  
  # Em produção, explicitamente configuramos domínios confiáveis
  cors_allowed_origins       = ["https://dufood.app", "https://www.dufood.app"]
}
