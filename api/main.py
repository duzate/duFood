from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from api.config import Settings
from api.rag_pipeline import generate_answer, search


app = FastAPI(title="Assistente de Receitas RAG")


@lru_cache
def get_settings() -> Settings:
    return Settings()


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=10)


@app.post("/search")
def post_search(payload: SearchRequest):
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

