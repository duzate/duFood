# Mapeamento de Estado (State Migration)
#
# Estes blocos garantem que o terraform reconheça os recursos da arquitetura antiga 
# (diretório `infra`) agora encapsulados nos módulos `storage` e `api`.
# Sem isso, o Terraform tentaria DESTRUIR os buckets e RECRIÁ-LOS com os novos nomes modulares.

# Storage
moved {
  from = aws_s3_bucket.data
  to   = module.storage.aws_s3_bucket.this
}
moved {
  from = aws_s3_bucket_versioning.data
  to   = module.storage.aws_s3_bucket_versioning.this
}
moved {
  from = aws_s3_bucket_server_side_encryption_configuration.data
  to   = module.storage.aws_s3_bucket_server_side_encryption_configuration.this
}
moved {
  from = aws_s3_bucket_public_access_block.data
  to   = module.storage.aws_s3_bucket_public_access_block.this
}
moved {
  from = aws_s3_bucket_lifecycle_configuration.data
  to   = module.storage.aws_s3_bucket_lifecycle_configuration.this
}

moved {
  from = null_resource.s3vectors_bucket
  to   = module.storage.null_resource.s3vectors_bucket
}
moved {
  from = null_resource.s3vectors_index
  to   = module.storage.null_resource.s3vectors_index
}
moved {
  from = null_resource.populate_vectors
  to   = module.storage.null_resource.populate_vectors
}

# API / Lambda
moved {
  from = aws_iam_role.lambda_exec
  to   = module.api.aws_iam_role.this
}
moved {
  from = aws_iam_role_policy_attachment.lambda_logs
  to   = module.api.aws_iam_role_policy_attachment.lambda_logs
}
moved {
  from = aws_iam_role_policy_attachment.lambda_app
  to   = module.api.aws_iam_role_policy_attachment.lambda_app
}
moved {
  from = aws_iam_policy.app_policy
  to   = module.api.aws_iam_policy.this
}
moved {
  from = aws_lambda_function.api
  to   = module.api.aws_lambda_function.this
}
moved {
  from = aws_cloudwatch_log_group.lambda
  to   = module.api.aws_cloudwatch_log_group.this
}
moved {
  from = null_resource.lambda_package
  to   = module.api.null_resource.lambda_package
}

# API Gateway
moved {
  from = aws_apigatewayv2_api.api
  to   = module.api.aws_apigatewayv2_api.this
}
moved {
  from = aws_apigatewayv2_stage.default
  to   = module.api.aws_apigatewayv2_stage.this
}
moved {
  from = aws_apigatewayv2_integration.lambda
  to   = module.api.aws_apigatewayv2_integration.this
}
moved {
  from = aws_apigatewayv2_route.catch_all
  to   = module.api.aws_apigatewayv2_route.this
}
moved {
  from = aws_lambda_permission.apigw
  to   = module.api.aws_lambda_permission.apigw
}
moved {
  from = aws_lambda_function_url.api
  to   = module.api.aws_lambda_function_url.this
}

# ECR Migration
moved {
  from = module.api.aws_ecr_repository.this
  to   = module.api.module.ecr[0].aws_ecr_repository.this
}
