from __future__ import annotations

import json
import os
import sys

import boto3
from botocore.exceptions import ClientError


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Variavel obrigatoria ausente: {name}")
    return value


def main() -> int:
    region = _required_env("AWS_REGION")
    model_id = _required_env("BEDROCK_MODEL_ID")
    query = _required_env("BEDROCK_TEST_QUERY")
    output_dimension = int(_required_env("OUTPUT_DIMENSION"))

    print(f"region={region}")
    print(f"model_id={model_id}")
    print("bearer_token_set=" + ("yes" if bool(os.getenv("AWS_BEARER_TOKEN_BEDROCK")) else "no"))

    client = boto3.client("bedrock-runtime", region_name=region)
    if model_id.startswith("amazon.titan-embed-text"):
        body = {"inputText": query, "dimensions": output_dimension}
    else:
        body = {
            "input_type": "search_query",
            "texts": [query],
            "output_dimension": output_dimension,
            "embedding_types": ["float"],
        }

    try:
        response = client.invoke_model(
            modelId=model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(body).encode("utf-8"),
        )
        payload = json.loads(response["body"].read())
        if isinstance(payload.get("embedding"), list):
            dim = len(payload["embedding"])
        else:
            embeddings = payload.get("embeddings", {})
            if isinstance(embeddings, dict) and embeddings.get("float"):
                dim = len(embeddings["float"][0])
            else:
                dim = len(embeddings[0])
        print(f"invoke_status=ok dim={dim}")
        return 0
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        message = exc.response.get("Error", {}).get("Message", "")
        print(f"invoke_status=error code={code}")
        print(f"invoke_message={message}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
