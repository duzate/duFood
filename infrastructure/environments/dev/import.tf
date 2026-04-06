# ── Resource Adoption (Import) ────────────────────────────────────────────────
#
# Use estes blocos para que o Terraform assuma o controle de recursos que já existem 
# na AWS, mas que por algum motivo não estão no estado (ex: falha de migração ou criação manual).

import {
  to = module.api.aws_lambda_function.this
  id = "dufood-dev-api"
}

import {
  to = module.api.module.ecr[0].aws_ecr_repository.this
  id = "dufood-dev-api"
}
