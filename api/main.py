"""API FastAPI do Assistente de Receitas RAG.

CONCEITO (FastAPI):
    FastAPI é um framework web moderno para Python que oferece:
    - Validação automática de entrada via Pydantic
    - Documentação Swagger/OpenAPI gerada automaticamente (/docs)
    - Suporte nativo a async/await
    - Type hints como fonte de verdade para validação

Endpoints:
    POST /search        — busca + resposta da LLM (síncrono)
    POST /retrieve      — apenas busca vetorial, sem LLM
    POST /search/stream — busca + resposta da LLM em streaming (SSE)
"""
from __future__ import annotations

import asyncio
import json
from functools import lru_cache, partial

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from starlette.responses import StreamingResponse

from api.config import Settings
from api.rag_pipeline import generate_answer, generate_answer_stream, search

app = FastAPI(title="Assistente de Receitas RAG")


@lru_cache
def get_settings() -> Settings:
    return Settings()


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=10)


@app.post("/search")
def post_search(payload: SearchRequest):
    """Busca receitas e gera resposta da LLM em uma única chamada.

    CONCEITO (Error Handling em APIs):
        - 400: erro de validação do input (ValueError)
        - 422: validação automática do Pydantic (query vazia, top_k inválido)
        - 502: erro de serviço externo (AWS Bedrock, S3)
    """
    try:
        settings = get_settings()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    top_k = payload.top_k or settings.top_k_default
    try:
        results = search(payload.query, top_k, settings)
        answer = generate_answer(payload.query, results, settings)
        return {"answer": answer, "results": results}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erro externo: {exc}") from exc


@app.post("/retrieve")
def post_retrieve(payload: SearchRequest):
    """Retorna apenas resultados da busca vetorial, sem chamar a LLM.

    CONCEITO (Separação Retrieve vs Generate):
        Separar retrieve de generate permite que o frontend faça
        streaming da LLM via /search/stream enquanto já exibe os
        resultados da busca vetorial imediatamente.
    """
    try:
        settings = get_settings()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    top_k = payload.top_k or settings.top_k_default
    try:
        results = search(payload.query, top_k, settings)
        return {"results": results}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erro externo: {exc}") from exc


@app.post("/search/stream")
async def post_search_stream(payload: SearchRequest):
    """Busca receitas e retorna resposta da LLM em streaming via SSE.

    CONCEITO (Server-Sent Events — SSE):
        SSE é um protocolo HTTP que permite o servidor enviar eventos
        ao cliente progressivamente. Diferente de WebSocket, SSE é
        unidirecional (servidor → cliente) e usa HTTP padrão.

        Eventos emitidos:
        - 'results': receitas encontradas (JSON)
        - 'token': cada token da resposta da LLM (string)
        - 'done': sinal de fim do streaming

    CONCEITO (run_in_executor):
        Como boto3 é síncrono, chamá-lo diretamente num endpoint async
        bloqueia o event loop e impede atender outras requisições simultâneas.
        run_in_executor delega a função bloqueante para uma thread do pool,
        liberando o event loop enquanto aguarda a resposta da AWS.
    """
    try:
        settings = get_settings()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    top_k = payload.top_k or settings.top_k_default

    loop = asyncio.get_running_loop()
    try:
        results = await loop.run_in_executor(
            None, partial(search, payload.query, top_k, settings)
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erro externo: {exc}") from exc

    async def event_stream():
        yield f"event: results\ndata: {json.dumps(results, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0)
        # generate_answer_stream é síncrono (boto3); coletar tokens em executor
        # para não bloquear o event loop durante o streaming de tokens.
        def _collect_tokens(q: str, r: list, s: object) -> list:
            return list(generate_answer_stream(q, r, s))  # type: ignore[arg-type]

        tokens = await loop.run_in_executor(None, partial(_collect_tokens, payload.query, results, settings))
        for chunk in tokens:
            yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0)
        yield "event: done\ndata: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
