variable "project_name" {
  description = "Nome do projeto"
  type        = string
  nullable    = false
}

variable "environment" {
  description = "Ambiente (dev, staging, prod)"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "aws_region" {
  description = "Região AWS"
  type        = string
  nullable    = false
}

variable "s3_bucket_id" {
  description = "ID/Name do bucket de dados"
  type        = string
  nullable    = false
}

variable "s3_bucket_arn" {
  description = "ARN do bucket de dados"
  type        = string
  nullable    = false
}

variable "vector_bucket_name" {
  description = "Nome do bucket vetorial"
  type        = string
  nullable    = false
}

variable "vector_index_name" {
  description = "Nome do índice vetorial"
  type        = string
  nullable    = false
}

variable "vector_dimension" {
  description = "Dimensão dos vetores de embedding"
  type        = number
  default     = 1024
}

variable "bedrock_embedding_model_id" {
  description = "ID do modelo de embedding no Bedrock"
  type        = string
  default     = "cohere.embed-v4:0"
}

variable "bedrock_llm_model_id" {
  description = "ID do modelo LLM no Bedrock"
  type        = string
  default     = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "lambda_memory_size" {
  description = "Memória da Lambda em MB"
  type        = number
  default     = 512
}

variable "lambda_zip_path" {
  description = "Caminho do zip com o código da aplicação (se package_type for 'Zip')"
  type        = string
  default     = "../../lambda.zip"
}

variable "package_type" {
  description = "Tipo do pacote da Lambda: 'Zip' ou 'Image'"
  type        = string
  default     = "Zip"

  validation {
    condition     = contains(["Zip", "Image"], var.package_type)
    error_message = "Package type deve ser 'Zip' ou 'Image'."
  }
}

variable "image_uri" {
  description = "URI da imagem ECR (se package_type for 'Image')"
  type        = string
  default     = null
}

variable "llm_max_tokens" {
  description = "Máximo de tokens na resposta da LLM"
  type        = number
  default     = 800
}

variable "top_k_default" {
  description = "Top-K padrão para busca vetorial"
  type        = number
  default     = 3
}

variable "cors_allowed_origins" {
  description = "Origens permitidas no CORS. Não usar '*' em prod."
  type        = list(string)
  default     = ["*"]
}
