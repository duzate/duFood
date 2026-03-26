# Native Terraform tests for Terraform >= 1.6
# Módulo: API e Environments
# Rode com: terraform test

run "verify_api_variable_validation_prod_cors" {
  command = plan
  module  = "./modules/api"

  # Test fail on invalid CORS for prod
  variables {
    project_name               = "test-project"
    environment                = "prod"
    aws_region                 = "us-east-1"
    s3_bucket_id               = "mock-bucket"
    s3_bucket_arn              = "arn:aws:s3:::mock-bucket"
    vector_bucket_name         = "mock-vector"
    vector_index_name          = "mock-index"
    cors_allowed_origins       = ["*"]  # Deve falhar validação!
  }

  expect_failures = [
    var.cors_allowed_origins
  ]
}

run "verify_api_variable_validation_dev_cors" {
  command = plan
  module  = "./modules/api"

  variables {
    project_name               = "test-project"
    environment                = "dev"
    aws_region                 = "us-east-1"
    s3_bucket_id               = "mock-bucket"
    s3_bucket_arn              = "arn:aws:s3:::mock-bucket"
    vector_bucket_name         = "mock-vector"
    vector_index_name          = "mock-index"
    cors_allowed_origins       = ["*"]  # Deve passar em dev
  }

  assert {
    condition     = aws_apigatewayv2_api.this.cors_configuration[0].allow_origins == ["*"]
    error_message = "CORS asterisco não foi aplicado corretamente em dev"
  }
}

run "verify_storage_variable_validation" {
  command = plan
  module  = "./modules/storage"

  # Test fail on invalid environment name
  variables {
    project_name       = "test"
    environment        = "invalid-env" # Deve falhar
    aws_region         = "us-east-1"
  }

  expect_failures = [
    var.environment
  ]
}
