"""Simula chamada real ao backend deployado na AWS.

Fluxo:
1) Resolve API_SEARCH_URL (arg > env > descoberta no API Gateway)
2) Executa POST /retrieve
3) Executa POST /search/stream (SSE) e coleta tokens
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Iterable

import boto3
import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _normalize_search_url(url: str) -> str:
    base = url.strip().rstrip("/")
    return base if base.endswith("/search") else f"{base}/search"


def _stream_url(search_url: str) -> str:
    base = search_url.rstrip("/")
    return f"{base}/stream" if base.endswith("/search") else f"{base}/search/stream"


def _retrieve_url(search_url: str) -> str:
    base = search_url.rstrip("/")
    return f"{base[:-7]}/retrieve" if base.endswith("/search") else f"{base}/retrieve"


def _discover_gateway_endpoints(region: str, name_contains: str) -> list[str]:
    client = boto3.client("apigatewayv2", region_name=region)
    paginator = client.get_paginator("get_apis")
    endpoints: list[str] = []
    needle = name_contains.lower().strip()
    for page in paginator.paginate():
        for item in page.get("Items", []):
            name = (item.get("Name") or "").lower()
            endpoint = (item.get("ApiEndpoint") or "").strip().rstrip("/")
            if endpoint and (not needle or needle in name):
                endpoints.append(endpoint)
    return endpoints


def _iter_candidate_search_urls(
    explicit_search_url: str,
    explicit_gateway_url: str,
    env_search_url: str,
    env_gateway_url: str,
    region: str,
    api_name_contains: str,
) -> Iterable[str]:
    if explicit_search_url:
        yield _normalize_search_url(explicit_search_url)
        return

    if explicit_gateway_url:
        yield _normalize_search_url(explicit_gateway_url)

    if env_search_url and "localhost" not in env_search_url:
        yield _normalize_search_url(env_search_url)

    if env_gateway_url:
        yield _normalize_search_url(env_gateway_url)

    for endpoint in _discover_gateway_endpoints(region=region, name_contains=api_name_contains):
        yield _normalize_search_url(endpoint)


def _probe_retrieve(search_url: str, query: str, top_k: int) -> tuple[bool, str, list[dict]]:
    try:
        with httpx.Client(timeout=40.0) as client:
            response = client.post(_retrieve_url(search_url), json={"query": query, "top_k": top_k})
    except httpx.HTTPError as exc:
        return False, f"falha de rede: {exc}", []

    if response.status_code != 200:
        text = response.text[:300].replace("\n", " ")
        return False, f"status {response.status_code}: {text}", []

    data = response.json()
    results = data.get("results", [])
    count = len(results)
    return True, f"ok (results={count})", results


def _consume_stream(search_url: str, query: str, top_k: int) -> tuple[int, bool]:
    token_count = 0
    got_done = False
    with httpx.Client(timeout=120.0) as client:
        with client.stream("POST", _stream_url(search_url), json={"query": query, "top_k": top_k}) as resp:
            resp.raise_for_status()
            current_event = ""
            for line in resp.iter_lines():
                if line.startswith("event: "):
                    current_event = line[7:].strip()
                    continue
                if not line.startswith("data: "):
                    continue
                if current_event == "token":
                    token_count += 1
                    payload = line[6:]
                    if token_count <= 6:
                        print(f"TOKEN[{token_count}]: {json.loads(payload)}")
                elif current_event == "done":
                    got_done = True
                    break
    return token_count, got_done


def main() -> int:
    parser = argparse.ArgumentParser(description="Simula chamadas reais ao backend na AWS.")
    parser.add_argument("--query", default="frango com arroz", help="Texto da consulta para teste")
    parser.add_argument("--top-k", type=int, default=3, help="Top-k da busca vetorial")
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "us-east-1"), help="Regiao AWS")
    parser.add_argument("--api-name-contains", default="dufood", help="Filtro de nome da API no API Gateway")
    parser.add_argument("--api-search-url", default="", help="URL de /search (tem prioridade)")
    parser.add_argument("--api-gateway-url", default="", help="URL base do API Gateway")
    args = parser.parse_args()

    env_search_url = os.getenv("API_SEARCH_URL", "").strip()
    env_gateway_url = os.getenv("API_GATEWAY_URL", "").strip()

    tested: set[str] = set()
    for search_url in _iter_candidate_search_urls(
        explicit_search_url=args.api_search_url.strip(),
        explicit_gateway_url=args.api_gateway_url.strip(),
        env_search_url=env_search_url,
        env_gateway_url=env_gateway_url,
        region=args.region,
        api_name_contains=args.api_name_contains,
    ):
        if not search_url or search_url in tested:
            continue
        tested.add(search_url)
        print(f"\nTestando endpoint: {search_url}")
        ok, msg, results = _probe_retrieve(search_url=search_url, query=args.query, top_k=args.top_k)
        print(f"retrieve: {msg}")
        if not ok:
            continue
        if results:
            print("top 3:")
            for idx, item in enumerate(results[:3], start=1):
                title = item.get("title") or "-"
                similarity = item.get("similarity")
                similarity_str = f"{float(similarity):.4f}" if similarity is not None else "-"
                print(f"{idx}. title={title} | similarity={similarity_str}")
        else:
            print("top 3: sem resultados")
        try:
            token_count, got_done = _consume_stream(search_url=search_url, query=args.query, top_k=args.top_k)
        except httpx.HTTPError as exc:
            print(f"stream: falhou ({exc})")
            continue

        print(f"stream: ok (tokens={token_count}, done={got_done})")
        if token_count > 0 and got_done:
            print("\nSUCESSO: chamada real ao backend AWS concluida.")
            print(f"API_SEARCH_URL efetiva: {search_url}")
            return 0

    print("\nERRO: nao foi possivel validar nenhum endpoint AWS.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
