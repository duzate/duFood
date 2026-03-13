from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app


def test_post_search_validation_422_without_query():
    client = TestClient(app)
    response = client.post("/search", json={"top_k": 3})
    assert response.status_code == 422

