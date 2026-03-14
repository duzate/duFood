# IAM — Roles e Policies para acesso aos serviços AWS
#
# CONCEITO (IAM - Identity and Access Management):
#   IAM controla QUEM pode fazer O QUÊ na AWS.
#   - Role: identidade que pode ser assumida por serviços/usuários
#   - Policy: documento JSON que define permissões (Allow/Deny)
#
# CONCEITO (Least Privilege):
#   Cada role deve ter apenas as permissões mínimas necessárias.
#   Nunca usar AdministratorAccess em produção.

# ── Policy para a aplicação (API + Scripts) ──────────────

# CONCEITO (IAM Policy Document):
#   Políticas IAM usam formato JSON com:
#   - Effect: Allow ou Deny
#   - Action: operações permitidas (s3:GetObject, bedrock:InvokeModel, etc)
#   - Resource: ARNs dos recursos afetados ("*" = todos, mas evite em prod)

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
      "s3:DeleteObject",
    ]
    resources = [
      aws_s3_bucket.data.arn,
      "${aws_s3_bucket.data.arn}/*",
    ]
  }

  # S3 Vectors — operações vetoriais
  statement {
    sid    = "S3VectorsAccess"
    effect = "Allow"
    actions = [
      "s3vectors:CreateVectorBucket",
      "s3vectors:CreateIndex",
      "s3vectors:PutVectors",
      "s3vectors:QueryVectors",
      "s3vectors:GetVectors",
      "s3vectors:ListVectors",
      "s3vectors:DeleteVectors",
      "s3vectors:GetIndex",
      "s3vectors:ListIndexes",
    ]
    resources = ["*"]
  }

  # Bedrock — invocar modelos de embedding e LLM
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
    ]
  }
}

resource "aws_iam_policy" "app_policy" {
  name        = "${var.project_name}-${var.environment}-app-policy"
  description = "Permissões para a aplicação duFood (S3, S3 Vectors, Bedrock)"
  policy      = data.aws_iam_policy_document.app_policy.json

  tags = {
    Name = "${var.project_name}-app-policy"
  }
}

# ── IAM User para desenvolvimento local ─────────────────

# CONCEITO (IAM User vs Role):
#   Em produção, usamos Roles (assumidas por EC2/Lambda/ECS).
#   Em desenvolvimento local, um IAM User com access keys
#   é mais prático para configurar via AWS CLI.

resource "aws_iam_user" "app_user" {
  count = var.environment == "dev" ? 1 : 0
  name  = "${var.project_name}-${var.environment}-app-user"

  tags = {
    Name = "${var.project_name}-app-user"
  }
}

resource "aws_iam_user_policy_attachment" "app_user" {
  count      = var.environment == "dev" ? 1 : 0
  user       = aws_iam_user.app_user[0].name
  policy_arn = aws_iam_policy.app_policy.arn
}
