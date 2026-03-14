"""Testes para api/main.py — endpoints FastAPI do assistente de receitas.

CONCEITO (Testes de API com TestClient):
    O FastAPI fornece um TestClient baseado no httpx que permite
    fazer requisições HTTP diretamente à aplicação sem subir um servidor.
    Isso torna os testes rápidos e independentes de rede.

CONCEITO (Monkeypatch para isolar dependências):
    Os endpoints chamam search() e generate_answer() que dependem da AWS.
    Usamos monkeypatch para substituir essas funções por versões falsas,
    testando apenas a lógica do endpoint (validação, formatação, erros).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app


# ── Testes de validação de entrada (Pydantic) ────────────────────────────────

class TestInputValidation:
    """Testes de validação automática do Pydantic/FastAPI.

    CONCEITO (Validação com Pydantic):
        O schema SearchRequest usa Field(min_length=1) para query
        e Field(ge=1, le=10) para top_k. O FastAPI retorna 422
        automaticamente quando a validação falha.
    """

    def test_missing_query_returns_422(self):
        """Requisição sem campo 'query' deve retornar 422 Unprocessable Entity."""
        client = TestClient(app)
        response = client.post("/search", json={"top_k": 3})
        assert response.status_code == 422

    def test_empty_query_returns_422(self):
        """Query vazia deve ser rejeitada pelo min_length=1."""
        client = TestClient(app)
        response = client.post("/search", json={"query": "", "top_k": 3})
        assert response.status_code == 422

    def test_top_k_above_limit_returns_422(self):
        """top_k > 10 deve ser rejeitado pelo le=10."""
        client = TestClient(app)
        response = client.post("/search", json={"query": "frango", "top_k": 50})
        assert response.status_code == 422


# ── Testes do endpoint /search ───────────────────────────────────────────────

class TestPostSearch:
    """Testes do endpoint POST /search com dependências mockadas.

    CONCEITO (Mock de funções internas):
        Em vez de mockar o boto3, substituímos as funções search() e
        generate_answer() diretamente. Isso testa a camada HTTP sem
        precisar simular toda a infraestrutura AWS.
    """

    def test_returns_200_with_answer_and_results(self, monkeypatch):
        """Happy path: query válida retorna resposta e resultados."""
        fake_results = [{"title": "Bolo", "similarity": 0.85}]

        monkeypatch.setattr("api.main.search", lambda q, k, s: fake_results)
        monkeypatch.setattr("api.main.generate_answer", lambda q, r, s: "Faça um bolo.")

        client = TestClient(app)
        response = client.post("/search", json={"query": "bolo de chocolate"})

        assert response.status_code == 200
        data = response.json()
        assert data["answer"] == "Faça um bolo."
        assert data["results"] == fake_results

    def test_returns_502_on_external_error(self, monkeypatch):
        """Erros de serviços externos devem retornar 502 Bad Gateway."""
        monkeypatch.setattr(
            "api.main.search",
            lambda q, k, s: (_ for _ in ()).throw(RuntimeError("AWS timeout")),
        )

        client = TestClient(app)
        response = client.post("/search", json={"query": "frango"})

        assert response.status_code == 502
        assert "Erro externo" in response.json()["detail"]

    def test_returns_400_on_value_error(self, monkeypatch):
        """ValueError na busca deve retornar 400 Bad Request."""
        monkeypatch.setattr(
            "api.main.search",
            lambda q, k, s: (_ for _ in ()).throw(ValueError("formato invalido")),
        )

        client = TestClient(app)
        response = client.post("/search", json={"query": "frango"})

        assert response.status_code == 400


# ── Testes do endpoint /retrieve ─────────────────────────────────────────────

class TestPostRetrieve:
    """Testes do endpoint POST /retrieve.

    CONCEITO: /retrieve retorna apenas os resultados da busca vetorial,
    sem chamar a LLM. Útil quando o frontend quer fazer o streaming
    da LLM separadamente.
    """

    def test_returns_results_without_answer(self, monkeypatch):
        """O /retrieve deve retornar resultados sem campo 'answer'."""
        fake_results = [{"title": "Arroz", "similarity": 0.9}]
        monkeypatch.setattr("api.main.search", lambda q, k, s: fake_results)

        client = TestClient(app)
        response = client.post("/retrieve", json={"query": "arroz"})

        assert response.status_code == 200
        data = response.json()
        assert data["results"] == fake_results
        assert "answer" not in data
