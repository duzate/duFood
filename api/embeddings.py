"""Parsing das respostas de embedding Cohere no Amazon Bedrock (v3/v4)."""
from __future__ import annotations


def parse_bedrock_embedding_matrix(response: dict) -> list[list[float]]:
    if "embeddings" not in response:
        raise ValueError(f"Formato inesperado na resposta do Bedrock: {response}")
    emb = response["embeddings"]
    if isinstance(emb, dict):
        return emb.get("float", [])
    return emb

def parse_query_embedding_vector(response: dict) -> list[float]:
    matrix = parse_bedrock_embedding_matrix(response)
    if not matrix:
        raise ValueError("Lista de embeddings vazia.")
    return matrix[0]
