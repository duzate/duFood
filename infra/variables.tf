# Variáveis de entrada do Terraform
#
# CONCEITO (Variables):
#   Variáveis tornam a infraestrutura reutilizável.
#   Valores são definidos em terraform.tfvars ou via CLI:
#     terraform apply -var="aws_region=us-west-2"

variable "aws_region" {
  description = "Região AWS onde os recursos serão criados"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Ambiente (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "project_name" {
  description = "Nome do projeto, usado como prefixo nos nomes dos recursos"
  type        = string
  default     = "dufood"
}

# ── S3 ───────────────────────────────────────────────────

variable "images_prefix" {
  description = "Prefixo no S3 para imagens das receitas"
  type        = string
  default     = "images"
}

variable "metadata_prefix" {
  description = "Prefixo no S3 para metadados JSONL"
  type        = string
  default     = "metadata"
}

# ── S3 Vectors ───────────────────────────────────────────

variable "vector_index_name" {
  description = "Nome do índice vetorial dentro do S3 Vectors"
  type        = string
  default     = "recipes-index"
}

variable "vector_dimension" {
  description = "Dimensão dos vetores de embedding"
  type        = number
  default     = 1024
}

variable "vector_distance_metric" {
  description = "Métrica de distância para busca vetorial (cosine, euclidean, dot_product)"
  type        = string
  default     = "cosine"
}

# ── Bedrock ──────────────────────────────────────────────

variable "bedrock_embedding_model_id" {
  description = "ID do modelo de embedding no Bedrock"
  type        = string
  default     = "cohere.embed-v4:0"
}

variable "bedrock_llm_model_id" {
  description = "ID do modelo LLM no Bedrock"
  type        = string
  default     = "anthropic.claude-haiku-4-5-20251001-v1:0"
}

# ── Lambda ───────────────────────────────────────────────

variable "lambda_memory_size" {
  description = "Memória da Lambda em MB (mais memória = mais CPU)"
  type        = number
  default     = 512
}

variable "lambda_zip_path" {
  description = "Caminho do zip com o código da aplicação (gerado pelo CI/CD)"
  type        = string
  default     = "../lambda.zip"
}

variable "llm_max_tokens" {
  description = "Máximo de tokens na resposta da LLM"
  type        = number
  default     = 400
}

variable "top_k_default" {
  description = "Top-K padrão para busca vetorial"
  type        = number
  default     = 3
}

variable "cors_allowed_origins" {
  description = "Lista de origens permitidas no CORS da API Gateway. Use ['*'] apenas em dev."
  type        = list(string)
  default     = ["*"]
}
