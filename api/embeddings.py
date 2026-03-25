"""Parsing das respostas de embedding Cohere no Amazon Bedrock (v3/v4)."""
from __future__ import annotations

from typing import List


def parse_bedrock_embedding_matrix(response: dict) -> List[List[float]]:
    emb = response.get("embeddings")
    if emb is None:
        raise ValueError("Formato inesperado")
    if isinstance(emb, dict) and "float" in emb:
        return emb["float"]
    if isinstance(emb, list):
        return emb
    raise ValueError("Formato inesperado")


def parse_query_embedding_vector(response: dict) -> List[float]:
    rows = parse_bedrock_embedding_matrix(response)
    if not rows:
        raise ValueError("Formato inesperado")
    return rows[0]
