"""Communication tests for the duFood application.

Tests the connectivity between:
1. Client -> API (local or remote)
2. API -> AWS Bedrock (Retrieve + Generate)
3. API -> AWS S3 (Metadata + Images)
"""

import httpx
import json
import os
import sys

def test_communication(base_url):
    print(f"--- Starting Communication Tests for: {base_url} ---")
    
    # 1. Check if API is alive
    print("\n[Step 1] Checking API availability...")
    try:
        resp = httpx.get(f"{base_url}/docs")
        if resp.status_code == 200:
            print("[\u2705] API is up and running (FastAPI docs accessible)")
        else:
            print(f"[\u274c] API returned HTTP {resp.status_code}")
    except Exception as e:
        print(f"[\u274c] Failed to connect to API: {e}")
        return

    # 2. Test Retrieve endpoint (Vector search)
    print("\n[Step 2] Testing /retrieve (API -> AWS S3 Vectors + Bedrock Embeddings)...")
    try:
        payload = {"query": "bolo de chocolate", "top_k": 1}
        resp = httpx.post(f"{base_url}/retrieve", json=payload, timeout=20.0)
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("results", [])
            if results:
                print(f"[\u2705] Successfully retrieved {len(results)} recipes from vector store.")
            else:
                print("[\u26a0\ufe0f] /retrieve returned 0 results. Vector store might be empty or query is too generic.")
        else:
            print(f"[\u274c] /retrieve failed with status {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[\u274c] Error calling /retrieve: {e}")

    # 3. Test Search (Full RAG flow: Retrieve + Generate)
    print("\n[Step 3] Testing /search (API -> AWS Bedrock LLM)...")
    try:
        payload = {"query": "Como fritar um ovo?", "top_k": 1}
        resp = httpx.post(f"{base_url}/search", json=payload, timeout=60.0)
        if resp.status_code == 200:
            data = resp.json()
            answer = data.get("answer", "")
            if answer:
                print("[\u2705] Successfully generated a response from LLM.")
                print(f"LLM Answer snippet: {answer[:100]}...")
            else:
                print("[\u26a0\ufe0f] /search returned an empty answer.")
        else:
            print(f"[\u274c] /search failed with status {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[\u274c] Error calling /search: {e}")

    # 4. Test Search Stream (SSE connectivity)
    print("\n[Step 4] Testing /search/stream (SSE pipeline)...")
    try:
        payload = {"query": "Peixe grelhado", "top_k": 1}
        with httpx.stream("POST", f"{base_url}/search/stream", json=payload, timeout=60.0) as r:
            if r.status_code == 200:
                print("[\u2705] SSE Stream opened successfully.")
                tokens_count = 0
                for line in r.iter_lines():
                    if line.startswith("data: "):
                        data_val = line[6:].strip()
                        if data_val != "[DONE]":
                            tokens_count += 1
                        if tokens_count >= 5: # Just check if we get a few tokens
                            break
                if tokens_count > 0:
                    print(f"[\u2705] Received tokens from SSE stream.")
                else:
                    print("[\u26a0\ufe0f] Stream opened but no tokens were received.")
            else:
                print(f"[\u274c] /search/stream failed with status {r.status_code}")
    except Exception as e:
        print(f"[\u274c] Error testing SSE stream: {e}")

    print("\n--- Communication tests complete ---")

if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    test_communication(url)
