"""Pipeline RAG (Retrieval-Augmented Generation) para busca de receitas.

CONCEITO (RAG):
    RAG é um padrão de arquitetura que combina duas etapas:
    1. Retrieval — buscar documentos relevantes em um banco vetorial
    2. Generation — usar os documentos como contexto para a LLM gerar respostas

    Vantagem: a LLM responde com base em dados reais (receitas), reduzindo
    alucinações e permitindo respostas fundamentadas.

Fluxo deste módulo:
    query → embedding Cohere Embed v4 (Bedrock) → busca vetorial (S3 Vectors) → top-k receitas
    → prompt com contexto → Claude Haiku 4.5 no Bedrock → resposta em português

CONCEITO (Client Caching):
    Os clientes boto3 são criados UMA VEZ por processo/container e reutilizados
    em todas as chamadas. Isso evita a sobrecarga de ~50-200ms de
    inicialização (resolução de credenciais, handshake TLS) a cada request.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Iterator, List

import boto3

from api.config import Settings
from api.embeddings import parse_query_embedding_vector

# ── Clientes boto3 cacheados por processo ─────────────────────────────────────
# CONCEITO: Em Lambda, o container é reutilizado entre invocações (warm start).
# Criar o cliente fora do handler/função garante que ele seja construído apenas
# uma vez na inicialização (cold start) e reaproveitado nas chamadas seguintes.

@lru_cache(maxsize=1)
def _bedrock_client(region: str):
    """Retorna cliente Bedrock cacheado por região."""
    return boto3.client("bedrock-runtime", region_name=region)


@lru_cache(maxsize=1)
def _s3vectors_client(region: str):
    """Retorna cliente S3 Vectors cacheado por região."""
    return boto3.client("s3vectors", region_name=region)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _distance_to_similarity(distance: float) -> float:
    """Converte distância vetorial em score de similaridade [0.0, 1.0].

    CONCEITO (Distância vs Similaridade):
        Bancos vetoriais geralmente retornam 'distância' (0 = idêntico).
        Para o usuário, é mais intuitivo pensar em 'similaridade' (1 = idêntico).
        Fórmula: similaridade = 1 - distância, com clamp em [0, 1].
    """
    return max(0.0, min(1.0, 1.0 - distance))


# ── Retrieval ─────────────────────────────────────────────────────────────────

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
    bedrock = _bedrock_client(settings.aws_region)
    s3vectors = _s3vectors_client(settings.aws_region)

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
    qvec = parse_query_embedding_vector(json.loads(response["body"].read()))
    requested_top_k = max(1, top_k)
    query_result = s3vectors.query_vectors(
        vectorBucketName=settings.vector_bucket_name,
        indexName=settings.vector_index_name,
        topK=requested_top_k,
        queryVector={"float32": qvec},
        returnDistance=True,
        returnMetadata=True,
    )
    output = []
    for item in query_result.get("vectors", []):
        md = item.get("metadata", {})
        key = item.get("key", "")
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


# ── Generation ────────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = (
    "Você é um assistente culinário especializado em receitas brasileiras. "
    "Responda em português, de forma objetiva e clara, usando APENAS as informações "
    "do contexto fornecido. Não invente ingredientes ou passos que não estejam no contexto."
)


def generate_answer(query: str, results: List[dict], settings: Settings) -> str:
    """Gera resposta da LLM usando o contexto das receitas recuperadas.

    CONCEITO: Esta é a etapa G (Generation) do RAG — o contexto recuperado
    é injetado no prompt para que a LLM responda de forma fundamentada.

    CONCEITO (System Prompt Claude v3+):
        O Claude 3+ define instrução global via chave 'system' separada das
        mensagens, garantindo que o assistente mantenha seu papel durante toda
        a conversa, sem confundir diretrizes com perguntas do usuário.
    """
    if not results:
        return "Não encontrei receitas relevantes para essa busca."

    bedrock = _bedrock_client(settings.aws_region)
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": settings.llm_max_tokens,
        "temperature": 0.2,
        "system": _SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": _build_user_message(query, results)}],
            }
        ],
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


def _build_user_message(query: str, results: List[dict]) -> str:
    """Constrói a mensagem do usuário com contexto das receitas recuperadas.

    CONCEITO (Prompt Engineering para RAG):
        O prompt segue o padrão:
        1. Query do usuário — a pergunta original
        2. Contexto — receitas recuperadas na etapa de Retrieval
        3. Instrução de resposta — direciona o formato da saída

        A instrução 'usando apenas o contexto' é crucial para evitar
        que a LLM alucine com informações não relacionadas.
    """
    context_lines = []
    for idx, item in enumerate(results, start=1):
        context_lines.append(
            f"{idx}. {item.get('title', '')}\n"
            f"Ingredientes: {item.get('ingredients', '')}\n"
            f"Instruções: {item.get('instructions', '')}\n"
        )
    context = "\n".join(context_lines)
    return (
        f"Pergunta do usuário: {query}\n\n"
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
        yield "Não encontrei receitas relevantes para essa busca."
        return

    bedrock = _bedrock_client(settings.aws_region)
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": settings.llm_max_tokens,
        "temperature": 0.2,
        "system": _SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": _build_user_message(query, results)}],
            }
        ],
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
        raw = json.loads(chunk.get("bytes", b"{}"))
        delta = raw.get("delta", {}).get("text", "")
        if delta:
            yield delta
