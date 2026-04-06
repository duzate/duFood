"""API FastAPI do Assistente de Receitas RAG.

Endpoints:
    POST /search        — busca + resposta da LLM (síncrono)
    POST /retrieve      — apenas busca vetorial, sem LLM
    POST /search/stream — busca + resposta da LLM em streaming (SSE)
"""

from __future__ import annotations

import json
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from mangum import Mangum
from pydantic import BaseModel, Field

# Imports adiados (dentro das funções) para evitar falha no boot
# from api.config import Settings, get_settings
# from api.rag_pipeline import generate_answer, generate_answer_stream, search

app = FastAPI(title="Assistente de Receitas RAG")

# ── Configuração de Diretórios (Nativo Cloud) ──────────────────────────────────
# BASE_DIR detecta se estamos na Lambda (/var/task) ou local
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

# Log de depuração no CloudWatch
print(f"!!! APP BOOTING - BASE_DIR: {BASE_DIR}")

# Garantir que os diretórios existam
if not STATIC_DIR.exists():
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
if not TEMPLATES_DIR.exists():
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@app.get("/health")
def health():
    """Endpoint de saúde para o LWA."""
    return {"status": "ok", "app": "duFood"}


@app.get("/debug")
def debug():
    """Endpoint para listar arquivos e ajudar a depurar o 500."""
    import os
    try:
        content = os.listdir(".")
        api_content = os.listdir("api") if os.path.exists("api") else []
        return {
            "cwd": os.getcwd(),
            "root_content": content,
            "api_content": api_content,
            "templates_dir": TEMPLATES_DIR,
            "exists": os.path.exists(TEMPLATES_DIR)
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/")
async def root(request: Request):
    """Serve o frontend integrado."""
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/search/stream")
async def search_stream_get(query: str, top_k: int = 3):
    """Wrapper GET para o streaming no formato SSE esperado pelo frontend JS."""
    from api.config import get_settings
    from api.rag_pipeline import generate_answer_stream, search
    settings = get_settings()
    def sse_generator():
        try:
            results = search(query, top_k, settings)
            # 1. Enviar receitas PRIMEIRO
            yield f"data: {json.dumps({'type': 'recipes', 'content': results})}\n\n"

            # 2. Enviar tokens da LLM
            for token in generate_answer_stream(query, results, settings):
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

            # 3. Sinalizar fim
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")

@app.exception_handler(BotoCoreError)
@app.exception_handler(ClientError)
@app.exception_handler(RuntimeError)
async def external_service_exception_handler(request, exc):
    detail = f"Erro de servico AWS: {str(exc)}"
    if isinstance(exc, RuntimeError):
        detail = f"Erro externo: {str(exc)}"
    return JSONResponse(
        status_code=502,
        content={"detail": detail},
    )

@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=10)


@app.post("/search")
def post_search(payload: SearchRequest):
    from api.config import get_settings
    from api.rag_pipeline import generate_answer, search
    settings = get_settings()
    top_k = payload.top_k or settings.top_k_default
    results = search(payload.query, top_k, settings)
    answer = generate_answer(payload.query, results, settings)
    return {"answer": answer, "results": results}


@app.post("/retrieve")
def post_retrieve(payload: SearchRequest):
    from api.config import get_settings
    from api.rag_pipeline import search
    settings = get_settings()
    top_k = payload.top_k or settings.top_k_default
    results = search(payload.query, top_k, settings)
    return {"results": results}


@app.post("/search/stream")
def post_search_stream(payload: SearchRequest):
    from api.config import get_settings
    from api.rag_pipeline import generate_answer_stream, search
    settings = get_settings()
    top_k = payload.top_k or settings.top_k_default

    def event_stream():
        try:
            results = search(payload.query, top_k, settings)
            yield f"event: results\ndata: {json.dumps(results, ensure_ascii=False)}\n\n"

            for chunk in generate_answer_stream(payload.query, results, settings):
                yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"

            yield "event: done\ndata: [DONE]\n\n"
        except (BotoCoreError, ClientError) as e:
            yield f"event: error\ndata: {json.dumps({'detail': f'Erro AWS: {str(e)}'}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'detail': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Content-Type": "text/event-stream",
        },
    )


# Adaptador para AWS Lambda (Nativo)
# O Mangum permite que o FastAPI entenda os eventos do API Gateway e Function URL
handler = Mangum(app, lifespan="off")
