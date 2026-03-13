# Design - Assistente de Receitas Inteligente com RAG

Data: 2026-03-12
Status: Aprovado

## Objetivo

Construir uma V1 de portfólio, funcional localmente, mantendo a stack alvo:

- Streamlit (frontend)
- FastAPI (backend de consulta)
- AWS S3 (imagens, vetores e metadados)
- Cohere `embed-v4.0` (embeddings)

Escopo aprovado da V1:

- ingestao via scripts (sem rota de ingestao)
- processamento das primeiras 1000 linhas do CSV
- busca semantica com retorno de imagem no S3

## Decisao de abordagem

Abordagem escolhida: **Local-first com stack-alvo AWS**.

Motivo: maximiza velocidade de entrega para portfólio sem perder aderencia ao desenho de cloud.

## Arquitetura da V1

### Componentes

- `frontend/streamlit_app.py`: entrada de consulta e exibicao de resultados
- `api/main.py`: endpoint de busca `POST /search`
- `scripts/upload_images_s3.py`: upload de imagens em batch/paralelo
- `scripts/ingest_vectors_s3.py`: ingestao vetorial em batch/paralelo
- S3:
  - `images/`
  - `vectors/`
  - `metadata/`

### Fluxo de ingestao (script)

1. Ler `archive.zip`
2. Extrair CSV e imagens
3. Subir imagens para `s3://<bucket>/images/`
4. Ler apenas as primeiras 1000 linhas do CSV
5. Montar texto por receita (`Title + Ingredients + Instructions`)
6. Gerar embeddings com `embed-v4.0` e `input_type="search_document"`
7. Criar prefixo de indice vetorial em `vectors/` caso nao exista
8. Salvar vetores e metadados no S3

### Fluxo de consulta

1. Usuario envia `query` para `POST /search`
2. Gerar embedding da query com `input_type="search_query"`
3. Buscar top-k por similaridade nos vetores
4. Retornar `title`, `ingredients`, `instructions`, `image_s3_url`, `score`

## Regras de dados e imagem

- Coluna obrigatoria para imagem: `Image_Name`
- O metadado deve salvar `image_s3_url` derivado de `Image_Name`
- O frontend deve usar `image_s3_url` para renderizar a imagem

## Confiabilidade e desempenho (AWS)

- Processamento em lotes para embeddings e upload
- Paralelismo com limite de concorrencia
- Retry com backoff exponencial para S3/Cohere
- Execucao idempotente (pular item ja processado)
- Checkpoint para retomada apos falha
- Relatorio final: processados, sucesso, falha, pulados

## API da V1

- `POST /search`
  - entrada: `{ "query": "frango e arroz", "top_k": 3 }`
  - saida: lista de receitas com score e `image_s3_url`

Nao incluir `POST /ingest` na V1.

## Testes e criterio de pronto

### Testes minimos

- Script de upload envia imagens para `images/` com retry funcional
- Script de ingestao indexa 1000 linhas em `vectors/` e `metadata/`
- Busca retorna resultados com `image_s3_url` e score

### Definicao de pronto

- Scripts executam do zero com configuracao de credenciais
- 1000 documentos indexados com metadados validos
- Streamlit consulta `POST /search` e exibe receita + imagem do S3
