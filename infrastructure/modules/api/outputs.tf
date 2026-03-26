output "api_gateway_url" {
  description = "Base URL for the HTTP API Gateway"
  value       = aws_apigatewayv2_stage.this.invoke_url
}

output "lambda_function_url" {
  description = "Direct Function URL for Lambda (Streaming enabled)"
  value       = aws_lambda_function_url.this.function_url
}

output "lambda_function_name" {
  description = "Nome da função Lambda"
  value       = aws_lambda_function.this.function_name
}

output "iam_policy_arn" {
  description = "ARN da policy IAM da aplicação"
  value       = aws_iam_policy.this.arn
}
