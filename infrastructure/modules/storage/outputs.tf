output "s3_bucket_id" {
  description = "Nome do bucket S3 para imagens e metadados"
  value       = aws_s3_bucket.this.id
}

output "s3_bucket_arn" {
  description = "ARN do bucket S3"
  value       = aws_s3_bucket.this.arn
}

output "vector_bucket_name" {
  description = "Nome do bucket S3 Vectors"
  value       = local.vector_bucket_name
}

output "vector_index_name" {
  description = "Nome do índice vetorial"
  value       = var.vector_index_name
}
