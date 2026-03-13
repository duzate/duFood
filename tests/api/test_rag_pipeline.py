from __future__ import annotations

from api.rag_pipeline import _cosine_similarity


def test_cosine_similarity_basic():
    assert _cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0

