from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


load_dotenv()


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Variavel obrigatoria ausente: {name}")
    return value


def _ensure_us_prefix(model_id: str) -> str:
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
    llm_model_id: str = field(
        default_factory=lambda: _ensure_us_prefix(
            os.getenv("LLM_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
        )
    )
    llm_max_tokens: int = field(default_factory=lambda: int(os.getenv("LLM_MAX_TOKENS", "400")))
    output_dimension: int = field(default_factory=lambda: int(_required_env("OUTPUT_DIMENSION")))
    top_k_default: int = field(default_factory=lambda: int(_required_env("TOP_K_DEFAULT")))
    max_rows: int = field(default_factory=lambda: int(_required_env("MAX_ROWS")))

