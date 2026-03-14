## Projeto: Assistente de Receitas Inteligente com RAG

### Tema

Construção de um **assistente culinário inteligente** que recomenda receitas e responde perguntas usando **RAG (Retrieval-Augmented Generation)**. O sistema utiliza um dataset público com receitas e imagens e realiza busca semântica para encontrar receitas relevantes a partir de ingredientes ou perguntas do usuário.

---

# 1. Dataset Utilizado

Dataset público do **Kaggle**:

**Food Ingredients and Recipes Dataset with Images**

Origem: site Epicurious.

### Tamanho

* 13.582 receitas
* 13.582 imagens associadas
* ~26 MB CSV
* ~238 MB imagens

### Estrutura do dataset

O CSV possui as colunas:

```text
Title
Ingredients
Instructions
Image_Name
Cleaned_Ingredients
```

Descrição:

**Title**
Nome da receita.

**Ingredients**
Lista de ingredientes extraída do site.

**Instructions**
Modo de preparo da receita.

**Image_Name**
Nome do arquivo de imagem correspondente.

**Cleaned_Ingredients**
Versão pré-processada dos ingredientes.

---

# 2. Objetivo do Sistema

Permitir que o usuário:

* procure receitas por ingredientes
* receba sugestões culinárias
* visualize imagens da receita
* faça perguntas sobre preparo

Exemplo de pergunta:

```
O que posso cozinhar com frango, arroz e cenoura?
```

O sistema encontrará a receita mais similar usando **busca vetorial**.

---

# 3. Arquitetura

> Para diagrama detalhado, veja [ARCHITECTURE.md](../ARCHITECTURE.md).

### Componentes Implementados

| Componente | Tecnologia | Arquivo(s) |
|-----------|-----------|-----------|
| Frontend | Streamlit | `frontend/streamlit_app.py` |
| Backend | FastAPI + Uvicorn | `api/main.py` |
| Pipeline RAG | boto3 (Bedrock + S3) | `api/rag_pipeline.py` |
| Embeddings | Amazon Bedrock (Titan / Cohere) | via boto3 |
| Busca vetorial | Amazon S3 Vectors | via boto3 s3vectors |
| Armazenamento | Amazon S3 | imagens, metadados, checkpoints |
| LLM | Amazon Bedrock (Nova / Claude) | via boto3 |

### Fluxo de Consulta

1. Usuário envia query para `POST /search`
2. API gera embedding da query via Bedrock
3. Busca top-k por similaridade no S3 Vectors
4. Carrega metadados das receitas do S3
5. Monta prompt com contexto e envia à LLM
6. Retorna `title`, `ingredients`, `instructions`, `image_s3_url`, `similarity`

### Fluxo de Ingestão (via scripts)

1. `upload_images_s3.py` — sobe imagens para S3 em paralelo
2. `ingest_vectors_s3.py` — gera embeddings e salva vetores + metadados

---

# 4. Pipeline de Ingestão

1. Ler `archive.zip` e extrair CSV
2. Ler até 1000 linhas do CSV
3. Montar texto por receita (`Title + Ingredients + Instructions`)
4. Gerar embeddings com modelo Bedrock
5. Salvar vetores no S3 Vectors e metadados em JSONL no S3

---

# 5. Interface do Usuário

Interface construída com **Streamlit** com duas abas:

1. **Resposta da LLM** — streaming da resposta gerada
2. **Busca vetorial** — cards com receitas, ingredientes como chips, imagens do S3

---

# 6. API Backend

| Endpoint | Descrição |
|---------|-----------|
| `POST /search` | Busca + resposta LLM (síncrono) |
| `POST /retrieve` | Apenas busca vetorial |
| `POST /search/stream` | Busca + resposta LLM em streaming (SSE) |

---

# 7. Testes

```bash
pytest -v
```

Os testes cobrem:
- Configuração (`test_config.py`)
- Pipeline RAG com mocks (`test_rag_pipeline.py`)
- Endpoints FastAPI (`test_main_search.py`)
- Métricas do índice (`test_index_metrics.py`)
- Scripts de ingestão e upload (`test_ingest_vectors_s3.py`, `test_upload_images_s3.py`)
- Frontend — funções auxiliares (`test_streamlit_app_smoke.py`)
- Contrato da API (`test_local_flow_smoke.py`)
