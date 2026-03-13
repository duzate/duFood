from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, Iterable, Tuple

import boto3
from botocore.exceptions import ClientError
from tenacity import retry, stop_after_attempt, wait_exponential


@retry(wait=wait_exponential(multiplier=1, min=1, max=10), stop=stop_after_attempt(5))
def object_exists(s3_client, bucket: str, key: str) -> bool:
    try:
        s3_client.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as exc:
        status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if status_code == 404:
            return False
        raise


@retry(wait=wait_exponential(multiplier=1, min=1, max=10), stop=stop_after_attempt(5))
def upload_file(s3_client, bucket: str, key: str, file_path: str) -> None:
    s3_client.upload_file(file_path, bucket, key)


def list_images(images_dir: Path) -> Iterable[Path]:
    allowed = {".jpg", ".jpeg", ".png", ".webp"}
    for path in images_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in allowed:
            yield path


def build_key(prefix: str, image_path: Path) -> str:
    return f"{prefix.rstrip('/')}/{image_path.name}"


def upload_one(s3_client, bucket: str, prefix: str, image_path: Path) -> Tuple[str, str]:
    key = build_key(prefix, image_path)
    if object_exists(s3_client, bucket, key):
        return ("skipped", key)
    upload_file(s3_client, bucket, key, str(image_path))
    return ("uploaded", key)


def save_manifest(s3_client, bucket: str, metadata_prefix: str, manifest: Dict[str, str]) -> None:
    key = f"{metadata_prefix.rstrip('/')}/image_manifest.json"
    body = json.dumps(manifest, ensure_ascii=True).encode("utf-8")
    s3_client.put_object(Bucket=bucket, Key=key, Body=body, ContentType="application/json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--images-dir", required=True)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--images-prefix", default="images")
    parser.add_argument("--metadata-prefix", default="metadata")
    parser.add_argument("--workers", type=int, default=8)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    s3 = boto3.client("s3", region_name=args.region)

    image_paths = list(list_images(Path(args.images_dir)))
    processed = 0
    success = 0
    failed = 0
    skipped = 0
    manifest: Dict[str, str] = {}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(upload_one, s3, args.bucket, args.images_prefix, path): path for path in image_paths}
        for future in as_completed(futures):
            processed += 1
            src = futures[future]
            try:
                status, key = future.result()
                s3_url = f"s3://{args.bucket}/{key}"
                manifest[src.stem] = s3_url
                if status == "uploaded":
                    success += 1
                else:
                    skipped += 1
            except Exception:
                failed += 1

    save_manifest(s3, args.bucket, args.metadata_prefix, manifest)

    print(
        json.dumps(
            {
                "processed": processed,
                "success": success,
                "failed": failed,
                "skipped": skipped,
                "manifest_size": len(manifest),
            }
        )
    )


if __name__ == "__main__":
    main()

