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
      cd `git rev-parse --show-toplevel 2>/dev/null || echo "../../.."`
      if [ -f ".env" ]; then set -a; source .env; set +a; fi

      aws s3vectors create-vector-bucket \
        --vector-bucket-name ${local.vector_bucket_name} \
        --region ${var.aws_region} \
      || echo "Vector bucket já existe (ignorando)"
    EOT
  }

  provisioner "local-exec" {
    when    = destroy
    command = <<-EOT
      cd `git rev-parse --show-toplevel 2>/dev/null || echo "../../.."`
      if [ -f ".env" ]; then set -a; source .env; set +a; fi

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
      cd `git rev-parse --show-toplevel 2>/dev/null || echo "../../.."`
      if [ -f ".env" ]; then set -a; source .env; set +a; fi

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
      cd `git rev-parse --show-toplevel 2>/dev/null || echo "../../.."`
      if [ -f ".env" ]; then set -a; source .env; set +a; fi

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
    environment = {
      S3_BUCKET          = aws_s3_bucket.this.id
      DATASET_ZIP        = "dataset.zip" # Caminho relativo à raiz do projeto
      VECTOR_BUCKET_NAME = local.vector_bucket_name
      VECTOR_INDEX_NAME  = var.vector_index_name
      IMAGES_DIR         = "api/data/images" # Ajuste se necessário
      AWS_REGION         = var.aws_region
      BEDROCK_MODEL_ID   = "cohere.embed-v4:0"
      OUTPUT_DIMENSION   = tostring(var.vector_dimension)
      MAX_ROWS           = "1000"
      BATCH_SIZE         = "50"
      INGEST_WORKERS     = "10"
      IMAGES_WORKERS     = "10"
      VECTORS_PREFIX     = "vectors/"
      METADATA_PREFIX    = "metadata/"
      CHECKPOINT_KEY     = "checkpoints/ingestion.json"
      IMAGES_PREFIX      = "recipes/"
    }

    command = <<-EOT
      cd `git rev-parse --show-toplevel 2>/dev/null || echo "../../.."`
      
      echo "Verificando dados no bucket de vetores: $VECTOR_BUCKET_NAME..."
      # Verifica se o bucket existe e se possui objetos. Se falhar (ex: NoSuchBucket), has_data continua vazio.
      has_data=`aws s3 ls s3://$VECTOR_BUCKET_NAME/ 2>/dev/null | head -n 1 || echo ""`
      
      if [ -z "$has_data" ]; then
        echo "========================================="
        echo "Ambiente vazio. Iniciando ingestao..."
        echo "========================================="
        
        # Opcional: source do arquivo .env se ele existir localmente
        if [ -f "$PWD/.env" ]; then
          set -a
          source $PWD/.env
          set +a
        fi
        
        # Verifica se o arquivo de dataset existe
        if [ ! -f "$DATASET_ZIP" ]; then
          echo "========================================="
          echo "AVISO: Arquivo $DATASET_ZIP nao encontrado."
          echo "Pule a ingestao automatica. Voce deve rodar os scripts manualmente"
          echo "quando o arquivo estiver disponivel."
          echo "========================================="
          exit 0
        fi

        bash scripts/run_ingestion.sh
      else
        echo "========================================="
        echo "Dados ja encontrados no bucket. Ignorando ingestao."
        echo "========================================="
      fi
    EOT
  }
}
