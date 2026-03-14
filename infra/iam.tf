# IAM — Roles e Policies para acesso aos serviços AWS
#
# CONCEITO (IAM - Identity and Access Management):
#   IAM controla QUEM pode fazer O QUÊ na AWS.
#   - Role: identidade que pode ser assumida por serviços (Lambda, EC2...)
#   - Policy: documento JSON que define permissões (Allow/Deny)
#
# CONCEITO (Least Privilege):
#   Cada role deve ter apenas as permissões mínimas necessárias.
#   Nunca usar AdministratorAccess em produção.
#
# DECISÃO: Removemos o IAM User para desenvolvimento local.
#   Em produção, o Lambda usa sua própria Role (mais seguro).
#   Para uso local, configure as credenciais via ~/.aws/credentials
#   usando a sua chave pessoal — não crie users extras no Terraform.

# ── Policy para a aplicação (Lambda) ─────────────────────

data "aws_iam_policy_document" "app_policy" {
  # S3 — leitura e escrita no bucket de dados
  statement {
    sid    = "S3DataBucketAccess"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:ListBucket",
      "s3:HeadObject",
    ]
    resources = [
      aws_s3_bucket.data.arn,
      "${aws_s3_bucket.data.arn}/*",
    ]
  }

  # S3 Vectors — operações vetoriais (somente as necessárias em runtime)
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

  # Bedrock — invocar modelos de embedding e LLM
  # 💸 CUSTO: cobra por token de input/output nos modelos invocados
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
      # Cross-region inference prefix (us.)
      "arn:aws:bedrock:${var.aws_region}::foundation-model/us.${var.bedrock_embedding_model_id}",
      "arn:aws:bedrock:${var.aws_region}::foundation-model/us.${var.bedrock_llm_model_id}",
    ]
  }

  # CloudWatch Logs — gerado automaticamente pelo Lambda Basic Execution Role
  # (já incluído via aws_iam_role_policy_attachment.lambda_logs)
}

resource "aws_iam_policy" "app_policy" {
  name        = "${var.project_name}-${var.environment}-app-policy"
  description = "Permissões para a aplicação duFood (S3, S3 Vectors, Bedrock)"
  policy      = data.aws_iam_policy_document.app_policy.json

  # Evita deleção acidental da policy enquanto attachada a outros recursos
  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Name = "${var.project_name}-${var.environment}-app-policy"
  }
}
