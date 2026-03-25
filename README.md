# 🍳 duFood — Assistente de Receitas Inteligente com AWS RAG

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/release/python-3120/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.33.0-FF4B4B.svg?logo=streamlit)](https://streamlit.io)
[![Terraform](https://img.shields.io/badge/Terraform-%3E%3D1.5-623CE4?logo=terraform)](https://www.terraform.io/)
[![pytest](https://img.shields.io/badge/pytest-8.1.1-0A9EDC.svg?logo=pytest)](https://docs.pytest.org/en/8.1.x/)


O **duFood** é uma aplicação completa de recomendação de receitas com **RAG (Retrieval-Augmented Generation)** utilizando o ecossistema da AWS. Ele busca receitas por ingredientes ou contexto, recupera as mais relevantes utilizando similaridade semântica em um banco vetorial, e utiliza poderosos modelos de linguagem (LLMs) para gerar respostas fundamentadas nos dados.

## 🌟 Visão Geral e Principais Features

- 🔍 **Busca Semântica Avançada**: Não utiliza apenas palavras-chave em bancos relacionais, mas sim a compreensão do contexto gerada por embeddings (ex: "Almoço rápido de domingo sem carne").
- 🧠 **Respostas Baseadas em Contexto (RAG)**: O projeto une a fase de recuperação de documentos (Retrieve via **Amazon S3 Vectors**) e de Geração de respostas (Generate via **Amazon Bedrock / Claude Haiku 4.5**).
- ⚡ **Respostas em Tempo Real**: O backend FastAPI suporta e distribui requisições em **SSE (Server-Sent Events)**, proporcionando uma experiência imersiva no client Streamlit através do *streaming* da resposta da IA token por token.
- 🎨 **Interface Premium Modular**: Frontend construído em **Streamlit**, modificado profundamente com customização CSS avançada (Glassmorphism, gradientes fluidos, modais imersivos em tabs e escoamento responsivo de componentes Streamlit).
- 🔒 **Imagens Otimizadas por Pre-Signed URLs**: Integração performática com o **Amazon S3** para a exibição de imagens reais atreladas a receitas por URLs seguras e auto-expiráveis.
- 🛠️ **Infraestrutura como Código (IaC)**: Deploy total em nuvem (Buckets, Políticas RBAC de Lambdas, IAM Roles) orquestrado e centralizado pelo **Terraform**.
- 🧪 **Testes e Qualidade Rigorosa**: Suíte exaustiva construída com **Pytest** abrangendo testes unitários da arquitetura core, endpoints, parsers de interface e integração E2E com Mocking do Boto3.

---

## 🏗️ Arquitetura de Alto Nível e Fluxogramas (Mermaid)

### 1. Diagrama de Arquitetura do Sistema
O sistema opera dentro de uma forte divisão de responsabilidades guiado pelos princípios da Nuvem (Serverless / AWS).

```mermaid
graph TD
    User([👨‍🍳 Usuário / Cliente]) -->|Inputs da Receita| UI(Frontend Streamlit<br>streamlit_app.py)
    UI -->|1. POST /search/stream| API(Backend FastAPI<br>api/main.py)
    
    subgraph "Nuvem AWS"
        Embedder[Bedrock Model<br>cohere.embed-v4]
        VectorDB[(S3 Vectors<br>Banco Vetorial KNN)]
        S3Data[(S3 Bucket Regular<br>Metadados + Imagens)]
        LLM[Bedrock LLM<br>Claude Haiku 4.5]
        Lambda[AWS Lambda<br>Processamento Assíncrono]
    end

    API -->|2. Converte query em Vetor| Embedder
    API -->|3. Busca top-k Semelhança| VectorDB
    VectorDB -.->|Busca Contextos e Imagens| S3Data
    VectorDB -->|Retorna Top-K Contexto| API
    API -->|4. Prompt Completo com Metadado| LLM
    LLM -->|5. Retorno Assíncrono de Texto| API
    API -->|6. Eventos Progressivos (SSE)| UI
    
    BackendTF[Terraform Infra<br>terraform.tfstate] -.->|Controla e Provisiona| VectorDB
    BackendTF -.->|Controla e Provisiona| S3Data
    BackendTF -.->|Controla e Provisiona| Lambda
```

### 2. Workflow do Funil RAG (Consulta até Resposta de IA)
A separação clássica do padrão RAG ocorre puramente no arquivo `rag_pipeline.py`.

```mermaid
sequenceDiagram
    participant FE as UI (Streamlit)
    participant API as API (FastAPI)
    participant BedrockEmbed as 🧠 Embeddings (Bedrock)
    participant S3V as 🗄️ S3 Vectors DB
    participant BedrockLLM as 🗣️ LLM / Claude (Bedrock)

    FE->>API: HTTP POST /search/stream {query, top_k}
    API->>BedrockEmbed: Manda texto p/ invoke_model()
    BedrockEmbed-->>API: Array Numérico (1024 dimensões)
    API->>S3V: query_vectors(vetor, top_k)
    S3V-->>API: Retorna {Distância Score, S3 Metadatas}
    API-->>FE: Stream SSE -> HTTP event: results (Processa Imagens)
    
    API->>API: Monta Prompt: Instruções Culinárias + {Receitas K}
    API->>BedrockLLM: invoke_model_with_response_stream(Prompt)
    
    loop Generator/Yielding Stream Tokens
        BedrockLLM-->>API: Pedaço minúsculo (Token)
        API-->>FE: Stream SSE -> HTTP event: token
        FE->>FE: Concatena Texto Progressivamente
    end
    API-->>FE: HTTP event: done
```

### 3. Pipeline de Ingestão de Dados do S3
Responsável por pegar um arquivo massivo (com imagens zipadas `.jpg` e receitas `.json`) e preparar as tabelas vetoriais na Nuvem.

```mermaid
graph LR
    LocalDataset[/archive.zip<br>(JSONs + Imagens raw)/] --> Ingestion(ingest_vectors_s3.py / upload_images_s3.py)
    
    Ingestion -->|1 Upload Concorrente| PoolImg[Thread Pool Exec<br>Imagens]
    PoolImg -->|Multi-parts| S3Img[(Buket de Dados<br>/images)]
    
    Ingestion -->|2 Converte Textos| Bedrock[Bedrock<br>Cohere Embed]
    Bedrock -->|Recebe Embeddings Float| Ingestion
    
    Ingestion -->|3. Pessoas aos Checkpoints JSON| S3Meta[(Bucket de Metadados<br>/metadata)]
    Ingestion -->|4. Index / Insert Batch| S3Vec[(S3 Vectors Index<br>Base KNN)]
```

---

## 📁 Estrutura de Diretórios e Detalhamento Técnico

A base de código utiliza conceitos modernos recomendados no The Twelve-Factor App, separando configurações em ambiente e documentando os entrypoints.

```text
duFood/
├── api/                       # 🧠 Core do Backend FastAPI
│   ├── config.py              # Classe pydantic Settings para carregamento limpo do .env e defaults
│   ├── main.py                # Definition de rotas HTTP. Faz injeção de dependências robustamente
│   ├── rag_pipeline.py        # Isolamento do Boto3 e toda core-logic em relação ao AWS Bedrock e formulação de Prompts
│   └── index_metrics.py       # Pega KPIs do vetor para checar a saúde do S3 Vectors
├── frontend/                  # 🎨 Frontend Web com Streamlit
│   └── streamlit_app.py       # Reescrito pesado com layouts baseados em CSS-Grid/Flexboxes que simulam componentes dinâmicos de React/Vue
├── infra/                     # ☁️ IaC completo utilizando Terraform
│   ├── main.tf                # Boilerplate do TF State no S3 remoto e declaração do provider AWS
│   ├── iam.tf                 # RBAC. Roles seguras em Lambda / Access Control no Bedrock
│   ├── s3.tf                  # Regras de Bucket, expirações de ciclo e ACL
│   ├── s3_vectors.tf          # Definição e montagem da Vector Database na nuvem
│   └── lambda.tf              # Compressão On-The-Fly (`archive_file`) e deployment serverless code
├── scripts/                   # 🚜 Job Scripts / Tarefas CRON-like
│   ├── ingest_vectors_s3.py   # Ingestão vetorizada com limite modular de lotes para economia de Requests na AWS Bedrock
│   └── upload_images_s3.py    # Migrador de mídias otimizado para I/O em Batch para rápido seed
└── tests/                     # 🧪 Core Automaton Tests
    ├── conftest.py            # Global Pytest Fixtures e Boto3 Mockers (evita hitar os servers reais em run-local)
    ├── api/                   # Cobertura contra falhas de serialização no pydantic
    ├── frontend/              # Checks lógicos sob renderizações (RegEx strings, helpers de formatação e limites HTML)
    └── e2e/                   # Integração Rota -> RAG Pipeline completa
```

---

## 🚀 Setup e Build da Infraestrutura (Execução Local + AWS)

### 1. Pré-Requisitos Necessários
- **Python 3.12+** (Frameworks limitados requerem modernização).
- **AWS CLI Credenciais Válidas** (`~/.aws/credentials`).
- **Acesso ao Bedrock Models** na Consola da AWS (Model ID a serem usados: *Cohere Embed V4*, *Claude Haiku 4.5*).
- Ferramenta **Terraform >= 1.5** instalada.

### 2. Ambientes de Desenvolvimento
Aconselhamos o uso intenso do conda (ou Venv):

```bash
conda create -n py-global python=3.12 -y
conda activate py-global

# Instala todas as libs de API, ML, AWS Hooks e Tests
pip install -r requirements.txt
```

### 3. Subindo o Terraform (Nuvem em Um Minuto)
Todo recurso de backend e database será instanciado no seu próprio profile AWS:

```bash
cd infra/
cp terraform.tfvars.example terraform.tfvars
# Importante: edite o tfvars com referências e nomes ideais para a sua Account

terraform init
terraform plan
terraform apply
```

Para conectar os clientes no seu Terraform instanciado, crie o `.env`:
```bash
terraform output env_file_snippet
```
Copie a saída desse script e jogue na raiz de projeto **(`duFood/.env`)**. Cuidado para não commitar o `.env`.

Exemplo esperado no `.env`:
```env
AWS_REGION=us-east-1
S3_BUCKET=dufood-data-dev
VECTOR_BUCKET_NAME=dufood-vectors-dev
VECTOR_INDEX_NAME=recipes-index
BEDROCK_MODEL_ID=cohere.embed-v4:0
LLM_MODEL_ID=anthropic.claude-haiku-4-5-20251001-v1:0
LLM_MAX_TOKENS=400
OUTPUT_DIMENSION=1024
TOP_K_DEFAULT=3
API_GATEWAY_URL=https://SEU_API_ID.execute-api.us-east-1.amazonaws.com
# opcional: se setado, tem prioridade sobre API_GATEWAY_URL
# API_SEARCH_URL=https://SEU_API_ID.execute-api.us-east-1.amazonaws.com/search
```

### 4. Processamento Inicial do Dataset
Faça a injeção primária dos objetos S3 usando os utilitários de Scripting.
*(Nota: Você precisará de arquivos compactados e listagens com JSONLs na pasta do script ou como argumento)*

```bash
# Sobe Mídias Puras para o Bucket Data
python scripts/upload_images_s3.py \
  --images-dir "./data/images" \
  --bucket "$S3_BUCKET" \
  --region "$AWS_REGION" 

# Processa via Bedrock Cohere Embed e alimenta o DB de vetores
python scripts/ingest_vectors_s3.py \
  --zip-path "./data/archive.zip" \
  --bucket "$S3_BUCKET" \
  --region "$AWS_REGION" \
  --max-rows 1500 \
  --workers 4
```

### 5. Demo com backend já deployado na AWS
Com backend em Lambda/API Gateway já aplicado via Terraform, rode apenas o frontend local:

Terminal:
```bash
# Subindo e injetando a Interface de Client
streamlit run frontend/streamlit_app.py
```

Pronto 🎉 acesse seu navegador em `http://localhost:8501`.

---

## 🧪 Testes de Qualidade (Pytest)

A aplicação garante ausência de regressões utilizando pytest focado em Mocks e injeção do Starlette TestClient (FastAPI Tester).
Não há requisições efetuadas para a AWS a não ser que os Boto3 Mockers sejam explicitamente desligados com flags.

Para verificar toda a integridade (atualmente passando **mais de 65+ assertivas**):
```bash
pytest -v
```
Para emitir relatório da saúde e cobertura de todos os branches de testes:
```bash
pytest --cov=api --cov=frontend --cov=scripts -v
```

---

<p align="center"><b>Feito com ☕ e Modelos de Linguagem na AWS para explorar o Futuro Culinário Semântico.</b></p>
