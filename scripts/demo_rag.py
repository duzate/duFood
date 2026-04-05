"""
Script central para testar todas as etapas do pipeline RAG do duFood.
Não reescreve lógica: importa e integra configurações, embeddings, busca vetorial e LLM.
"""

import sys
from pathlib import Path

# 1. SETUP: Garante que o diretório raiz está no PYTHONPATH para importar 'api'
ROOT_DIR = Path(__file__).resolve().parents[1]  # raiz do projeto (um nível acima de scripts/)
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.config import Settings  # noqa: E402
from api.rag_pipeline import generate_answer_stream, search  # noqa: E402


def test_rag_pipeline(query: str):
    """
    Executa o ciclo completo RAG:
    STAGE 1: RETRIEVAL (Busca Semântica)
        - Embedding da query (Conversão texto -> vetor)
        - Vector Search (Busca no S3 Vectors via KNN)
    STAGE 2: GENERATION (Geração Aumentada)
        - Augmentation (Injeção de contexto no prompt)
        - Completion (Chamada ao Claude para resposta final)
    """

    # 1. ETAPA DE CONFIGURAÇÃO (Carregar .env e boto3)
    try:
        settings = Settings()
    except Exception as e:
        print(f"\n❌ ERRO DE CONFIGURAÇÃO: {e}")
        print("Dica: Verifique se o arquivo .env existe e se as credenciais AWS estão ativas.")
        return

    print(f"\n🔍 INICIANDO TESTE RAG PARA: '{query}'")
    print("-" * 50)

    # 2. ETAPA DE RETRIEVAL (RECUPERAÇÃO)
    # Importa a lógica consolidada em api/rag_pipeline.py
    print("🚀 ETAPA 1: RETRIEVAL (Busca Semântica no S3 Vectors)")
    try:
        # A função search() já cuida do embedding e da busca vetorial
        results = search(query, top_k=3, settings=settings)

        if not results:
            print("   ⚠️  Nenhum contexto relevante encontrado no banco vetorial.")
        else:
            for idx, item in enumerate(results, 1):
                print(f"   [{idx}] Recetia: {item['title']} | Similaridade: {item['similarity']:.2%}")
    except Exception as e:
        print(f"   ❌ ERRO NO RETRIEVAL: {e}")
        return

    # 3. ETAPA DE GENERATION (GERAÇÃO)
    # Usa o contexto recuperado para questionar a LLM
    print("\n📝 ETAPA 2: GENERATION (Geração via Claude no Bedrock)")
    try:
        # A função generate_answer_stream() retorna um gerador de tokens
        stream = generate_answer_stream(query, results, settings)

        print("-" * 50)
        print("🤖 RESPOSTA (STREAMING):\n")
        for chunk in stream:
            print(chunk, end="", flush=True)
        print("\n" + "-" * 50)

    except Exception as e:
        print(f"   ❌ ERRO NA GENERATION: {e}")

if __name__ == "__main__":
    # Pega query como argumento ou usa padrão
    input_query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Receita de bolo de milho fofinho"
    test_rag_pipeline(input_query)
