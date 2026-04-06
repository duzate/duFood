# ── ECR Repository ─────────────────────────────────────────────────────────────
resource "aws_ecr_repository" "this" {
  count = var.package_type == "Image" ? 1 : 0
  name  = "${var.project_name}-${var.environment}-api"

  image_tag_mutability = "MUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = { Name = "${var.project_name}-${var.environment}-ecr" }
}

# ── Lambda & API Gateway Module ───────────────────────────────────────────────

resource "null_resource" "lambda_package" {
  triggers = {
    # Em produção, preferível acionar o script via CI/CD, 
    # mas mantemos o trigger no código para facilitar o dev flow
    code_hash         = sha1(join("", [for f in fileset("${path.module}/../../../api", "**") : filesha1("${path.module}/../../../api/${f}")]))
    requirements_hash = filesha1("${path.module}/../../../api/requirements-lambda.txt")
    run_sh_hash       = filesha1("${path.module}/../../../run.sh")
  }

  provisioner "local-exec" {
    command = var.package_type == "Zip" ? "bash ${path.module}/../../../scripts/build_lambda.sh" : "echo 'Skipping zip build (Image mode)'"
  }
}

resource "aws_lambda_function" "this" {
  function_name = "${var.project_name}-${var.environment}-api"
  role          = aws_iam_role.this.arn
  
  # Seleção automática de empacotamento
  package_type = var.package_type
  image_uri    = var.package_type == "Image" ? var.image_uri : null
  
  # Handler e Filename só existem no modo Zip
  handler      = var.package_type == "Zip" ? "run.sh" : null
  filename     = var.package_type == "Zip" ? var.lambda_zip_path : null
  source_code_hash = var.package_type == "Zip" ? base64sha256(join("", concat(
    [for f in fileset("${path.module}/../../../api", "**") : filesha1("${path.module}/../../../api/${f}")],
    [filesha1("${path.module}/../../../run.sh")]
  ))) : null

  runtime = var.package_type == "Zip" ? "python3.12" : null
  
  # Em modo Zip, o LWA entra via Layer. No Docker, ele é copiado no Dockerfile.
  layers = var.package_type == "Zip" ? ["arn:aws:lambda:us-east-1:753240598075:layer:LambdaAdapterLayerX86:26"] : []

  timeout     = 180
  memory_size = var.lambda_memory_size

  depends_on = [null_resource.lambda_package]

  environment {
    variables = {
      S3_BUCKET          = var.s3_bucket_id
      VECTOR_BUCKET_NAME = var.vector_bucket_name
      VECTOR_INDEX_NAME  = var.vector_index_name
      BEDROCK_MODEL_ID   = var.bedrock_embedding_model_id
      LLM_MODEL_ID       = var.bedrock_llm_model_id
      LLM_MAX_TOKENS     = tostring(var.llm_max_tokens)
      OUTPUT_DIMENSION   = tostring(var.vector_dimension)
      TOP_K_DEFAULT      = tostring(var.top_k_default)
      MAX_ROWS           = "1000"
      AWS_LAMBDA_EXEC_WRAPPER = "/opt/bootstrap"
      AWS_LWA_INVOKE_MODE     = "response_stream"
      PORT                    = "8000"
    }
  }

  tags = { Name = "${var.project_name}-${var.environment}-api" }
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/aws/lambda/${aws_lambda_function.this.function_name}"
  retention_in_days = var.environment == "prod" ? 30 : 7

  tags = { Name = "${var.project_name}-${var.environment}-logs" }
}

# ── API Gateway (HTTP API) ───────────────────────────────────────────────────

resource "aws_apigatewayv2_api" "this" {
  name          = "${var.project_name}-${var.environment}-api"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = var.cors_allowed_origins
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["Content-Type", "Authorization"]
    max_age       = 3600
  }

  lifecycle {
    precondition {
      condition     = var.environment == "prod" ? !contains(var.cors_allowed_origins, "*") : true
      error_message = "Em ambiente 'prod', não é permitido usar '*' nas origens do CORS."
    }
  }

  tags = { Name = "${var.project_name}-${var.environment}-api-gateway" }
}

resource "aws_apigatewayv2_stage" "this" {
  api_id      = aws_apigatewayv2_api.this.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_burst_limit = var.environment == "prod" ? 200 : 50
    throttling_rate_limit  = var.environment == "prod" ? 100 : 20
  }

  tags = { Name = "${var.project_name}-${var.environment}-stage" }
}

resource "aws_apigatewayv2_integration" "this" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.this.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "this" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "$default"
  target    = "integrations/${aws_apigatewayv2_integration.this.id}"
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.this.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}

# ── Lambda Function URL (Para Streaming) ─────────────────────────────────────

resource "aws_lambda_function_url" "this" {
  function_name      = aws_lambda_function.this.function_name
  authorization_type = "NONE"
  invoke_mode        = "RESPONSE_STREAM"

  cors {
    allow_credentials = true
    allow_origins     = ["*"]
    allow_methods     = ["*"]
    allow_headers     = ["content-type", "x-amz-date", "authorization", "x-amz-security-token", "x-amz-content-sha256"]
    max_age           = 86400
  }
}

resource "aws_lambda_permission" "url" {
  statement_id           = "AllowFunctionUrlInvoke"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.this.function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}
