# AWS Lambda + API Gateway para servir a API FastAPI
#
# CONCEITO (Serverless com Lambda):
#   Lambda executa código sem gerenciar servidores.
#   💸 CUSTO: ~$0.20 por 1M requisições + tempo de execução (por ms).
#   Free tier: 1M req/mês e 400.000 GB-s de computação — suficiente para estudo.
#
# Arquitetura:
#   Browser → API Gateway (HTTP API) → Lambda (FastAPI + Mangum) → Bedrock/S3

# ── IAM Role para o Lambda ───────────────────────────────

data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda_exec" {
  name               = "${var.project_name}-${var.environment}-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json

  tags = { Name = "${var.project_name}-${var.environment}-lambda-role" }
}

# Permissão para escrever logs no CloudWatch (incluída na role básica do Lambda)
resource "aws_iam_role_policy_attachment" "lambda_logs" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# Permissões da aplicação (S3, S3 Vectors, Bedrock)
resource "aws_iam_role_policy_attachment" "lambda_app" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = aws_iam_policy.app_policy.arn
}

# ── Lambda Function ──────────────────────────────────────

resource "aws_lambda_function" "api" {
  function_name = "${var.project_name}-${var.environment}-api"
  role          = aws_iam_role.lambda_exec.arn
  handler       = "api.lambda_handler.handler"
  runtime       = "python3.12"

  # 💸 CUSTO: timeout e memória impactam diretamente no custo.
  #   Timeout longo só importa se a requisição realmente demora (Bedrock streaming).
  #   128MB é o mínimo — FastAPI com boto3 precisa de pelo menos 256MB.
  timeout     = 120
  memory_size = var.lambda_memory_size

  # O pacote zip é criado e enviado pelo CI/CD via deploy.yml
  filename         = var.lambda_zip_path
  source_code_hash = filebase64sha256(var.lambda_zip_path)

  environment {
    variables = {
      AWS_REGION_NAME    = var.aws_region
      S3_BUCKET          = aws_s3_bucket.data.id
      VECTOR_BUCKET_NAME = local.vector_bucket_name
      VECTOR_INDEX_NAME  = var.vector_index_name
      BEDROCK_MODEL_ID   = var.bedrock_embedding_model_id
      LLM_MODEL_ID       = var.bedrock_llm_model_id
      LLM_MAX_TOKENS     = tostring(var.llm_max_tokens)
      OUTPUT_DIMENSION   = tostring(var.vector_dimension)
      TOP_K_DEFAULT      = tostring(var.top_k_default)
      MAX_ROWS           = "1000"
    }
  }

  # CONCEITO (lifecycle ignore_changes):
  #   Impede que o Terraform reaplique mudanças de arquivos locais que
  #   não existem no CI — o source_code_hash cuida de detectar mudanças reais.
  lifecycle {
    ignore_changes = [filename]
  }

  tags = { Name = "${var.project_name}-${var.environment}-api" }
}

# ── CloudWatch Log Group ─────────────────────────────────
# 💸 CUSTO: Logs tem custo de armazenamento ($0.03/GB).
#   Configuramos retenção de 7 dias em dev e 30 dias em prod.

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${aws_lambda_function.api.function_name}"
  retention_in_days = var.environment == "prod" ? 30 : 7

  tags = { Name = "${var.project_name}-${var.environment}-logs" }
}

# ── API Gateway (HTTP API) ───────────────────────────────

# CONCEITO (HTTP API vs REST API):
#   - HTTP API: mais barato ($1/M req vs $3.50/M req), mais rápido, ideal para Lambda
#   - REST API: mais features (caching, WAF), mas mais caro e complexo
#   💸 Usamos HTTP API — mesma função, muito mais econômico.

resource "aws_apigatewayv2_api" "api" {
  name          = "${var.project_name}-${var.environment}-api"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["Content-Type", "Authorization"]
    max_age       = 3600
  }

  tags = { Name = "${var.project_name}-${var.environment}-api-gateway" }
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.api.id
  name        = "$default"
  auto_deploy = true

  # CONCEITO (Throttling):
  #   Limita requisições por segundo para proteger o Lambda de picos
  #   e evitar custos inesperados por tráfego excessivo/ataques.
  default_route_settings {
    throttling_burst_limit = 50
    throttling_rate_limit  = 20
  }

  tags = { Name = "${var.project_name}-${var.environment}-stage" }
}

resource "aws_apigatewayv2_integration" "lambda" {
  api_id                 = aws_apigatewayv2_api.api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.api.invoke_arn
  payload_format_version = "2.0"
}

# CONCEITO (Catch-all route $default):
#   Captura TODAS as requisições e encaminha ao Lambda.
#   O FastAPI dentro do Lambda faz o roteamento real (/search, /retrieve, etc).
resource "aws_apigatewayv2_route" "catch_all" {
  api_id    = aws_apigatewayv2_api.api.id
  route_key = "$default"
  target    = "integrations/${aws_apigatewayv2_integration.lambda.id}"
}

# Permissão para o API Gateway invocar o Lambda
resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.api.execution_arn}/*/*"
}
