"""Smoke test — verificação mínima de contrato da API.

CONCEITO (Smoke Test):
    Um smoke test é uma verificação rápida de que o sistema básico funciona.
    O nome vem da eletrônica: "ligar e ver se sai fumaça".
    Aqui verificamos que o contrato mínimo da API está definido corretamente.

CONCEITO (Testes de Contrato):
    Testes de contrato verificam a estrutura das respostas da API
    (quais campos existem, tipos esperados) sem testar a lógica de negócio.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app


class TestApiContract:
    """Verifica que os endpoints existem e respondem no formato esperado."""

    def test_search_endpoint_exists(self):
        """POST /search deve existir e aceitar JSON."""
        client = TestClient(app)
        # Sem mock, espera-se 502 (erro de dependência externa)
        # mas NÃO 404 (endpoint não encontrado)
        response = client.post("/search", json={"query": "teste"})
        assert response.status_code != 404

    def test_retrieve_endpoint_exists(self):
        """POST /retrieve deve existir."""
        client = TestClient(app)
        response = client.post("/retrieve", json={"query": "teste"})
        assert response.status_code != 404

    def test_stream_endpoint_exists(self):
        """POST /search/stream deve existir."""
        client = TestClient(app)
        response = client.post("/search/stream", json={"query": "teste"})
        assert response.status_code != 404

    def test_root_serves_html(self):
        """O root '/' deve carregar o frontend em HTML."""
        client = TestClient(app)
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "duFood" in response.text

    def test_stream_get_endpoint_exists(self):
        """O endpoint GET para streaming deve estar acessível via query param."""
        client = TestClient(app)
        response = client.get("/search/stream?query=teste")
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

    def test_search_response_contract(self, monkeypatch):
        """Resposta do /search deve ter campos 'answer' e 'results'."""
        monkeypatch.setattr("api.main.search", lambda q, k, s: [])
        monkeypatch.setattr("api.main.generate_answer", lambda q, r, s: "ok")

        client = TestClient(app)
        response = client.post("/search", json={"query": "frango"})

        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert "results" in data
        assert isinstance(data["results"], list)
