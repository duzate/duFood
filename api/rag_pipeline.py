from __future__ import annotations

import json
import math
from typing import Dict, List

import boto3

from api.config import Settings


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _extract_query_embedding(response: dict) -> List[float]:
    if isinstance(response.get("embedding"), list):
        return response["embedding"]
    emb = response.get("embeddings", {})
    if isinstance(emb, dict) and "float" in emb:
        return emb["float"][0]
    if isinstance(emb, list):
        return emb[0]
    raise ValueError("Formato inesperado de embedding da query")


def _read_jsonl_objects(s3_client, bucket: str, key: str) -> List[dict]:
    obj = s3_client.get_object(Bucket=bucket, Key=key)
    body = obj["Body"].read().decode("utf-8")
    rows = []
    for line in body.splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _collect_part_keys(s3_client, bucket: str, prefix: str) -> List[str]:
    paginator = s3_client.get_paginator("list_objects_v2")
    out: List[str] = []
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for item in page.get("Contents", []):
            key = item["Key"]
            if key.endswith(".jsonl"):
                out.append(key)
    return sorted(out)


def _load_metadata_map(s3_client, bucket: str) -> Dict[str, dict]:
    metadata_keys = _collect_part_keys(s3_client, bucket, "metadata/")
    out: Dict[str, dict] = {}
    for m_key in metadata_keys:
        metadata_rows = _read_jsonl_objects(s3_client, bucket, m_key)
        for row in metadata_rows:
            out[str(row.get("row_id", ""))] = row
    return out


def search(query: str, top_k: int, settings: Settings) -> List[dict]:
    s3 = boto3.client("s3", region_name=settings.aws_region)
    s3vectors = boto3.client("s3vectors", region_name=settings.aws_region)
    bedrock = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    if settings.bedrock_model_id.startswith("amazon.titan-embed-text"):
        payload = {"inputText": query, "dimensions": settings.output_dimension}
    else:
        payload = {
            "input_type": "search_query",
            "texts": [query],
            "output_dimension": settings.output_dimension,
            "embedding_types": ["float"],
        }
    response = bedrock.invoke_model(
        modelId=settings.bedrock_model_id,
        accept="application/json",
        contentType="application/json",
        body=json.dumps(payload).encode("utf-8"),
    )
    qvec = _extract_query_embedding(json.loads(response["body"].read()))
    query_result = s3vectors.query_vectors(
        vectorBucketName=settings.vector_bucket_name,
        indexName=settings.vector_index_name,
        topK=top_k,
        queryVector={"float32": qvec},
        returnDistance=True,
        returnMetadata=False,
    )
    metadata_map = _load_metadata_map(s3, settings.s3_bucket)
    output = []
    for item in query_result.get("vectors", []):
        key = item.get("key", "")
        md = metadata_map.get(str(key), {})
        distance = float(item.get("distance", 1.0))
        output.append(
            {
                "title": md.get("title", ""),
                "ingredients": md.get("ingredients", ""),
                "instructions": md.get("instructions", ""),
                "image_s3_url": md.get("image_s3_url", ""),
                "score": max(0.0, 1.0 - distance),
            }
        )
    return output


def generate_answer(query: str, results: List[dict], settings: Settings) -> str:
    if not results:
        return "Nao encontrei receitas relevantes para essa busca."

    context_lines = []
    for idx, item in enumerate(results, start=1):
        context_lines.append(
            f"{idx}. {item.get('title','')}\n"
            f"Ingredientes: {item.get('ingredients','')}\n"
            f"Instrucoes: {item.get('instructions','')}\n"
        )
    context = "\n".join(context_lines)

    prompt = (
        "Voce e um assistente culinario. Responda em portugues, de forma objetiva, usando apenas o contexto.\n"
        f"Pergunta do usuario: {query}\n\n"
        f"Contexto de receitas:\n{context}\n"
        "Resposta:"
    )

    bedrock = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": settings.llm_max_tokens,
        "temperature": 0.2,
        "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
    }
    response = bedrock.invoke_model(
        modelId=settings.llm_model_id,
        accept="application/json",
        contentType="application/json",
        body=json.dumps(body).encode("utf-8"),
    )
    payload = json.loads(response["body"].read())
    content = payload.get("content", [])
    if not content:
        return ""
    return str(content[0].get("text", "")).strip()

