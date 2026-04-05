output "aws_region" {
  description = "Região AWS"
  value       = var.aws_region
}

output "aws_account_id" {
  description = "ID da conta AWS atual"
  value       = data.aws_caller_identity.current.account_id
}

output "s3_bucket_name" {
  description = "Nome do bucket S3"
  value       = module.storage.s3_bucket_id
}

output "s3_bucket_arn" {
  description = "ARN do bucket S3"
  value       = module.storage.s3_bucket_arn
}

output "vector_bucket_name" {
  description = "Nome do bucket S3 Vectors"
  value       = module.storage.vector_bucket_name
}

output "vector_index_name" {
  description = "Nome do índice vetorial"
  value       = module.storage.vector_index_name
}

output "iam_policy_arn" {
  description = "ARN da policy IAM"
  value       = module.api.iam_policy_arn
}

output "api_gateway_url" {
  description = "API Gateway URL"
  value       = module.api.api_gateway_url
}

output "lambda_function_url" {
  description = "Lambda Function URL (streaming)"
  value       = module.api.lambda_function_url
}

output "lambda_function_name" {
  description = "Nome da Lambda"
  value       = module.api.lambda_function_name
}

output "env_file_snippet" {
  description = "Snippet para copiar para o arquivo .env"
  value       = <<-EOT
    # Cole no seu .env:
    AWS_REGION=${var.aws_region}
    AWS_ACCOUNT_ID=${data.aws_caller_identity.current.account_id}
    S3_BUCKET=${module.storage.s3_bucket_id}
    VECTOR_BUCKET_NAME=${module.storage.vector_bucket_name}
    VECTOR_INDEX_NAME=${module.storage.vector_index_name}
    BEDROCK_MODEL_ID=${var.bedrock_embedding_model_id}
    LLM_MODEL_ID=${var.bedrock_llm_model_id}
    API_SEARCH_URL=${module.api.api_gateway_url}search
    API_STREAM_URL=${module.api.lambda_function_url}search/stream
  EOT
}
