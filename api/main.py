"""API FastAPI do Assistente de Receitas RAG.

Endpoints:
    POST /search        — busca + resposta da LLM (síncrono)
    POST /retrieve      — apenas busca vetorial, sem LLM
    POST /search/stream — busca + resposta da LLM em streaming (SSE)
"""

from __future__ import annotations

import logging
import json
from functools import lru_cache

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from api.config import Settings
from api.rag_pipeline import generate_answer, generate_answer_stream, search

logger = logging.getLogger(__name__)

app = FastAPI(title="Assistente de Receitas RAG")

# Suporte a arquivos estáticos e templates (Frontend unificado)
app.mount("/static", StaticFiles(directory="api/static"), name="static")
templates = Jinja2Templates(directory="api/templates")


@app.get("/")
async def root(request: Request):
    """Serve o frontend integrado."""
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/search/stream")
async def search_stream_get(query: str, top_k: int | None = None):
    """Wrapper GET para o streaming (compatível com EventSource do browser)."""
    return post_search_stream(SearchRequest(query=query, top_k=top_k))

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


@lru_cache
def get_settings() -> Settings:
    return Settings()


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=10)


def _get_top_k(payload: SearchRequest, settings: Settings) -> int:
    return payload.top_k or settings.top_k_default


@app.post("/search")
def post_search(payload: SearchRequest):
    settings = get_settings()
    top_k = _get_top_k(payload, settings)
    results = search(payload.query, top_k, settings)
    answer = generate_answer(payload.query, results, settings)
    return {"answer": answer, "results": results}


@app.post("/retrieve")
def post_retrieve(payload: SearchRequest):
    settings = get_settings()
    top_k = _get_top_k(payload, settings)
    results = search(payload.query, top_k, settings)
    return {"results": results}


@app.post("/search/stream")
def post_search_stream(payload: SearchRequest):
    settings = get_settings()
    top_k = _get_top_k(payload, settings)

    def event_stream():
        try:
            results = search(payload.query, top_k, settings)
            yield f"data: {json.dumps({'type': 'recipes', 'content': results}, ensure_ascii=False)}\n\n"

            for chunk in generate_answer_stream(payload.query, results, settings):
                yield f"data: {json.dumps({'type': 'token', 'content': chunk}, ensure_ascii=False)}\n\n"

            yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
        except Exception as e:
            logger.error(f"Erro em streaming: {str(e)}")
            yield f"event: error\ndata: {json.dumps({'detail': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
