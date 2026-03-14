# Outputs — valores úteis após terraform apply
#
# CONCEITO (Outputs):
#   Outputs exibem valores importantes após apply.
#   Útil para copiar para o .env ou usar em scripts.
#   Também podem ser consumidos por outros módulos Terraform.

output "aws_region" {
  description = "Região AWS dos recursos"
  value       = var.aws_region
}

output "aws_account_id" {
  description = "ID da conta AWS atual"
  value       = data.aws_caller_identity.current.account_id
}

output "aws_iam_user_arn" {
  description = "ARN do usuário/role IAM atual"
  value       = data.aws_caller_identity.current.arn
}

output "s3_bucket_name" {
  description = "Nome do bucket S3 para imagens e metadados"
  value       = aws_s3_bucket.data.id
}

output "s3_bucket_arn" {
  description = "ARN do bucket S3"
  value       = aws_s3_bucket.data.arn
}

output "vector_bucket_name" {
  description = "Nome do bucket S3 Vectors"
  value       = local.vector_bucket_name
}

output "vector_index_name" {
  description = "Nome do índice vetorial"
  value       = var.vector_index_name
}

output "iam_policy_arn" {
  description = "ARN da policy IAM da aplicação"
  value       = aws_iam_policy.app_policy.arn
}

output "env_file_snippet" {
  description = "Snippet para copiar para o arquivo .env"
  value       = <<-EOT
    # Cole no seu .env:
    AWS_REGION=${var.aws_region}
    AWS_ACCOUNT_ID=${data.aws_caller_identity.current.account_id}
    S3_BUCKET=${aws_s3_bucket.data.id}
    VECTOR_BUCKET_NAME=${local.vector_bucket_name}
    VECTOR_INDEX_NAME=${var.vector_index_name}
    BEDROCK_MODEL_ID=${var.bedrock_embedding_model_id}
    LLM_MODEL_ID=${var.bedrock_llm_model_id}
    API_SEARCH_URL=${aws_apigatewayv2_api.api.api_endpoint}/search
  EOT
}

output "api_gateway_url" {
  description = "URL pública da API via API Gateway"
  value       = aws_apigatewayv2_api.api.api_endpoint
}

output "lambda_function_name" {
  description = "Nome da função Lambda"
  value       = aws_lambda_function.api.function_name
}
