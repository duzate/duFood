# Arquitetura — Assistente de Receitas RAG

## Visão Geral

O sistema usa **RAG (Retrieval-Augmented Generation)** para buscar e recomendar receitas.

## Diagrama de Arquitetura

```mermaid
graph TB
    subgraph "Frontend"
        ST["Streamlit App"]
    end

    subgraph "API (FastAPI)"
        EP1["POST /search"]
        EP2["POST /retrieve"]
        EP3["POST /search/stream"]
    end

    subgraph "AWS Bedrock"
        EMB["Embedding Model<br/>(Titan / Cohere)"]
        LLM["LLM<br/>(Nova / Claude)"]
    end

    subgraph "Amazon S3"
        S3V["S3 Vectors<br/>(índice vetorial)"]
        S3M["S3 Bucket<br/>(metadados JSONL)"]
        S3I["S3 Bucket<br/>(imagens)"]
    end

    ST -->|"HTTP POST"| EP1
    ST -->|"HTTP POST"| EP2
    ST -->|"SSE stream"| EP3

    EP1 --> EMB
    EP2 --> EMB
    EP3 --> EMB

    EMB -->|"query embedding"| S3V
    S3V -->|"top-k vetores"| EP1
    S3M -->|"metadados receita"| EP1

    EP1 --> LLM
    EP3 --> LLM

    S3I -.->|"presigned URL"| ST
```

## Fluxo de Consulta (Runtime)

```mermaid
sequenceDiagram
    participant U as Usuario
    participant F as Frontend (Streamlit)
    participant A as API (FastAPI)
    participant B as Bedrock
    participant S as S3 Vectors
    participant M as S3 (Metadados)

    U->>F: Digita query
    F->>A: POST /retrieve
    A->>B: Gera embedding da query
    B-->>A: Vetor [1024 dims]
    A->>S: query_vectors (KNN)
    S-->>A: top-k IDs + distancias
    A->>M: Carrega metadados JSONL
    M-->>A: titulo, ingredientes, etc
    A-->>F: Resultados com similaridade
    F->>A: POST /search/stream
    A->>B: invoke_model_with_response_stream
    B-->>A: tokens (streaming)
    A-->>F: SSE events (token por token)
    F-->>U: Exibe resposta progressiva
```

## Fluxo de Ingestão (Offline)

```mermaid
flowchart LR
    ZIP["archive.zip<br/>(CSV + imagens)"] --> IMG["upload_images_s3.py"]
    IMG --> S3I["S3 images/"]
    ZIP --> ING["ingest_vectors_s3.py"]
    ING --> BED["Bedrock Embedding"]
    BED --> S3V["S3 Vectors"]
    ING --> S3M["S3 metadata/"]
```

## Stack Tecnológica

| Componente | Tecnologia | Propósito |
|-----------|-----------|-----------|
| Frontend | Streamlit | Interface web interativa |
| API | FastAPI + Uvicorn | Backend HTTP com validação Pydantic |
| Embeddings | Amazon Bedrock (Titan/Cohere) | Transformar texto em vetores |
| Busca vetorial | Amazon S3 Vectors | KNN (K Nearest Neighbors) |
| Armazenamento | Amazon S3 | Metadados, imagens, checkpoints |
| LLM | Amazon Bedrock (Nova/Claude) | Geração de respostas em linguagem natural |
| Retry | tenacity | Backoff exponencial para chamadas AWS |
| Paralelismo | concurrent.futures | Upload e ingestão em batch |

## Estrutura de Diretórios

```
duFood/
├── api/                    # Backend FastAPI
│   ├── config.py           # Configuração via env vars (12-Factor)
│   ├── main.py             # Endpoints HTTP
│   ├── rag_pipeline.py     # Pipeline RAG (retrieve + generate)
│   └── index_metrics.py    # Métricas do índice vetorial
├── frontend/
│   └── streamlit_app.py    # Interface do usuário
├── scripts/
│   ├── ingest_vectors_s3.py    # Ingestão de embeddings
│   ├── upload_images_s3.py     # Upload de imagens para S3
│   ├── evaluate_index_metrics.py
│   └── diagnostics/
│       └── check_bedrock.py    # Teste manual de conectividade
├── tests/                  # Testes organizados por módulo
│   ├── conftest.py         # Fixtures compartilhadas
│   ├── api/
│   ├── scripts/
│   ├── frontend/
│   └── e2e/
└── docs/
    ├── ARCHITECTURE.md     # Este arquivo
    ├── plans/              # Planos de implementação
    └── project/            # Descrição do projeto
```
