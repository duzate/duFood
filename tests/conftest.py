"""Fixtures compartilhadas para todos os testes do projeto.

CONCEITO (Fixtures do Pytest):
    Fixtures são funções que fornecem dados ou objetos reutilizáveis para testes.
    Usar fixtures evita duplicação de setup e torna os testes mais legíveis.

    O pytest descobre automaticamente fixtures definidas em conftest.py e as
    injeta nos testes que declaram parâmetros com o mesmo nome da fixture.

    Exemplo:
        def test_algo(fake_settings):
            # 'fake_settings' é injetado automaticamente pelo pytest
            assert fake_settings.aws_region == "us-east-1"
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import pytest

# ── Fixture: variáveis de ambiente padrão ────────────────────────────────────

_DEFAULT_ENV = {
    "AWS_REGION": "us-east-1",
    "S3_BUCKET": "test-bucket",
    "VECTOR_BUCKET_NAME": "test-vector-bucket",
    "VECTOR_INDEX_NAME": "test-recipes-index",
    "BEDROCK_MODEL_ID": "cohere.embed-v4:0",
    "LLM_MODEL_ID": "anthropic.claude-haiku-4-5-20251001-v1:0",
    "LLM_MAX_TOKENS": "300",
    "OUTPUT_DIMENSION": "1024",
    "TOP_K_DEFAULT": "3",
    "MAX_ROWS": "100",
    "API_SEARCH_URL": "http://localhost:8000/search",
}

# Preenche os.environ antes dos testes importarem os módulos,
# evitando que os ValueError no nível do módulo abortem a coleção do pytest
# em ambientes de CI onde não há arquivo .env
for key, value in _DEFAULT_ENV.items():
    if key not in os.environ:
        os.environ[key] = value


@pytest.fixture
def env_vars(monkeypatch):
    """Seta todas as variáveis de ambiente necessárias para instanciar Settings.

    CONCEITO (monkeypatch):
        monkeypatch é uma fixture built-in do pytest que permite alterar
        temporariamente variáveis de ambiente, atributos de objetos, etc.
        As alterações são revertidas automaticamente após cada teste.
    """
    for key, value in _DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    return _DEFAULT_ENV


# ── Fixture: Settings falso (sem dependência de env vars) ────────────────────

@dataclass(frozen=True)
class FakeSettings:
    """Settings falso para testes que não precisam de variáveis de ambiente reais.

    CONCEITO (Test Double - Fake):
        Um Fake é um objeto que imita a interface do objeto real, mas com
        implementação simplificada. Aqui, evitamos ler variáveis de ambiente
        e usamos valores fixos para tornar os testes determinísticos.
    """
    aws_region: str = "us-east-1"
    s3_bucket: str = "test-bucket"
    vector_bucket_name: str = "test-vector-bucket"
    vector_index_name: str = "test-recipes-index"
    bedrock_model_id: str = "us.cohere.embed-v4:0"
    llm_model_id: str = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
    llm_max_tokens: int = 300
    output_dimension: int = 1024
    top_k_default: int = 3
    max_rows: int = 100


@pytest.fixture
def fake_settings():
    """Retorna instância de FakeSettings para uso em testes unitários."""
    return FakeSettings()
