# Amazon S3 — Bucket para imagens e metadados
#
# CONCEITO (S3 Bucket):
#   O S3 é o serviço de armazenamento de objetos da AWS.
#   Neste projeto, armazenamos:
#   - images/     → fotos das receitas (JPG)
#   - metadata/   → metadados em JSONL (título, ingredientes, etc)
#   - checkpoints → progresso da ingestão

resource "aws_s3_bucket" "data" {
  bucket = local.s3_bucket_name

  # CONCEITO (force_destroy):
  #   Se true, o Terraform pode destruir o bucket mesmo com objetos dentro.
  #   Útil em dev/estudo, mas PERIGOSO em produção.
  force_destroy = var.environment != "prod"

  tags = {
    Name = "${var.project_name}-data"
  }
}

# CONCEITO (Versionamento):
#   Manter versões anteriores dos objetos permite recuperar dados
#   acidentalmente sobrescritos ou deletados.
resource "aws_s3_bucket_versioning" "data" {
  bucket = aws_s3_bucket.data.id

  versioning_configuration {
    status = var.environment == "prod" ? "Enabled" : "Suspended"
  }
}

# CONCEITO (Criptografia Server-Side):
#   Todos os objetos são criptografados automaticamente no lado do servidor.
#   SSE-S3 usa chaves gerenciadas pela AWS (sem custo adicional).
resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
    bucket_key_enabled = true
  }
}

# CONCEITO (Bloquear acesso público):
#   As imagens são acessadas via presigned URLs (URLs temporárias),
#   não via acesso público direto ao bucket.
resource "aws_s3_bucket_public_access_block" "data" {
  bucket = aws_s3_bucket.data.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
