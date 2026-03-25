"""Testes para api/rag_pipeline.py — módulo central do pipeline RAG.

CONCEITO (RAG - Retrieval-Augmented Generation):
    RAG combina busca semântica (Retrieval) com geração de texto (Generation).
    Este módulo implementa:
    1. Embedding da query → vetor numérico
    2. Busca por similaridade → receitas mais próximas
    3. Geração de resposta → LLM com contexto das receitas

CONCEITO (Testes Unitários com Mocks):
    Funções que chamam serviços externos (AWS Bedrock, S3) são testadas
    substituindo o cliente boto3 por objetos falsos (mocks/fakes).
    Isso permite testar a lógica sem precisar de credenciais ou rede.
"""
from __future__ import annotations

import json

import pytest

from api.embeddings import parse_query_embedding_vector
from api.rag_pipeline import (
    _build_prompt,
    _distance_to_similarity,
    generate_answer,
    search,
)

# ── Testes de _distance_to_similarity ────────────────────────────────────────

class TestDistanceToSimilarity:
    """Testes para conversão de distância em similaridade.

    CONCEITO: Muitos bancos vetoriais retornam 'distância' (menor = mais similar).
    Convertemos para 'similaridade' (maior = mais similar) com: sim = 1 - dist.
    Os valores são clamped entre [0.0, 1.0] para evitar resultados inválidos.
    """

    def test_zero_distance_means_identical(self):
        """Distância 0 = vetores idênticos = similaridade máxima."""
        assert _distance_to_similarity(0.0) == 1.0

    def test_distance_one_means_no_similarity(self):
        """Distância 1.0 = vetores completamente diferentes."""
        assert _distance_to_similarity(1.0) == 0.0

    def test_intermediate_value(self):
        """Distância intermediária resulta em similaridade proporcional."""
        assert _distance_to_similarity(0.6125) == pytest.approx(0.3875)

    def test_clamps_negative_distance(self):
        """Distâncias negativas (inválidas) são clamped para similaridade 1.0."""
        assert _distance_to_similarity(-0.2) == 1.0

    def test_clamps_distance_above_one(self):
        """Distâncias > 1.0 são clamped para similaridade 0.0."""
        assert _distance_to_similarity(1.5) == 0.0


# ── Testes de parse_query_embedding_vector (Cohere Bedrock) ─────────────────

class TestParseQueryEmbeddingVector:
    """Cohere v3 (embeddings.float) e Cohere v4 (lista de vetores)."""

    def test_cohere_format_nested_float(self):
        response = {"embeddings": {"float": [[0.4, 0.5, 0.6]]}}
        result = parse_query_embedding_vector(response)
        assert result == [0.4, 0.5, 0.6]

    def test_cohere_v4_list_format_embeddings(self):
        response = {"embeddings": [[0.7, 0.8, 0.9]]}
        result = parse_query_embedding_vector(response)
        assert result == [0.7, 0.8, 0.9]

    def test_invalid_format_raises_value_error(self):
        with pytest.raises(ValueError, match="Formato inesperado"):
            parse_query_embedding_vector({"unexpected_key": "value"})


# ── Testes de _build_prompt ──────────────────────────────────────────────────

class TestBuildPrompt:
    """Testes para construção do prompt RAG.

    CONCEITO (Prompt Engineering):
        O prompt é a instrução enviada à LLM. No RAG, o prompt inclui:
        1. System instruction (papel do assistente)
        2. Pergunta do usuário
        3. Contexto recuperado (receitas encontradas)
        Isso permite que a LLM responda com base em dados reais.
    """

    def test_includes_system_instruction(self):
        """O prompt deve instruir a LLM sobre seu papel."""
        prompt = _build_prompt("frango", [])
        assert "assistente culinario" in prompt

    def test_includes_user_query(self):
        """O prompt deve conter a pergunta original do usuário."""
        prompt = _build_prompt("arroz com frango", [])
        assert "arroz com frango" in prompt

    def test_includes_recipe_context(self):
        """O prompt deve injetar o contexto das receitas recuperadas."""
        results = [
            {"title": "Frango Grelhado", "ingredients": "frango, sal", "instructions": "Grelhar"},
            {"title": "Arroz Branco", "ingredients": "arroz, agua", "instructions": "Cozinhar"},
        ]
        prompt = _build_prompt("frango", results)
        assert "Frango Grelhado" in prompt
        assert "Arroz Branco" in prompt
        assert "frango, sal" in prompt

    def test_numbers_recipes_sequentially(self):
        """Receitas são numeradas (1., 2., ...) para referência da LLM."""
        results = [{"title": "A", "ingredients": "", "instructions": ""}]
        prompt = _build_prompt("q", results)
        assert "1. A" in prompt


# ── Testes de search com mock do boto3 ───────────────────────────────────────

class TestSearchWithMockedBoto3:
    """Testes para a função search() com clientes boto3 mockados.

    CONCEITO (Monkeypatch para teste de integração):
        Em vez de chamar a AWS real, substituímos boto3.client() por
        objetos falsos que retornam respostas pré-definidas. Isso permite
        testar toda a lógica de busca sem rede ou credenciais.
    """

    def test_search_returns_results_with_metadata(self, monkeypatch, fake_settings):
        """Busca deve combinar resultados do S3 Vectors com metadados do S3."""

        class FakeBody:
            def read(self):
                return json.dumps({"embeddings": [[0.1] * 1024]}).encode()

        class FakeBedrockClient:
            def invoke_model(self, **kwargs):
                return {"body": FakeBody()}

        class FakeS3VectorsClient:
            def query_vectors(self, **kwargs):
                return {
                    "vectors": [
                        {
                            "key": "0",
                            "distance": 0.2,
                            "metadata": {
                                "title": "Bolo",
                                "ingredients": "farinha",
                                "instructions": "Misturar",
                                "image_s3_url": "s3://b/img.jpg",
                            },
                        }
                    ]
                }

        def fake_boto3_client(service, **kwargs):
            if service == "s3vectors":
                return FakeS3VectorsClient()
            if service == "bedrock-runtime":
                return FakeBedrockClient()
            raise ValueError(f"Servico inesperado: {service}")

        monkeypatch.setattr("api.rag_pipeline.boto3.client", fake_boto3_client)

        results = search("bolo de chocolate", 3, fake_settings)

        assert len(results) == 1
        assert results[0]["title"] == "Bolo"
        assert results[0]["similarity"] == pytest.approx(0.8)
        assert results[0]["image_s3_url"] == "s3://b/img.jpg"

    def test_search_skips_vectors_without_metadata(self, monkeypatch, fake_settings):
        """Vetores sem metadado correspondente são ignorados nos resultados."""

        class FakeBody:
            def read(self):
                return json.dumps({"embeddings": [[0.1] * 1024]}).encode()

        class FakeBedrockClient:
            def invoke_model(self, **kwargs):
                return {"body": FakeBody()}

        class FakeS3VectorsClient:
            def query_vectors(self, **kwargs):
                return {"vectors": [
                    {"key": "999", "distance": 0.1},  # sem metadado
                ]}

        def fake_boto3_client(service, **kwargs):
            if service == "s3vectors":
                return FakeS3VectorsClient()
            if service == "bedrock-runtime":
                return FakeBedrockClient()
            raise ValueError(f"Servico inesperado: {service}")

        monkeypatch.setattr("api.rag_pipeline.boto3.client", fake_boto3_client)

        results = search("algo", 3, fake_settings)
        assert results == []


# ── Testes de generate_answer ────────────────────────────────────────────────

class TestGenerateAnswer:
    """Testes da geração de resposta pela LLM.

    CONCEITO (Generation no RAG):
        Após recuperar receitas relevantes, enviamos o contexto + pergunta
        para a LLM, que gera uma resposta em linguagem natural.
    """

    def test_returns_fallback_when_no_results(self, fake_settings):
        """Sem resultados, retorna mensagem padrão sem chamar a LLM."""
        answer = generate_answer("frango", [], fake_settings)
        assert "Nao encontrei" in answer

    def test_calls_llm_with_anthropic_format(self, monkeypatch, fake_settings):
        """Claude Haiku no Bedrock usa anthropic_version + messages (Content blocks)."""

        class FakeBody:
            def read(self):
                return json.dumps({"content": [{"text": "Use frango grelhado."}]}).encode()

        class FakeBedrockClient:
            def invoke_model(self, **kwargs):
                body = json.loads(kwargs["body"])
                assert body.get("anthropic_version") == "bedrock-2023-05-31"
                assert "messages" in body
                return {"body": FakeBody()}

        monkeypatch.setattr("api.rag_pipeline.boto3.client", lambda *a, **kw: FakeBedrockClient())

        results = [{"title": "Frango", "ingredients": "frango", "instructions": "Grelhar"}]
        answer = generate_answer("receita frango", results, fake_settings)
        assert answer == "Use frango grelhado."
