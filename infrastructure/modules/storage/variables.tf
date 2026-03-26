variable "project_name" {
  description = "Nome do projeto, usado como prefixo nos nomes dos recursos"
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
  description = "Região AWS onde os recursos serão criados"
  type        = string
  nullable    = false
}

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
