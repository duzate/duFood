# ── ECR Module ─────────────────────────────────────────────────────────────

variable "repository_name" {
  description = "Nome do repositório ECR"
  type        = string
}

resource "aws_ecr_repository" "this" {
  name = var.repository_name

  image_tag_mutability = "MUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }

  tags = { Name = "${var.repository_name}-ecr" }
}

output "repository_url" {
  value = aws_ecr_repository.this.repository_url
}

output "repository_arn" {
  value = aws_ecr_repository.this.arn
}
