# Assistente de Receitas Inteligente (RAG)

Aplicacao de recomendacao de receitas com RAG usando AWS.

## Visao Geral

O projeto permite:

- buscar receitas por ingredientes/pergunta
- recuperar receitas por similaridade vetorial
- exibir resposta do assistente e receitas relacionadas
- mostrar imagem da receita via S3

Arquitetura atual (implementada):

- Backend: FastAPI (`/search`)
- Frontend: Streamlit
- Embeddings: Amazon Bedrock (`BEDROCK_MODEL_ID`, padrao Titan)
- Banco vetorial: **Amazon S3 Vectors**
- Metadados e imagens: Amazon S3
- Resposta final: LLM no Bedrock (`LLM_MODEL_ID`, padrao Claude Haiku com prefixo `us.`)

## Estrutura

```text
api/
frontend/
scripts/
tests/
docs/
  plans/
  project/
```

## Requisitos

- Python 3.12+
- AWS credenciais configuradas
- Acesso aos modelos Bedrock usados
- Dataset zipado (ex.: `archive.zip`)

## Variaveis de Ambiente

Configure no seu shell (ou em `.env`, que esta ignorado):

- `AWS_REGION`
- `S3_BUCKET`
- `VECTOR_BUCKET_NAME`
- `VECTOR_INDEX_NAME`
- `BEDROCK_MODEL_ID`
- `LLM_MODEL_ID`
- `LLM_MAX_TOKENS`
- `OUTPUT_DIMENSION`
- `TOP_K_DEFAULT`
- `MAX_ROWS`

Variaveis auxiliares:

- `API_SEARCH_URL` (frontend)
- `DATASET_ZIP` e `IMAGES_DIR` (scripts de ingestao)

## Setup (Conda recomendado)

```bash
conda create -n py-global python=3.12 -y
conda activate py-global
pip install -r requirements.txt
```

## Ingestao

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

2) Ingestao vetorial no S3 Vectors (limite de linhas configuravel):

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
  --vector-index-name "$VECTOR_INDEX_NAME"
```

## Execucao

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
pytest -q
```
