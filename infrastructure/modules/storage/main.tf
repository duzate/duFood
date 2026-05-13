# ── Storage Module ─────────────────────────────────────────────────────────────

locals {
  s3_bucket_name     = "${var.project_name}-data-${var.environment}"
  vector_bucket_name = "${var.project_name}-vectors-${var.environment}"
}

# ── S3 Bucket ────────────────────────────────────────────────────────────────
resource "aws_s3_bucket" "this" {
  bucket = local.s3_bucket_name

  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Name        = "${var.project_name}-${var.environment}-data"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id

  versioning_configuration {
    status = var.environment == "prod" ? "Enabled" : "Suspended"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket = aws_s3_bucket.this.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "this" {
  count  = var.environment == "dev" ? 1 : 0
  bucket = aws_s3_bucket.this.id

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

# ── S3 Vectors ───────────────────────────────────────────────────────────────
resource "null_resource" "s3vectors_bucket" {
  triggers = {
    vector_bucket_name = local.vector_bucket_name
    region             = var.aws_region
  }

  provisioner "local-exec" {
    command = <<-EOT
      aws s3vectors create-vector-bucket \
        --vector-bucket-name ${local.vector_bucket_name} \
        --region ${var.aws_region} \
      || echo "Vector bucket já existe (ignorando)"
    EOT
  }

  provisioner "local-exec" {
    when    = destroy
    command = <<-EOT
      aws s3vectors delete-vector-bucket \
        --vector-bucket-name ${self.triggers.vector_bucket_name} \
        --region ${self.triggers.region} \
      || echo "Falha ao deletar vector bucket (pode precisar deletar indices primeiro)"
    EOT
  }
}

resource "null_resource" "s3vectors_index" {
  depends_on = [null_resource.s3vectors_bucket]

  triggers = {
    vector_bucket_name = local.vector_bucket_name
    index_name         = var.vector_index_name
    dimension          = var.vector_dimension
    distance_metric    = var.vector_distance_metric
    region             = var.aws_region
  }

  provisioner "local-exec" {
    command = <<-EOT
      aws s3vectors create-index \
        --vector-bucket-name ${local.vector_bucket_name} \
        --index-name ${var.vector_index_name} \
        --data-type float32 \
        --dimension ${var.vector_dimension} \
        --distance-metric ${var.vector_distance_metric} \
        --region ${var.aws_region} \
      || echo "Índice vetorial já existe (ignorando)"
    EOT
  }

  provisioner "local-exec" {
    when    = destroy
    command = <<-EOT
      aws s3vectors delete-index \
        --vector-bucket-name ${self.triggers.vector_bucket_name} \
        --index-name ${self.triggers.index_name} \
        --region ${self.triggers.region} \
      || echo "Falha ao deletar index"
    EOT
  }
}

resource "null_resource" "populate_vectors" {
  depends_on = [null_resource.s3vectors_index]

  triggers = {
    vector_bucket_name = local.vector_bucket_name
    index_name         = var.vector_index_name
  }

  provisioner "local-exec" {
    # NOTA: Removido export AWS_PROFILE=duzate hardcoded. A esteira CI/CD
    # ou o ambiente local devem prover as variáveis de credenciais padrão.
    command = <<-EOT
      cd `git rev-parse --show-toplevel 2>/dev/null || echo "../../.."`
      
      has_data=`aws s3vectors get-vectors --vector-bucket-name ${local.vector_bucket_name} --index-name ${var.vector_index_name} --keys '0' --query 'length(vectors)' --output text 2>/dev/null || echo "0"`
      
      if [ "\$has_data" -eq "0" ]; then
        echo "========================================="
        echo "Índice vetorial vazio. Iniciando ingestão..."
        echo "========================================="
        
        # Opcional: source do arquivo .env se ele existir localmente
        if [ -f "\$PWD/.env" ]; then
          set -a
          source \$PWD/.env
          set +a
        fi
        
        bash scripts/run_ingestion.sh
      else
        echo "========================================="
        echo "Índice vetorial já contém dados. Ignorando ingestão."
        echo "========================================="
      fi
    EOT
  }
}
