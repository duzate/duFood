from __future__ import annotations

from api.config import Settings


def test_load_required_env_vars(monkeypatch):
    monkeypatch.setenv("S3_BUCKET", "bucket")
    monkeypatch.setenv("VECTOR_BUCKET_NAME", "vector-bucket")
    monkeypatch.setenv("VECTOR_INDEX_NAME", "recipes-index")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "amazon.titan-embed-text-v2:0")
    monkeypatch.setenv("LLM_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
    monkeypatch.setenv("LLM_MAX_TOKENS", "300")
    monkeypatch.setenv("OUTPUT_DIMENSION", "1024")
    monkeypatch.setenv("TOP_K_DEFAULT", "3")
    monkeypatch.setenv("MAX_ROWS", "1000")

    s = Settings()

    assert s.s3_bucket == "bucket"
    assert s.vector_bucket_name == "vector-bucket"
    assert s.vector_index_name == "recipes-index"
    assert s.bedrock_model_id == "amazon.titan-embed-text-v2:0"
    assert s.llm_model_id == "us.anthropic.claude-haiku-4-5-20251001-v1:0"


def test_model_ids_apply_us_prefix_for_anthropic_or_cohere(monkeypatch):
    monkeypatch.setenv("S3_BUCKET", "bucket")
    monkeypatch.setenv("VECTOR_BUCKET_NAME", "vector-bucket")
    monkeypatch.setenv("VECTOR_INDEX_NAME", "recipes-index")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "cohere.embed-v4:0")
    monkeypatch.setenv("LLM_MODEL_ID", "anthropic.claude-haiku-4-5-20251001-v1:0")
    monkeypatch.setenv("LLM_MAX_TOKENS", "300")
    monkeypatch.setenv("OUTPUT_DIMENSION", "1024")
    monkeypatch.setenv("TOP_K_DEFAULT", "3")
    monkeypatch.setenv("MAX_ROWS", "1000")

    s = Settings()

    assert s.bedrock_model_id == "us.cohere.embed-v4:0"
    assert s.llm_model_id == "us.anthropic.claude-haiku-4-5-20251001-v1:0"

