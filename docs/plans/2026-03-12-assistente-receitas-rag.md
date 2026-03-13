# Assistente de Receitas Inteligente com RAG Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Entregar uma V1 local funcional do assistente de receitas com busca semantica, ingestao por scripts (1000 linhas), imagens no S3 e consulta via FastAPI + Streamlit.

**Architecture:** A ingestao acontece fora da API, via dois scripts: um para upload de imagens no S3 e outro para gerar/salvar embeddings e metadados no S3. A API expoe apenas `POST /search`, que calcula embedding de query, recupera top-k e devolve resultado com `image_s3_url`. O frontend Streamlit consome a API e renderiza a receita.

**Tech Stack:** Python 3.11, FastAPI, Streamlit, boto3, Cohere embed-v4.0, pytest, tenacity (retry), concurrent.futures.

---

### Task 1: Bootstrap do projeto e dependencias

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `api/__init__.py`
- Create: `scripts/__init__.py`
- Create: `frontend/__init__.py`
- Create: `tests/__init__.py`

**Step 1: Criar arquivos base**

Adicionar dependencias minimas: `fastapi`, `uvicorn`, `streamlit`, `boto3`, `cohere`, `python-dotenv`, `pytest`, `httpx`, `tenacity`.

**Step 2: Instalar dependencias**

Run: `pip install -r requirements.txt`
Expected: instalacao sem erros.

**Step 3: Validar ambiente**

Run: `python -c "import fastapi, streamlit, boto3, cohere; print('ok')"`
Expected: `ok`.

### Task 2: Configuracao central

**Files:**
- Create: `api/config.py`
- Test: `tests/test_config.py`

**Step 1: Write the failing test**

```python
def test_load_required_env_vars():
    from api.config import Settings
    s = Settings()
    assert s.s3_bucket
    assert s.cohere_api_key
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL por modulo/atributos ausentes.

**Step 3: Write minimal implementation**

Criar `Settings` carregando variaveis:
- `AWS_REGION`
- `S3_BUCKET`
- `COHERE_API_KEY`
- `TOP_K_DEFAULT`
- `MAX_ROWS=1000`

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS.

### Task 3: Script de upload de imagens para S3

**Files:**
- Create: `scripts/upload_images_s3.py`
- Test: `tests/scripts/test_upload_images_s3.py`

**Step 1: Write the failing test**

```python
def test_upload_skips_existing_and_uploads_missing():
    # mock boto3 s3 client
    # assert: existing -> skipped, missing -> uploaded
    assert True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/scripts/test_upload_images_s3.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implementar:
- leitura de pasta de imagens extraidas
- upload em batch com `ThreadPoolExecutor`
- checagem de existencia antes do upload
- retry com backoff para erros S3
- relatorio final (`processed/success/failed/skipped`)

**Step 4: Run test to verify it passes**

Run: `pytest tests/scripts/test_upload_images_s3.py -v`
Expected: PASS.

### Task 4: Script de ingestao vetorial (1000 linhas)

**Files:**
- Create: `scripts/ingest_vectors_s3.py`
- Test: `tests/scripts/test_ingest_vectors_s3.py`

**Step 1: Write the failing test**

```python
def test_ingest_limits_to_1000_and_persists_metadata_with_image_url():
    # mock csv rows and cohere client
    # assert max rows = 1000
    # assert metadata has image_s3_url from Image_Name
    assert True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/scripts/test_ingest_vectors_s3.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implementar:
- leitura do CSV extraido do zip
- limite de 1000 linhas
- texto por documento: `Title + Ingredients + Instructions`
- embeddings `embed-v4.0` com `input_type="search_document"`
- processamento em lotes paralelos com retry
- criacao de prefixos `vectors/` e `metadata/` se ausentes
- persistencia no S3
- metadata com `image_s3_url` derivada de `Image_Name`
- checkpoint simples para retomar execucao

**Step 4: Run test to verify it passes**

Run: `pytest tests/scripts/test_ingest_vectors_s3.py -v`
Expected: PASS.

### Task 5: Modulo de recuperacao vetorial

**Files:**
- Create: `api/rag_pipeline.py`
- Test: `tests/api/test_rag_pipeline.py`

**Step 1: Write the failing test**

```python
def test_search_returns_ranked_results_with_score_and_image_url():
    # mock query embedding and stored vectors
    assert True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/api/test_rag_pipeline.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implementar:
- embedding da query com `input_type="search_query"`
- leitura de vetores/metadados do S3
- calculo de similaridade (cosine)
- retorno top-k com:
  - `title`
  - `ingredients`
  - `instructions`
  - `image_s3_url`
  - `score`

**Step 4: Run test to verify it passes**

Run: `pytest tests/api/test_rag_pipeline.py -v`
Expected: PASS.

### Task 6: API de consulta

**Files:**
- Create: `api/main.py`
- Test: `tests/api/test_main_search.py`

**Step 1: Write the failing test**

```python
from fastapi.testclient import TestClient
from api.main import app

def test_post_search_returns_results():
    c = TestClient(app)
    r = c.post("/search", json={"query": "frango e arroz", "top_k": 3})
    assert r.status_code == 200
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/api/test_main_search.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implementar:
- schema de entrada (`query`, `top_k`)
- chamada ao `rag_pipeline`
- tratamento de erros esperado:
  - entrada invalida -> 400
  - dependencia externa indisponivel -> 502
  - sem resultados -> 200 com lista vazia

**Step 4: Run test to verify it passes**

Run: `pytest tests/api/test_main_search.py -v`
Expected: PASS.

### Task 7: Frontend Streamlit

**Files:**
- Create: `frontend/streamlit_app.py`
- Test: `tests/frontend/test_streamlit_app_smoke.py`

**Step 1: Write the failing test**

```python
def test_streamlit_module_imports():
    import frontend.streamlit_app  # noqa: F401
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/frontend/test_streamlit_app_smoke.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Implementar:
- campo de query
- botao buscar
- chamada HTTP para `POST /search`
- render de titulo, score, ingredientes, instrucoes e imagem (`image_s3_url`)

**Step 4: Run test to verify it passes**

Run: `pytest tests/frontend/test_streamlit_app_smoke.py -v`
Expected: PASS.

### Task 8: Scripts de execucao e validacao final

**Files:**
- Create: `scripts/run_ingestion.sh`
- Create: `scripts/run_app.sh`
- Create: `tests/e2e/test_local_flow_smoke.py`

**Step 1: Write the failing smoke test**

```python
def test_local_flow_contract():
    # valida contrato minimo do /search
    assert True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/e2e/test_local_flow_smoke.py -v`
Expected: FAIL.

**Step 3: Write minimal implementation**

Criar scripts:
- `run_ingestion.sh`: zip -> upload imagens -> ingestao vetorial
- `run_app.sh`: subir FastAPI e Streamlit

**Step 4: Run all tests**

Run: `pytest -v`
Expected: suite verde.

### Task 9: Verificacao manual da V1

**Files:**
- Modify: `docs/plans/2026-03-12-assistente-receitas-rag-design.md`

**Step 1: Executar fluxo completo**

Run:
- `bash scripts/run_ingestion.sh`
- `uvicorn api.main:app --reload`
- `streamlit run frontend/streamlit_app.py`

Expected:
- 1000 documentos indexados
- busca funcional com imagem do S3

**Step 2: Registrar resultado no design doc**

Adicionar breve secao de validacao manual executada.

