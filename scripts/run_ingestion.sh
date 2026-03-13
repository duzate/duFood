#!/usr/bin/env bash
set -euo pipefail

if [ -z "${S3_BUCKET:-}" ]; then
  echo "S3_BUCKET nao definido"
  exit 1
fi

if [ -z "${AWS_REGION:-}" ]; then
  export AWS_REGION="us-east-1"
fi

if [ -z "${DATASET_ZIP:-}" ]; then
  echo "DATASET_ZIP nao definido"
  exit 1
fi

if [ -z "${VECTOR_BUCKET_NAME:-}" ]; then
  echo "VECTOR_BUCKET_NAME nao definido"
  exit 1
fi

if [ -z "${VECTOR_INDEX_NAME:-}" ]; then
  echo "VECTOR_INDEX_NAME nao definido"
  exit 1
fi

if [ -z "${IMAGES_DIR:-}" ]; then
  echo "IMAGES_DIR nao definido"
  exit 1
fi

python3 scripts/upload_images_s3.py \
  --images-dir "${IMAGES_DIR}" \
  --bucket "${S3_BUCKET}" \
  --region "${AWS_REGION}" \
  --images-prefix images \
  --metadata-prefix metadata \
  --workers 8

python3 scripts/ingest_vectors_s3.py \
  --zip-path "${DATASET_ZIP}" \
  --bucket "${S3_BUCKET}" \
  --region "${AWS_REGION}" \
  --max-rows 1000 \
  --batch-size 32 \
  --workers 4 \
  --vectors-prefix vectors \
  --metadata-prefix metadata \
  --vector-bucket-name "${VECTOR_BUCKET_NAME}" \
  --vector-index-name "${VECTOR_INDEX_NAME}"

