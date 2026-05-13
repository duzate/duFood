variable "aws_region" {
  description = "Região AWS"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Ambiente"
  type        = string
  default     = "dev"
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
  default     = 512
}

variable "lambda_zip_path" {
  description = "Caminho do zip"
  type        = string
  default     = "../../../lambda.zip"
}

variable "package_type" {
  description = "Tipo do pacote da Lambda: 'Zip' ou 'Image'"
  type        = string
  default     = "Zip"
}

variable "image_uri" {
  description = "URI da imagem ECR"
  type        = string
  default     = null
}

variable "llm_max_tokens" {
  description = "Máximo de tokens LLM"
  type        = number
  default     = 400
}

variable "top_k_default" {
  description = "Top K padrão"
  type        = number
  default     = 3
}

variable "cors_allowed_origins" {
  description = "CORS Origens Permitidas"
  type        = list(string)
  default     = ["*"]
}
