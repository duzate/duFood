from __future__ import annotations

import pytest

from api.index_metrics import evaluate_index_metrics


class FakeBody:
    def __init__(self, text: str):
        self._text = text

    def read(self) -> bytes:
        return self._text.encode("utf-8")


class FakePaginator:
    def paginate(self, **kwargs):
        assert kwargs["Bucket"] == "bucket"
        assert kwargs["Prefix"] == "metadata/"
        return [
            {"Contents": [{"Key": "metadata/part-00000.jsonl"}]},
            {"Contents": [{"Key": "metadata/part-00001.jsonl"}]},
        ]


class FakeS3Client:
    def get_paginator(self, name: str):
        assert name == "list_objects_v2"
        return FakePaginator()

    def get_object(self, Bucket: str, Key: str):
        assert Bucket == "bucket"
        if Key == "metadata/part-00000.jsonl":
            return {"Body": FakeBody('{"row_id":"1"}\n{"row_id":"2"}\n{"row_id":"7"}\n')}
        if Key == "metadata/part-00001.jsonl":
            return {"Body": FakeBody('{"row_id":"3"}\n{"row_id":"4"}\n{"row_id":"5"}\n')}
        raise AssertionError(f"chave inesperada: {Key}")


class FakeS3VectorsClient:
    def get_index(self, **kwargs):
        assert kwargs["vectorBucketName"] == "v-bucket"
        assert kwargs["indexName"] == "recipes"
        return {
            "index": {
                "indexArn": "arn:aws:s3vectors:us-east-1:123:bucket/v-bucket/index/recipes",
                "dimension": 1024,
                "dataType": "float32",
                "distanceMetric": "cosine",
            }
        }

    def list_vectors(self, **kwargs):
        segment_index = kwargs["segmentIndex"]
        token = kwargs.get("nextToken")
        if segment_index == 0 and token is None:
            return {"vectors": [{"key": "1"}, {"key": "2"}], "nextToken": "a"}
        if segment_index == 0 and token == "a":
            return {"vectors": [{"key": "3"}]}
        if segment_index == 1 and token is None:
            return {"vectors": [{"key": "4"}], "NextToken": "b"}
        if segment_index == 1 and token == "b":
            return {"vectors": [{"key": "5"}, {"key": "6"}]}
        raise AssertionError(f"chamada inesperada list_vectors: {kwargs}")


@pytest.fixture
def fake_settings():
    class _Settings:
        aws_region = "us-east-1"
        s3_bucket = "bucket"
        vector_bucket_name = "v-bucket"
        vector_index_name = "recipes"

    return _Settings()


def test_evaluate_index_metrics(monkeypatch, fake_settings):
    def _fake_client(service_name: str, region_name: str):
        assert region_name == "us-east-1"
        if service_name == "s3":
            return FakeS3Client()
        if service_name == "s3vectors":
            return FakeS3VectorsClient()
        raise AssertionError(f"servico inesperado: {service_name}")

    monkeypatch.setattr("api.index_metrics.boto3.client", _fake_client)

    metrics = evaluate_index_metrics(
        settings=fake_settings,
        metadata_prefix="metadata",
        segment_count=2,
        max_results=1000,
    )

    assert metrics["dimension"] == 1024
    assert metrics["data_type"] == "float32"
    assert metrics["distance_metric"] == "cosine"
    assert metrics["vector_count"] == 6
    assert metrics["metadata_count"] == 6
    assert metrics["matched_count"] == 5
    assert metrics["missing_metadata_count"] == 1
    assert metrics["metadata_without_vector_count"] == 1
    assert metrics["coverage_ratio"] == pytest.approx(5 / 6)
    assert metrics["missing_metadata_keys"] == ["6"]
    assert metrics["metadata_without_vector_keys"] == ["7"]
