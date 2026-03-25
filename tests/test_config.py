"""Testes para api/config.py — configuração centralizada.

CONCEITO (Configuração por Variáveis de Ambiente):
    O padrão "12-Factor App" recomenda armazenar configuração em variáveis
    de ambiente. Isso permite trocar entre ambientes (dev/staging/prod)
    sem alterar código. O dotenv carrega variáveis de um arquivo .env local.

CONCEITO (Dataclass Imutável):
    Settings usa @dataclass(frozen=True), tornando a instância imutável
    após criação. Isso evita bugs causados por alteração acidental de
    configurações em tempo de execução.
"""
from __future__ import annotations

import pytest

from api.config import Settings


class TestSettingsFromEnv:
    """Testes de carregamento de configurações a partir de variáveis de ambiente."""

    def test_loads_all_required_env_vars(self, env_vars):
        """Todas as variáveis obrigatórias devem ser carregadas corretamente.

        CONCEITO (Fixture env_vars):
            A fixture 'env_vars' (definida em conftest.py) seta todas as
            variáveis de ambiente necessárias antes do teste. O monkeypatch
            reverte tudo após a execução.
        """
        s = Settings()

        assert s.s3_bucket == "test-bucket"
        assert s.vector_bucket_name == "test-vector-bucket"
        assert s.vector_index_name == "test-recipes-index"
        assert s.aws_region == "us-east-1"
        assert s.output_dimension == 1024
        assert s.top_k_default == 3

    def test_raises_on_missing_env_var(self, monkeypatch):
        """Variáveis obrigatórias ausentes devem levantar ValueError.

        CONCEITO (Fail Fast):
            É melhor falhar imediatamente na inicialização do que
            descobrir a falta de uma variável durante uma requisição.
        """
        monkeypatch.delenv("AWS_REGION", raising=False)
        monkeypatch.delenv("S3_BUCKET", raising=False)

        with pytest.raises(ValueError, match="obrigatoria ausente"):
            Settings()


class TestModelIdPrefixing:
    """Testes do prefixo 'us.' aplicado automaticamente a model IDs.

    CONCEITO (Cross-Region Inference):
        Modelos Anthropic e Cohere no Bedrock requerem o prefixo 'us.'
        para cross-region inference. A função _ensure_us_prefix aplica
        isso automaticamente, evitando erros de configuração.
    """

    def test_adds_us_prefix_to_anthropic(self, env_vars, monkeypatch):
        """Modelo Anthropic sem prefixo deve receber 'us.' automaticamente."""
        monkeypatch.setenv("LLM_MODEL_ID", "anthropic.claude-haiku-4-5-20251001-v1:0")

        s = Settings()
        assert s.llm_model_id == "us.anthropic.claude-haiku-4-5-20251001-v1:0"

    def test_adds_us_prefix_to_cohere(self, env_vars, monkeypatch):
        """Modelo Cohere sem prefixo deve receber 'us.' automaticamente."""
        monkeypatch.setenv("BEDROCK_MODEL_ID", "cohere.embed-v4:0")

        s = Settings()
        assert s.bedrock_model_id == "us.cohere.embed-v4:0"

    def test_does_not_double_prefix(self, env_vars, monkeypatch):
        """Modelo que já tem 'us.' não deve receber prefixo duplicado."""
        monkeypatch.setenv("BEDROCK_MODEL_ID", "us.cohere.embed-v4:0")

        s = Settings()
        assert s.bedrock_model_id == "us.cohere.embed-v4:0"

    def test_does_not_prefix_amazon_model_ids(self, env_vars, monkeypatch):
        """IDs que começam com amazon. não recebem prefixo us."""
        monkeypatch.setenv("BEDROCK_MODEL_ID", "amazon.fake-embedding-v1:0")
        s = Settings()
        assert s.bedrock_model_id == "amazon.fake-embedding-v1:0"
        assert not s.bedrock_model_id.startswith("us.")
