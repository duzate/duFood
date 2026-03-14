"""Configuração centralizada do projeto via variáveis de ambiente.

CONCEITO (12-Factor App — Config):
    O padrão 12-Factor App recomenda armazenar TODA configuração em
    variáveis de ambiente. Isso permite:
    - Trocar entre ambientes (dev/staging/prod) sem alterar código
    - Manter segredos (API keys) fora do repositório
    - Usar o mesmo código em diferentes infraestruturas

CONCEITO (Dataclass Imutável):
    Settings usa @dataclass(frozen=True), impedindo alteração após criação.
    Isso evita bugs sutis onde código altera configurações em runtime.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _required_env(name: str) -> str:
    """Lê variável de ambiente obrigatória, falhando rápido se ausente.

    CONCEITO (Fail Fast):
        É melhor falhar na inicialização do que descobrir a falta de
        uma variável durante uma requisição do usuário.
    """
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Variavel obrigatoria ausente: {name}")
    return value


def _ensure_us_prefix(model_id: str) -> str:
    """Adiciona prefixo 'us.' a modelos Anthropic/Cohere para cross-region inference.

    CONCEITO (Cross-Region Inference no Bedrock):
        Modelos de terceiros (Anthropic, Cohere) no Bedrock requerem
        o prefixo 'us.' quando acessados via cross-region inference.
        Modelos Amazon nativos (Titan, Nova) não precisam.
    """
    if model_id.startswith(("anthropic.", "cohere.")) and not model_id.startswith("us."):
        return f"us.{model_id}"
    return model_id


@dataclass(frozen=True)
class Settings:
    aws_region: str = field(default_factory=lambda: _required_env("AWS_REGION"))
    s3_bucket: str = field(default_factory=lambda: _required_env("S3_BUCKET"))
    vector_bucket_name: str = field(default_factory=lambda: _required_env("VECTOR_BUCKET_NAME"))
    vector_index_name: str = field(default_factory=lambda: _required_env("VECTOR_INDEX_NAME"))
    bedrock_model_id: str = field(default_factory=lambda: _ensure_us_prefix(_required_env("BEDROCK_MODEL_ID")))
    llm_model_id: str = field(default_factory=lambda: _ensure_us_prefix(_required_env("LLM_MODEL_ID")))
    llm_max_tokens: int = field(default_factory=lambda: int(_required_env("LLM_MAX_TOKENS")))
    output_dimension: int = field(default_factory=lambda: int(_required_env("OUTPUT_DIMENSION")))
    top_k_default: int = field(default_factory=lambda: int(_required_env("TOP_K_DEFAULT")))
    max_rows: int = field(default_factory=lambda: int(_required_env("MAX_ROWS")))

