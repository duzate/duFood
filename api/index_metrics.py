from __future__ import annotations

import json
from typing import Dict, Set

from api.config import Settings
from api.rag_pipeline import _bedrock_client, _s3vectors_client  # clientes cacheados

import boto3  # apenas para o client S3 padrão (s3vectors cacheado via rag_pipeline)


def _list_vector_keys(
    s3vectors_client,
    vector_bucket_name: str,
    index_name: str,
    segment_count: int,
    max_results: int,
) -> Set[str]:
    keys: Set[str] = set()
    for segment_index in range(segment_count):
        next_token = None
        while True:
            params = {
                "vectorBucketName": vector_bucket_name,
                "indexName": index_name,
                "segmentCount": segment_count,
                "segmentIndex": segment_index,
                "maxResults": max_results,
                "returnData": False,
                "returnMetadata": False,
            }
            if next_token:
                params["nextToken"] = next_token
            response = s3vectors_client.list_vectors(**params)
            for item in response.get("vectors", []):
                key = str(item.get("key", "")).strip()
                if key:
                    keys.add(key)
            next_token = response.get("nextToken") or response.get("NextToken")
            if not next_token:
                break
    return keys


def _collect_metadata_row_ids(s3_client, bucket: str, metadata_prefix: str) -> Set[str]:
    paginator = s3_client.get_paginator("list_objects_v2")
    row_ids: Set[str] = set()
    prefix = metadata_prefix.rstrip("/") + "/"
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for item in page.get("Contents", []):
            key = item["Key"]
            if not key.endswith(".jsonl"):
                continue
            obj = s3_client.get_object(Bucket=bucket, Key=key)
            body = obj["Body"].read().decode("utf-8")
            for line in body.splitlines():
                line = line.strip()
                if not line:
                    continue
                parsed = json.loads(line)
                row_id = str(parsed.get("row_id", "")).strip()
                if row_id:
                    row_ids.add(row_id)
    return row_ids


def evaluate_index_metrics(
    settings: Settings,
    metadata_prefix: str = "metadata",
    segment_count: int = 1,
    max_results: int = 1000,
) -> Dict[str, object]:
    if segment_count < 1:
        raise ValueError("segment_count deve ser >= 1")
    if max_results < 1:
        raise ValueError("max_results deve ser >= 1")

    s3 = boto3.client("s3", region_name=settings.aws_region)
    s3vectors = _s3vectors_client(settings.aws_region)

    index_response = s3vectors.get_index(
        vectorBucketName=settings.vector_bucket_name,
        indexName=settings.vector_index_name,
    )
    index_info = index_response.get("index", {})
    vector_keys = _list_vector_keys(
        s3vectors_client=s3vectors,
        vector_bucket_name=settings.vector_bucket_name,
        index_name=settings.vector_index_name,
        segment_count=segment_count,
        max_results=max_results,
    )
    metadata_row_ids = _collect_metadata_row_ids(s3, settings.s3_bucket, metadata_prefix)

    missing_metadata_keys = sorted(vector_keys - metadata_row_ids)
    metadata_without_vector = sorted(metadata_row_ids - vector_keys)
    vector_count = len(vector_keys)
    matched_count = vector_count - len(missing_metadata_keys)
    coverage = (matched_count / vector_count) if vector_count else 0.0

    return {
        "vector_bucket_name": settings.vector_bucket_name,
        "vector_index_name": settings.vector_index_name,
        "index_arn": index_info.get("indexArn", ""),
        "dimension": index_info.get("dimension"),
        "data_type": index_info.get("dataType", ""),
        "distance_metric": index_info.get("distanceMetric", ""),
        "vector_count": vector_count,
        "metadata_count": len(metadata_row_ids),
        "matched_count": matched_count,
        "missing_metadata_count": len(missing_metadata_keys),
        "metadata_without_vector_count": len(metadata_without_vector),
        "coverage_ratio": coverage,
        "missing_metadata_keys": missing_metadata_keys,
        "metadata_without_vector_keys": metadata_without_vector,
    }
