# duFood — Assistente de Receitas Inteligente (RAG)

Aplicação de recomendação de receitas com **RAG (Retrieval-Augmented Generation)** usando AWS.

## Visão Geral

O projeto permite:

- buscar receitas por ingredientes/pergunta
- recuperar receitas por similaridade vetorial
- exibir resposta do assistente e receitas relacionadas
- mostrar imagem da receita via S3

Arquitetura:

- **Backend:** FastAPI (`/search`, `/retrieve`, `/search/stream`)
- **Frontend:** Streamlit
- **Embeddings:** Amazon Bedrock (Titan / Cohere)
- **Banco vetorial:** Amazon S3 Vectors
- **Metadados e imagens:** Amazon S3
- **LLM:** Amazon Bedrock (Nova / Claude)
- **Infraestrutura:** Terraform

> Para diagramas detalhados, veja [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Estrutura

```text
api/                        # Backend FastAPI
  config.py                 # Configuração via env vars (12-Factor)
  main.py                   # Endpoints HTTP
  rag_pipeline.py           # Pipeline RAG (retrieve + generate)
  index_metrics.py          # Métricas do índice vetorial
frontend/
  streamlit_app.py          # Interface do usuário
scripts/
  ingest_vectors_s3.py      # Ingestão de embeddings
  upload_images_s3.py       # Upload de imagens para S3
  evaluate_index_metrics.py # Avaliação do índice
  diagnostics/              # Scripts de diagnóstico
infra/                      # Terraform (IaC)
  main.tf                   # Provider AWS + backend
  variables.tf              # Variáveis configuráveis
  s3.tf                     # Bucket S3 (dados)
  s3_vectors.tf             # S3 Vectors (índice vetorial)
  iam.tf                    # IAM roles e policies
  outputs.tf                # Outputs úteis
tests/                      # Testes organizados por módulo
  conftest.py               # Fixtures compartilhadas
docs/
  ARCHITECTURE.md           # Diagrama de arquitetura
  plans/                    # Planos de implementação
  project/                  # Descrição do projeto
```

## Requisitos

- Python 3.12+
- AWS credenciais configuradas
- Acesso aos modelos Bedrock usados
- Dataset zipado (ex.: `archive.zip`)
- Terraform >= 1.5 (para infraestrutura)

## Setup (Conda recomendado)

```bash
conda create -n py-global python=3.12 -y
conda activate py-global
pip install -r requirements.txt
```

## Infraestrutura (Terraform)

```bash
cd infra/
cp terraform.tfvars.example terraform.tfvars
# Edite terraform.tfvars com seus valores

terraform init
terraform plan
terraform apply
```

Os outputs do Terraform incluem um snippet para o `.env`:

```bash
terraform output env_file_snippet
```

## Variáveis de Ambiente

Configure no arquivo `.env` (ignorado pelo git):

```env
AWS_REGION=us-east-1
S3_BUCKET=seu-bucket
VECTOR_BUCKET_NAME=seu-vector-bucket
VECTOR_INDEX_NAME=recipes-index
BEDROCK_MODEL_ID=amazon.titan-embed-text-v2:0
LLM_MODEL_ID=amazon.nova-micro-v1:0
LLM_MAX_TOKENS=400
OUTPUT_DIMENSION=1024
TOP_K_DEFAULT=3
MAX_ROWS=1000
API_SEARCH_URL=http://localhost:8000/search
```

## Ingestão

1) Upload de imagens para S3:

```bash
python scripts/upload_images_s3.py \
  --images-dir "<pasta_imagens>" \
  --bucket "$S3_BUCKET" \
  --region "$AWS_REGION" \
  --images-prefix images \
  --metadata-prefix metadata \
  --workers 8
```

2) Ingestão vetorial no S3 Vectors:

```bash
python scripts/ingest_vectors_s3.py \
  --zip-path "<dataset.zip>" \
  --bucket "$S3_BUCKET" \
  --region "$AWS_REGION" \
  --max-rows 1000 \
  --batch-size 32 \
  --workers 4 \
  --metadata-prefix metadata \
  --output-dimension "$OUTPUT_DIMENSION" \
  --bedrock-model-id "$BEDROCK_MODEL_ID" \
  --vector-bucket-name "$VECTOR_BUCKET_NAME" \
  --vector-index-name "$VECTOR_INDEX_NAME" \
  --checkpoint-key "metadata/checkpoints/ingest_checkpoint.json"
```

## Execução

Backend:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

Frontend:

```bash
streamlit run frontend/streamlit_app.py
```

## Testes

```bash
pytest -v
```

66 testes cobrindo: config, pipeline RAG, endpoints FastAPI, scripts de ingestão, frontend e contratos de API.
