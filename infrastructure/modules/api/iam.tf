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

resource "aws_iam_role" "this" {
  name               = "${var.project_name}-${var.environment}-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json

  tags = { Name = "${var.project_name}-${var.environment}-lambda-role" }
}

resource "aws_iam_role_policy_attachment" "lambda_logs" {
  role       = aws_iam_role.this.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "lambda_app" {
  role       = aws_iam_role.this.name
  policy_arn = aws_iam_policy.this.arn
}

data "aws_iam_policy_document" "app_policy" {
  statement {
    sid    = "S3DataBucketAccess"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:ListBucket",
      "s3:HeadObject",
    ]
    # Usando ARN passado como variável pelo modulo storage
    resources = [
      var.s3_bucket_arn,
      "${var.s3_bucket_arn}/*",
    ]
  }

  statement {
    sid    = "S3VectorsAccess"
    effect = "Allow"
    actions = [
      "s3vectors:QueryVectors",
      "s3vectors:GetVectors",
      "s3vectors:PutVectors",
      "s3vectors:DeleteVectors",
      "s3vectors:GetIndex",
      "s3vectors:ListIndexes",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "BedrockInvokeModels"
    effect = "Allow"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
    ]
    resources = [
      "arn:aws:bedrock:${var.aws_region}::foundation-model/${var.bedrock_embedding_model_id}",
      "arn:aws:bedrock:${var.aws_region}::foundation-model/${var.bedrock_llm_model_id}",
      "arn:aws:bedrock:${var.aws_region}::foundation-model/us.${var.bedrock_embedding_model_id}",
      "arn:aws:bedrock:${var.aws_region}::foundation-model/us.${var.bedrock_llm_model_id}",
    ]
  }
}

resource "aws_iam_policy" "this" {
  name        = "${var.project_name}-${var.environment}-app-policy"
  description = "Permissões para a aplicação duFood (S3, S3 Vectors, Bedrock)"
  policy      = data.aws_iam_policy_document.app_policy.json

  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Name = "${var.project_name}-${var.environment}-app-policy"
  }
}
