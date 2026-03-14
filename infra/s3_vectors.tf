# Amazon S3 Vectors — Armazenamento vetorial para busca semântica
#
# CONCEITO (S3 Vectors):
#   S3 Vectors é um serviço da AWS que armazena e busca vetores
#   de embedding diretamente, sem precisar de um banco vetorial
#   externo (como Pinecone, Weaviate, etc).
#
#   Componentes:
#   - Vector Bucket: container para índices vetoriais
#   - Index: índice com configuração de dimensão e métrica de distância
#
# NOTA: O recurso aws_s3vectors_vector_bucket e aws_s3vectors_index
#   podem não estar disponíveis em todas as versões do provider AWS.
#   Se o provider não suportar, use o script ensure_s3vectors_resources()
#   em scripts/ingest_vectors_s3.py, que cria via boto3.

# ── Configuração via null_resource + AWS CLI ─────────────

# CONCEITO (null_resource + provisioner):
#   Quando o Terraform não tem um resource nativo para um serviço,
#   usamos null_resource com provisioners para executar comandos CLI.
#   Isso é um padrão comum para serviços novos da AWS.

resource "null_resource" "s3vectors_bucket" {
  # Recria se qualquer variável mudar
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

  # CONCEITO: O destroy provisioner limpa o recurso ao rodar terraform destroy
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
