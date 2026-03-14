#!/usr/bin/env bash
set -euo pipefail

if [ -z "${S3_BUCKET:-}" ]; then
  echo "S3_BUCKET nao definido"
  exit 1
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

if [ -z "${AWS_REGION:-}" ]; then
  echo "AWS_REGION nao definido"
  exit 1
fi

if [ -z "${BEDROCK_MODEL_ID:-}" ]; then
  echo "BEDROCK_MODEL_ID nao definido"
  exit 1
fi

if [ -z "${OUTPUT_DIMENSION:-}" ]; then
  echo "OUTPUT_DIMENSION nao definido"
  exit 1
fi

if [ -z "${MAX_ROWS:-}" ]; then
  echo "MAX_ROWS nao definido"
  exit 1
fi

if [ -z "${BATCH_SIZE:-}" ]; then
  echo "BATCH_SIZE nao definido"
  exit 1
fi

if [ -z "${INGEST_WORKERS:-}" ]; then
  echo "INGEST_WORKERS nao definido"
  exit 1
fi

if [ -z "${IMAGES_WORKERS:-}" ]; then
  echo "IMAGES_WORKERS nao definido"
  exit 1
fi

if [ -z "${VECTORS_PREFIX:-}" ]; then
  echo "VECTORS_PREFIX nao definido"
  exit 1
fi

if [ -z "${METADATA_PREFIX:-}" ]; then
  echo "METADATA_PREFIX nao definido"
  exit 1
fi

if [ -z "${CHECKPOINT_KEY:-}" ]; then
  echo "CHECKPOINT_KEY nao definido"
  exit 1
fi

if [ -z "${IMAGES_PREFIX:-}" ]; then
  echo "IMAGES_PREFIX nao definido"
  exit 1
fi

python3 scripts/upload_images_s3.py \
  --images-dir "${IMAGES_DIR}" \
  --bucket "${S3_BUCKET}" \
  --region "${AWS_REGION}" \
  --images-prefix "${IMAGES_PREFIX}" \
  --metadata-prefix "${METADATA_PREFIX}" \
  --workers "${IMAGES_WORKERS}"

python3 scripts/ingest_vectors_s3.py \
  --zip-path "${DATASET_ZIP}" \
  --bucket "${S3_BUCKET}" \
  --region "${AWS_REGION}" \
  --max-rows "${MAX_ROWS}" \
  --batch-size "${BATCH_SIZE}" \
  --workers "${INGEST_WORKERS}" \
  --vectors-prefix "${VECTORS_PREFIX}" \
  --metadata-prefix "${METADATA_PREFIX}" \
  --output-dimension "${OUTPUT_DIMENSION}" \
  --bedrock-model-id "${BEDROCK_MODEL_ID}" \
  --checkpoint-key "${CHECKPOINT_KEY}" \
  --vector-bucket-name "${VECTOR_BUCKET_NAME}" \
  --vector-index-name "${VECTOR_INDEX_NAME}"

