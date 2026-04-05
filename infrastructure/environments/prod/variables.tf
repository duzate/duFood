variable "aws_region" {
  description = "Região AWS onde os recursos serão provisionados"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Ambiente (dev, staging, prod)"
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "project_name" {
  description = "Nome do projeto"
  type        = string
  default     = "dufood"
}

variable "vector_index_name" {
  description = "Nome do índice vetorial"
  type        = string
  default     = "recipes-index"
}

variable "vector_dimension" {
  description = "Dimensão vetorial"
  type        = number
  default     = 1024
}

variable "vector_distance_metric" {
  description = "Métrica"
  type        = string
  default     = "cosine"
}

variable "bedrock_embedding_model_id" {
  description = "ID do modelo de embedding"
  type        = string
  default     = "cohere.embed-v4:0"
}

variable "bedrock_llm_model_id" {
  description = "ID do modelo LLM"
  type        = string
  default     = "anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "lambda_memory_size" {
  description = "Memória da Lambda"
  type        = number
  default     = 1024 # PROD mais recursos
}

variable "lambda_zip_path" {
  description = "Caminho do zip"
  type        = string
  default     = "../../../lambda.zip"
}

variable "llm_max_tokens" {
  description = "Máximo de tokens LLM"
  type        = number
  default     = 1024
}

variable "top_k_default" {
  description = "Top K padrão"
  type        = number
  default     = 3
}

variable "cors_allowed_origins" {
  description = "Origens permitidas no CORS. Não deve conter '*' em prod."
  type        = list(string)
  default     = ["https://dufood.app", "https://www.dufood.app"]
}
