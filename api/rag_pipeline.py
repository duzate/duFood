"""Pipeline RAG (Retrieval-Augmented Generation) para busca de receitas.

CONCEITO (RAG):
    RAG é um padrão de arquitetura que combina duas etapas:
    1. Retrieval — buscar documentos relevantes em um banco vetorial
    2. Generation — usar os documentos como contexto para a LLM gerar respostas

    Vantagem: a LLM responde com base em dados reais (receitas), reduzindo
    alucinações e permitindo respostas fundamentadas.

Fluxo deste módulo:
    query → embedding (Bedrock) → busca vetorial (S3 Vectors) → top-k receitas
    → prompt com contexto → LLM (Bedrock) → resposta em português
"""
from __future__ import annotations

import json
from typing import Dict, Iterator, List

import boto3

from api.config import Settings




def _distance_to_similarity(distance: float) -> float:
    """Converte distância vetorial em score de similaridade [0.0, 1.0].

    CONCEITO (Distância vs Similaridade):
        Bancos vetoriais geralmente retornam 'distância' (0 = idêntico).
        Para o usuário, é mais intuitivo pensar em 'similaridade' (1 = idêntico).
        Fórmula: similaridade = 1 - distância, com clamp em [0, 1].
    """
    return max(0.0, min(1.0, 1.0 - distance))


def _extract_query_embedding(response: dict) -> List[float]:
    """Extrai o vetor de embedding da resposta do modelo Bedrock.

    CONCEITO (Formatos de Embedding):
        Cada modelo retorna embeddings em formato diferente:
        - Amazon Titan: {"embedding": [0.1, 0.2, ...]}
        - Cohere: {"embeddings": {"float": [[0.1, 0.2, ...]]}}
        Esta função abstrai essas diferenças.
    """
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
    """Etapa R (Retrieval) do RAG — busca receitas por similaridade semântica.

    CONCEITO (Busca Vetorial / KNN):
        1. A query do usuário é transformada em um vetor (embedding)
        2. O S3 Vectors busca os vetores mais próximos (KNN - K Nearest Neighbors)
        3. Os metadados das receitas correspondentes são carregados do S3
        4. Retorna as top-k receitas mais semelhantes à query

    Args:
        query: texto do usuário (ex: "frango com arroz")
        top_k: número de receitas a retornar
        settings: configurações do ambiente (região AWS, IDs de modelos, etc)
    """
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
    requested_top_k = max(1, top_k)
    # CONCEITO: Buscar 4x mais candidatos para compensar vetores sem metadado correspondente.
    candidate_top_k = min(requested_top_k * 4, 100)
    query_result = s3vectors.query_vectors(
        vectorBucketName=settings.vector_bucket_name,
        indexName=settings.vector_index_name,
        topK=candidate_top_k,
        queryVector={"float32": qvec},
        returnDistance=True,
        returnMetadata=False,
    )
    metadata_map = _load_metadata_map(s3, settings.s3_bucket)
    output = []
    for item in query_result.get("vectors", []):
        key = item.get("key", "")
        md = metadata_map.get(str(key))
        if not md:
            continue
        distance = float(item.get("distance", 1.0))
        similarity = _distance_to_similarity(distance)
        output.append(
            {
                "title": md.get("title", "") or f"Receita #{key}",
                "ingredients": md.get("ingredients", ""),
                "instructions": md.get("instructions", ""),
                "image_s3_url": md.get("image_s3_url", ""),
                "similarity": similarity,
            }
        )
        if len(output) >= requested_top_k:
            break
    return output


def generate_answer(query: str, results: List[dict], settings: Settings) -> str:
    """Gera resposta da LLM usando o contexto das receitas recuperadas.

    CONCEITO: Esta é a etapa G (Generation) do RAG — o contexto recuperado
    é injetado no prompt para que a LLM responda de forma fundamentada.
    """
    if not results:
        return "Nao encontrei receitas relevantes para essa busca."

    prompt = _build_prompt(query, results)

    bedrock = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    if settings.llm_model_id.startswith("amazon.nova"):
        body = {
            "messages": [{"role": "user", "content": [{"text": prompt}]}],
            "inferenceConfig": {"max_new_tokens": settings.llm_max_tokens, "temperature": 0.2},
        }
    else:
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
    if settings.llm_model_id.startswith("amazon.nova"):
        content = payload.get("output", {}).get("message", {}).get("content", [])
        if not content:
            return ""
        return str(content[0].get("text", "")).strip()

    content = payload.get("content", [])
    if not content:
        return ""
    return str(content[0].get("text", "")).strip()


def _build_prompt(query: str, results: List[dict]) -> str:
    """Constrói o prompt RAG com contexto das receitas recuperadas.

    CONCEITO (Prompt Engineering para RAG):
        O prompt segue o padrão:
        1. System instruction — define o papel do assistente
        2. Query do usuário — a pergunta original
        3. Contexto — receitas recuperadas na etapa de Retrieval
        4. Instrução de resposta — direciona o formato da saída

        A instrução 'usando apenas o contexto' é crucial para evitar
        que a LLM alucine com informações não relacionadas.
    """
    context_lines = []
    for idx, item in enumerate(results, start=1):
        context_lines.append(
            f"{idx}. {item.get('title','')}\n"
            f"Ingredientes: {item.get('ingredients','')}\n"
            f"Instrucoes: {item.get('instructions','')}\n"
        )
    context = "\n".join(context_lines)
    return (
        "Voce e um assistente culinario. Responda em portugues, de forma objetiva, usando apenas o contexto.\n"
        f"Pergunta do usuario: {query}\n\n"
        f"Contexto de receitas:\n{context}\n"
        "Resposta:"
    )


def generate_answer_stream(query: str, results: List[dict], settings: Settings) -> Iterator[str]:
    """Gera resposta da LLM em streaming (token por token).

    CONCEITO (Streaming de LLM):
        Em vez de esperar a resposta completa, a LLM envia tokens
        conforme são gerados. Isso melhora a experiência do usuário,
        que vê a resposta sendo construída em tempo real.

        Usamos invoke_model_with_response_stream do Bedrock, que retorna
        um iterável de eventos com chunks de texto.
    """
    if not results:
        yield "Nao encontrei receitas relevantes para essa busca."
        return

    prompt = _build_prompt(query, results)
    bedrock = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    if settings.llm_model_id.startswith("amazon.nova"):
        body = {
            "messages": [{"role": "user", "content": [{"text": prompt}]}],
            "inferenceConfig": {"max_new_tokens": settings.llm_max_tokens, "temperature": 0.2},
        }
    else:
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": settings.llm_max_tokens,
            "temperature": 0.2,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
        }

    response = bedrock.invoke_model_with_response_stream(
        modelId=settings.llm_model_id,
        accept="application/json",
        contentType="application/json",
        body=json.dumps(body).encode("utf-8"),
    )
    for event in response.get("body", []):
        chunk = event.get("chunk")
        if not chunk:
            continue
        payload = json.loads(chunk.get("bytes", b"{}"))
        if settings.llm_model_id.startswith("amazon.nova"):
            delta = payload.get("contentBlockDelta", {}).get("delta", {}).get("text", "")
            if delta:
                yield delta
            continue
        delta = payload.get("delta", {}).get("text", "")
        if delta:
            yield delta

