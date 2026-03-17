from __future__ import annotations

import argparse
import csv
import io
import json
import tempfile
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

import boto3
import numpy as np
from botocore.exceptions import ClientError
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential


@dataclass
class RowDoc:
    row_id: int
    text: str
    metadata: Dict[str, str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip-path", required=True)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--max-rows", type=int, required=True)
    parser.add_argument("--batch-size", type=int, required=True)
    parser.add_argument("--workers", type=int, required=True)
    parser.add_argument("--vectors-prefix", required=True)
    parser.add_argument("--metadata-prefix", required=True)
    parser.add_argument("--output-dimension", type=int, required=True)
    parser.add_argument("--bedrock-model-id", required=True)
    parser.add_argument("--vector-bucket-name", required=True)
    parser.add_argument("--vector-index-name", required=True)
    parser.add_argument("--checkpoint-key", required=True)
    return parser.parse_args()


def extract_zip(zip_path: Path, target_dir: Path) -> None:
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)


def find_csv(root: Path) -> Path:
    matches = list(root.rglob("*.csv"))
    if not matches:
        raise FileNotFoundError("CSV nao encontrado no zip")
    return matches[0]


def read_rows(csv_path: Path, max_rows: int) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    with csv_path.open("r", encoding="utf-8", errors="ignore", newline="") as file:
        reader = csv.DictReader(file)
        for idx, row in enumerate(reader):
            if idx >= max_rows:
                break
            out.append(row)
    return out


@retry(wait=wait_exponential(multiplier=1, min=1, max=10), stop=stop_after_attempt(5))
def s3_put_json(s3_client, bucket: str, key: str, payload: dict) -> None:
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(payload, ensure_ascii=True).encode("utf-8"),
        ContentType="application/json",
    )


@retry(wait=wait_exponential(multiplier=1, min=1, max=10), stop=stop_after_attempt(5))
def s3_get_json(s3_client, bucket: str, key: str) -> dict:
    obj = s3_client.get_object(Bucket=bucket, Key=key)
    return json.loads(obj["Body"].read().decode("utf-8"))


def load_manifest(s3_client, bucket: str, metadata_prefix: str) -> Dict[str, str]:
    key = f"{metadata_prefix.rstrip('/')}/image_manifest.json"
    try:
        return s3_get_json(s3_client, bucket, key)
    except ClientError:
        return {}


def make_doc(row: Dict[str, str], row_id: int, manifest: Dict[str, str], bucket: str) -> RowDoc:
    title = (row.get("Title") or "").strip()
    ingredients = (row.get("Ingredients") or "").strip()
    instructions = (row.get("Instructions") or "").strip()
    image_name = (row.get("Image_Name") or "").strip()
    image_key = manifest.get(image_name, f"s3://{bucket}/images/{image_name}.jpg")
    text = f"{title}\nIngredients: {ingredients}\nInstructions: {instructions}".strip()
    metadata = {
        "row_id": str(row_id),
        "title": title,
        "ingredients": ingredients,
        "instructions": instructions,
        "image_name": image_name,
        "image_s3_url": image_key,
    }
    return RowDoc(row_id=row_id, text=text, metadata=metadata)


def chunked(items: Sequence[RowDoc], size: int) -> Iterable[Sequence[RowDoc]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def extract_embeddings(response: dict) -> List[List[float]]:
    if isinstance(response.get("embedding"), list):
        return [response["embedding"]]
    emb = response.get("embeddings")
    if isinstance(emb, dict) and "float" in emb:
        return emb["float"]
    if isinstance(emb, list):
        return emb
    raise ValueError("Formato de embeddings inesperado")


def _retryable_bedrock_error(exc: Exception) -> bool:
    if not isinstance(exc, ClientError):
        return True
    code = exc.response.get("Error", {}).get("Code", "")
    return code in {"ThrottlingException", "ServiceUnavailableException", "InternalServerException"}


@retry(
    retry=retry_if_exception(_retryable_bedrock_error),
    wait=wait_exponential(multiplier=1, min=1, max=20),
    stop=stop_after_attempt(5),
)
def embed_batch(client, model_id: str, texts: List[str], output_dimension: int) -> List[List[float]]:
    if model_id.startswith("amazon.titan-embed-text"):
        out: List[List[float]] = []
        for text in texts:
            payload = {"inputText": text, "dimensions": output_dimension}
            response = client.invoke_model(
                modelId=model_id,
                accept="application/json",
                contentType="application/json",
                body=json.dumps(payload).encode("utf-8"),
            )
            parsed = json.loads(response["body"].read())
            out.extend(extract_embeddings(parsed))
        return out
    payload = {
        "input_type": "search_document",
        "texts": texts,
        "output_dimension": output_dimension,
        "embedding_types": ["float"],
    }
    response = client.invoke_model(
        modelId=model_id,
        accept="application/json",
        contentType="application/json",
        body=json.dumps(payload).encode("utf-8"),
    )
    parsed = json.loads(response["body"].read())
    return extract_embeddings(parsed)




def ensure_s3vectors_resources(s3vectors_client, vector_bucket_name: str, vector_index_name: str, output_dimension: int) -> None:
    try:
        s3vectors_client.create_vector_bucket(vectorBucketName=vector_bucket_name)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConflictException":
            raise

    try:
        s3vectors_client.create_index(
            vectorBucketName=vector_bucket_name,
            indexName=vector_index_name,
            dataType="float32",
            dimension=output_dimension,
            distanceMetric="cosine",
            metadataConfiguration={
                "nonFilterableMetadataKeys": ["ingredients", "instructions"]
            },
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConflictException":
            raise
        # If it exists but we need to update it, we might need to delete and recreate.
        # For now, I'll assume we delete it manually or force it here.
        pass


def main() -> None:
    args = parse_args()
    s3 = boto3.client("s3", region_name=args.region)
    s3vectors = boto3.client("s3vectors", region_name=args.region)
    bedrock = boto3.client("bedrock-runtime", region_name=args.region)
    ensure_s3vectors_resources(
        s3vectors_client=s3vectors,
        vector_bucket_name=args.vector_bucket_name,
        vector_index_name=args.vector_index_name,
        output_dimension=args.output_dimension,
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        extract_zip(Path(args.zip_path), tmp_dir)
        csv_path = find_csv(tmp_dir)
        rows = read_rows(csv_path, args.max_rows)
        manifest = load_manifest(s3, args.bucket, args.metadata_prefix)
        docs = [make_doc(row, idx, manifest, args.bucket) for idx, row in enumerate(rows)]

    processed = 0
    success = 0
    failed = 0
    _counter_lock = threading.Lock()

    batch_docs = list(chunked(docs, args.batch_size))

    def process_batch(batch_index: int, batch: Sequence[RowDoc]) -> None:
        nonlocal processed, success, failed
        try:
            texts = [item.text for item in batch]
            vectors = embed_batch(bedrock, args.bedrock_model_id, texts, args.output_dimension)
            put_payload = []
            for item, vector in zip(batch, vectors):
                vector_f32 = np.asarray(vector, dtype=np.float32).tolist()
                put_payload.append(
                    {
                        "key": str(item.row_id),
                        "data": {"float32": vector_f32},
                        "metadata": item.metadata,
                    }
                )
            s3vectors.put_vectors(
                vectorBucketName=args.vector_bucket_name,
                indexName=args.vector_index_name,
                vectors=put_payload,
            )
            # CONCEITO: Lock protege contadores compartilhados entre threads.
            with _counter_lock:
                processed += len(batch)
                success += len(batch)
                s3_put_json(
                    s3,
                    args.bucket,
                    args.checkpoint_key,
                    {"last_batch": batch_index, "processed": processed, "success": success, "failed": failed},
                )
        except Exception as e:
            print(f"Error in batch {batch_index}: {e}")
            raise

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(process_batch, idx, batch): idx for idx, batch in enumerate(batch_docs)}
        for future in as_completed(futures):
            try:
                future.result()
            except Exception:
                failed += 1

    print(json.dumps({"processed": processed, "success": success, "failed": failed}))


if __name__ == "__main__":
    main()

