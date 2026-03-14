# Amazon S3 — Bucket para imagens e metadados
#
# CONCEITO (S3 Bucket):
#   O S3 é o serviço de armazenamento de objetos da AWS.
#   Neste projeto, armazenamos:
#   - images/     → fotos das receitas (JPG)
#   - metadata/   → metadados em JSONL (título, ingredientes, etc)
#   - checkpoints → progresso da ingestão
#
# 💸 CUSTO:
#   S3 Standard: ~$0.023/GB/mês. Para imagens e JSONL (~1-2 GB), custo mínimo.
#   SSE-S3 (AES-256) é gratuito. KMS tem custo por chamada — usamos SSE-S3 aqui.

resource "aws_s3_bucket" "data" {
  bucket = local.s3_bucket_name

  # CONCEITO (lifecycle prevent_destroy):
  #   Impede que `terraform destroy` apague o bucket com dados.
  #   Para remover de verdade, comente este bloco antes de destruir.
  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Name = "${var.project_name}-${var.environment}-data"
  }
}

# CONCEITO (Versionamento):
#   Manter versões anteriores dos objetos permite recuperar dados
#   acidentalmente sobrescritos ou deletados.
#   Em dev desativamos para economizar espaço.
resource "aws_s3_bucket_versioning" "data" {
  bucket = aws_s3_bucket.data.id

  versioning_configuration {
    status = var.environment == "prod" ? "Enabled" : "Suspended"
  }
}

# CONCEITO (Criptografia Server-Side — SSE-S3):
#   SSE-S3 usa AES-256 e é gratuito (sem custo de chamadas de API).
#   SSE-KMS é mais seguro mas cobra por chamada (~$0.03/10k requisições).
#   Para este projeto, SSE-S3 é suficiente e mais econômico.
resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256" # SSE-S3 — gratuito
    }
  }
}

# CONCEITO (Bloquear acesso público):
#   As imagens são acessadas via presigned URLs (URLs temporárias),
#   não via acesso público direto ao bucket. Mantemos tudo privado.
resource "aws_s3_bucket_public_access_block" "data" {
  bucket = aws_s3_bucket.data.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# CONCEITO (Lifecycle Rule — controle de custo):
#   Em dev, deletamos objetos temporários (checkpoints) após 30 dias
#   para evitar acúmulo de armazenamento pago desnecessário.
resource "aws_s3_bucket_lifecycle_configuration" "data" {
  count  = var.environment == "dev" ? 1 : 0
  bucket = aws_s3_bucket.data.id

  rule {
    id     = "delete-old-checkpoints"
    status = "Enabled"

    filter {
      prefix = "checkpoints/"
    }

    expiration {
      days = 30
    }
  }
}
