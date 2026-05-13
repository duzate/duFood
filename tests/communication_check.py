"""Communication tests for the duFood application.

Tests the connectivity between:
1. Client -> API (local or remote)
2. API -> AWS Bedrock (Retrieve + Generate)
3. API -> AWS S3 (Metadata + Images)
"""

import sys

import httpx


def check_communication(base_url):
    print(f"--- Starting Communication Tests for: {base_url} ---")

    # 1. Check if API is alive
    print("\n[Step 1] Checking API availability...")
    try:
        resp = httpx.get(f"{base_url}/docs")
        if resp.status_code == 200:
            print("[✅] API is up and running (FastAPI docs accessible)")
        else:
            print(f"[❌] API returned HTTP {resp.status_code}")
    except Exception as e:
        print(f"[❌] Failed to connect to API: {e}")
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
                print(f"[✅] Successfully retrieved {len(results)} recipes from vector store.")
            else:
                print("[⚠️] /retrieve returned 0 results. Vector store might be empty or query is too generic.")
        else:
            print(f"[❌] /retrieve failed with status {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[❌] Error calling /retrieve: {e}")

    # 3. Test Search (Full RAG flow: Retrieve + Generate)
    print("\n[Step 3] Testing /search (API -> AWS Bedrock LLM)...")
    try:
        payload = {"query": "Como fritar um ovo?", "top_k": 1}
        resp = httpx.post(f"{base_url}/search", json=payload, timeout=60.0)
        if resp.status_code == 200:
            data = resp.json()
            answer = data.get("answer", "")
            if answer:
                print("[✅] Successfully generated a response from LLM.")
                print(f"LLM Answer snippet: {answer[:100]}...")
            else:
                print("[⚠️] /search returned an empty answer.")
        else:
            print(f"[❌] /search failed with status {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[❌] Error calling /search: {e}")

    # 4. Test Search Stream (SSE connectivity)
    print("\n[Step 4] Testing /search/stream (SSE pipeline)...")
    try:
        payload = {"query": "Peixe grelhado", "top_k": 1}
        with httpx.stream("POST", f"{base_url}/search/stream", json=payload, timeout=60.0) as r:
            if r.status_code == 200:
                print("[✅] SSE Stream opened successfully.")
                tokens_count = 0
                for line in r.iter_lines():
                    if line.startswith("data: "):
                        data_val = line[6:].strip()
                        if data_val != "[DONE]":
                            tokens_count += 1
                        if tokens_count >= 5: # Just check if we get a few tokens
                            break
                if tokens_count > 0:
                    print("[✅] Received tokens from SSE stream.")
                else:
                    print("[⚠️] Stream opened but no tokens were received.")
            else:
                print(f"[❌] /search/stream failed with status {r.status_code}")
    except Exception as e:
        print(f"[❌] Error testing SSE stream: {e}")

    print("\n--- Communication tests complete ---")

if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    check_communication(url)
