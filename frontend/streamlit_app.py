"""Frontend Streamlit para o Assistente de Receitas RAG.

CONCEITO: O frontend é a camada de apresentação — ele NÃO acessa serviços AWS
diretamente. Toda lógica de busca e geração de resposta passa pela API FastAPI.
Isso garante separação de responsabilidades (frontend vs backend).

Fluxo:
1. Usuário digita query → frontend chama POST /search/stream (SSE)
2. API retorna resultados vetoriais + tokens da LLM em streaming
3. Frontend renderiza resultados e resposta progressivamente
"""
from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Iterator

import boto3
import httpx
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

API_SEARCH_URL = os.getenv("API_SEARCH_URL")
if not API_SEARCH_URL:
    raise ValueError("Variavel obrigatoria ausente: API_SEARCH_URL")
TOP_K_DEFAULT = os.getenv("TOP_K_DEFAULT")
if not TOP_K_DEFAULT:
    raise ValueError("Variavel obrigatoria ausente: TOP_K_DEFAULT")
TOP_K_DEFAULT = int(TOP_K_DEFAULT)


def _stream_url_from_search_url(search_url: str) -> str:
    """Deriva a URL do endpoint /search/stream a partir da URL de search."""
    base = search_url.rstrip("/")
    if base.endswith("/search"):
        return f"{base}/stream"
    return f"{base}/search/stream"


def _retrieve_url_from_search_url(search_url: str) -> str:
    """Deriva a URL do endpoint /retrieve a partir da URL de search."""
    base = search_url.rstrip("/")
    if base.endswith("/search"):
        return f"{base[:-7]}/retrieve"
    return f"{base}/retrieve"


def _split_ingredients(raw: str) -> list[str]:
    """Quebra a string de ingredientes em tokens individuais.

    O dataset Kaggle armazena ingredientes como listas Python em string:
    "['salt', 'pepper', 'chicken thighs']"
    Esta função limpa colchetes, aspas e espaços extras.
    """
    if not raw:
        return []
    # Remove colchetes de lista Python: [ ]
    cleaned = raw.strip().strip("[]")
    # Separa por vírgula, ponto-e-vírgula ou quebra de linha
    tokens = re.split(r"[,;\n]+", cleaned)
    # Limpa aspas simples/duplas e espaços extras de cada token
    result = []
    for token in tokens:
        t = token.strip().strip("'\"").strip()
        if t:
            # Capitaliza primeira letra para apresentação uniforme
            result.append(t[0].upper() + t[1:] if len(t) > 1 else t.upper())
    return result[:18]


def _render_ingredients(raw: str) -> None:
    """Renderiza ingredientes em grid de mini-cards com ícones."""
    tokens = _split_ingredients(raw)
    if not tokens:
        st.write(raw or "-")
        return
    count = len(tokens)
    cards = "".join(
        f"<div class='ing-card'>"
        f"<span class='ing-dot'></span>"
        f"<span class='ing-text'>{html.escape(token)}</span>"
        f"</div>"
        for token in tokens
    )
    st.markdown(
        f"<div class='ing-header'>"
        f"<span class='ing-count'>{count} ingrediente{'s' if count != 1 else ''}</span>"
        f"</div>"
        f"<div class='ing-grid'>{cards}</div>",
        unsafe_allow_html=True,
    )


def _split_instructions(raw: str) -> list[str]:
    """Quebra texto de instruções em etapas individuais.

    O dataset armazena todas as instruções como um bloco de texto corrido.
    Separamos por ponto final seguido de espaço + maiúscula, ou por quebra de linha.
    """
    if not raw:
        return []
    # Primeiro tenta separar por quebras de linha
    lines = [line.strip() for line in raw.strip().split("\n") if line.strip()]
    if len(lines) > 1:
        return lines
    # Se veio tudo em uma linha, separa por ". " seguido de maiúscula
    steps = re.split(r'\.\s+(?=[A-Z])', raw.strip())
    result = []
    for s in steps:
        s = s.strip().rstrip(".")
        if s:
            result.append(s + ".")
    return result if len(result) > 1 else [raw.strip()]


def _render_instructions(raw: str) -> None:
    """Renderiza instruções como etapas numeradas com visual de timeline."""
    steps = _split_instructions(raw)
    if not steps:
        st.write(raw or "-")
        return
    count = len(steps)
    if count == 1:
        st.markdown(
            f"<div class='instructions-text'>{html.escape(steps[0])}</div>",
            unsafe_allow_html=True,
        )
        return
    cards = "".join(
        f"<div class='step-card'>"
        f"<span class='step-num'>{i}</span>"
        f"<span class='step-text'>{html.escape(step)}</span>"
        f"</div>"
        for i, step in enumerate(steps, start=1)
    )
    st.markdown(
        f"<div class='step-header'>"
        f"<span class='step-badge'>{count} etapas</span>"
        f"</div>"
        f"<div class='step-list'>{cards}</div>",
        unsafe_allow_html=True,
    )


@st.cache_resource
def _s3_client():
    """Cliente S3 cacheado — usado apenas para gerar URLs pre-assinadas de imagens."""
    return boto3.client("s3", region_name=os.getenv("AWS_REGION"))


def _to_http_image_url(image_url: str) -> str:
    """Converte URL s3:// em URL HTTP pre-assinada para exibir imagens no browser.

    CONCEITO: URLs s3:// não são acessíveis pelo browser diretamente.
    Usamos generate_presigned_url para criar uma URL temporária (1h) que
    permite acesso público sem expor credenciais.
    """
    if not image_url:
        return ""
    if not image_url.startswith("s3://"):
        return image_url
    bucket_and_key = image_url[5:]
    if "/" not in bucket_and_key:
        return ""
    bucket, key = bucket_and_key.split("/", 1)
    try:
        return _s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=3600,
        )
    except (ClientError, BotoCoreError):
        return ""


def _similarity_bar(similarity: float) -> str:
    """Gera uma barra de progresso visual para o score de similaridade."""
    pct = max(0, min(100, int(similarity * 100)))
    if pct >= 70:
        color = "#10b981"  # verde
    elif pct >= 40:
        color = "#f59e0b"  # amarelo
    else:
        color = "#ef4444"  # vermelho
    return (
        f"<div class='sim-bar-wrap'>"
        f"<div class='sim-bar-bg'>"
        f"<div class='sim-bar-fill' style='width:{pct}%; background:{color};'></div>"
        f"</div>"
        f"<span class='sim-bar-label'>{similarity:.0%}</span>"
        f"</div>"
    )


# ── Layout & Estilo ──────────────────────────────────────────────────────────

st.set_page_config(
    page_title="duFood — AI Recipe Assistant",
    page_icon="🍳",
    layout="centered",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    /* ── Reset & Global ───────────────────────────────── */
    *, *::before, *::after { box-sizing: border-box; }
    html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

    .stApp {
        background: linear-gradient(160deg, #0a0f1a 0%, #0f172a 40%, #111827 100%);
    }

    /* ── Hero Header ──────────────────────────────────── */
    .hero {
        text-align: center;
        padding: 2rem 0 0.5rem 0;
    }
    .hero-icon {
        font-size: 3rem;
        margin-bottom: 0.5rem;
        display: block;
        animation: float 3s ease-in-out infinite;
    }
    @keyframes float {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-6px); }
    }
    .hero-title {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(135deg, #60a5fa 0%, #a78bfa 50%, #f472b6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .hero-subtitle {
        color: #64748b;
        font-size: 0.95rem;
        margin-top: 0.4rem;
        font-weight: 400;
    }

    /* ── Tech Stack Badges ────────────────────────────── */
    .tech-badges {
        display: flex;
        justify-content: center;
        gap: 0.5rem;
        flex-wrap: wrap;
        margin: 1rem 0 1.5rem 0;
    }
    .tech-badge {
        background: rgba(30, 41, 59, 0.7);
        border: 1px solid #334155;
        color: #94a3b8;
        font-size: 0.72rem;
        font-weight: 500;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        letter-spacing: 0.02em;
        transition: all 0.2s ease;
    }
    .tech-badge:hover {
        border-color: #60a5fa;
        color: #e2e8f0;
        background: rgba(96, 165, 250, 0.08);
    }

    /* ── Divider ──────────────────────────────────────── */
    .grad-divider {
        height: 1px;
        background: linear-gradient(90deg, transparent, #334155 30%, #60a5fa 50%, #334155 70%, transparent);
        margin: 0.5rem 0 1.5rem 0;
        border: none;
    }

    /* ── Section Titles ───────────────────────────────── */
    .section-title {
        font-size: 1rem;
        font-weight: 600;
        color: #e2e8f0;
        margin-bottom: 0.75rem;
        display: flex;
        align-items: center;
        gap: 0.4rem;
    }
    .section-title .icon { font-size: 1.1rem; }

    /* ── Similarity Bar ───────────────────────────────── */
    .sim-bar-wrap {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin: 0.2rem 0 0.5rem 0;
    }
    .sim-bar-bg {
        flex: 1;
        height: 6px;
        background: #1e293b;
        border-radius: 999px;
        overflow: hidden;
    }
    .sim-bar-fill {
        height: 100%;
        border-radius: 999px;
        transition: width 0.6s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .sim-bar-label {
        font-size: 0.78rem;
        font-weight: 600;
        color: #94a3b8;
        min-width: 3rem;
        text-align: right;
    }

    /* ── Recipe Card ──────────────────────────────────── */
    .recipe-meta {
        color: #64748b;
        font-size: 0.82rem;
        margin-bottom: 0.25rem;
        font-weight: 500;
    }
    /* ── Ingredients Grid ─────────────────────────────── */
    .ing-header {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin-bottom: 0.5rem;
    }
    .ing-count {
        background: linear-gradient(135deg, #a78bfa22 0%, #60a5fa22 100%);
        border: 1px solid #a78bfa44;
        color: #a78bfa;
        font-size: 0.7rem;
        font-weight: 600;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        letter-spacing: 0.03em;
        text-transform: uppercase;
    }
    .ing-grid {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        margin-bottom: 0.75rem;
    }
    .ing-card {
        display: flex;
        align-items: flex-start;
        gap: 0.5rem;
        background: rgba(15, 23, 42, 0.6);
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 0.4rem 0.7rem;
        transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1);
        cursor: default;
    }
    .ing-card:hover {
        border-color: #a78bfa;
        background: rgba(167, 139, 250, 0.06);
        box-shadow: 0 2px 8px rgba(167, 139, 250, 0.1);
    }
    .ing-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: linear-gradient(135deg, #a78bfa, #60a5fa);
        flex-shrink: 0;
        margin-top: 0.45rem;
    }
    .ing-card:hover .ing-dot {
        box-shadow: 0 0 6px #a78bfa88;
    }
    .ing-text {
        color: #cbd5e1;
        font-size: 0.82rem;
        font-weight: 450;
        line-height: 1.45;
    }
    .ing-card:hover .ing-text {
        color: #e2e8f0;
    }

    /* ── Instructions Steps ───────────────────────────── */
    .step-header {
        display: flex;
        align-items: center;
        margin-bottom: 0.5rem;
    }
    .step-badge {
        background: linear-gradient(135deg, #10b98122 0%, #60a5fa22 100%);
        border: 1px solid #10b98144;
        color: #10b981;
        font-size: 0.7rem;
        font-weight: 600;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        letter-spacing: 0.03em;
        text-transform: uppercase;
    }
    .step-list {
        display: flex;
        flex-direction: column;
        gap: 0.3rem;
        margin-bottom: 0.5rem;
    }
    .step-card {
        display: flex;
        align-items: flex-start;
        gap: 0.6rem;
        background: rgba(15, 23, 42, 0.45);
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 0.5rem 0.7rem;
        transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .step-card:hover {
        border-color: #10b981;
        background: rgba(16, 185, 129, 0.04);
    }
    .step-num {
        flex-shrink: 0;
        width: 22px;
        height: 22px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 0.7rem;
        font-weight: 700;
        color: #10b981;
        background: rgba(16, 185, 129, 0.12);
        border: 1px solid #10b98133;
        border-radius: 50%;
    }
    .step-text {
        color: #cbd5e1;
        font-size: 0.82rem;
        line-height: 1.5;
    }
    .step-card:hover .step-text {
        color: #e2e8f0;
    }
    .image-card {
        border-radius: 14px;
        overflow: hidden;
        border: 1px solid #1e293b;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
    }
    .image-card:hover {
        transform: scale(1.02);
        box-shadow: 0 8px 30px rgba(96, 165, 250, 0.15);
    }
    .image-card img {
        display: block;
        width: 100%;
        height: auto;
        object-fit: cover;
    }
    .recipe-block {
        background: rgba(15, 23, 42, 0.5);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        border: 1px solid #1e293b;
        border-radius: 14px;
        padding: 1rem;
    }
    .recipe-block h4 {
        font-size: 0.85rem;
        font-weight: 600;
        color: #94a3b8;
        margin: 0 0 0.3rem 0;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    .instructions-text {
        color: #cbd5e1;
        font-size: 0.88rem;
        line-height: 1.6;
    }

    /* ── Footer ───────────────────────────────────────── */
    .footer {
        text-align: center;
        margin-top: 3rem;
        padding: 1.5rem 0 1rem 0;
        border-top: 1px solid #1e293b;
    }
    .footer-text {
        color: #475569;
        font-size: 0.78rem;
        font-weight: 400;
    }
    .footer-tech {
        color: #64748b;
        font-size: 0.72rem;
        margin-top: 0.3rem;
    }

    /* ── Streamlit overrides ──────────────────────────── */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 0.5rem 1rem;
        font-weight: 500;
    }
    [data-testid="stForm"] {
        background: rgba(15, 23, 42, 0.4);
        border: 1px solid #1e293b;
        border-radius: 14px;
        padding: 1rem 1.25rem;
    }
    .stNumberInput label, .stTextInput label {
        font-weight: 500 !important;
        color: #94a3b8 !important;
        font-size: 0.88rem !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Hero ─────────────────────────────────────────────────────────────────────

st.markdown(
    """
    <div class="hero">
        <span class="hero-icon">🍳</span>
        <h1 class="hero-title">duFood</h1>
        <p class="hero-subtitle">Assistente de receitas com IA — busca semântica e geração via LLM</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="tech-badges">
        <span class="tech-badge">🔷 FastAPI</span>
        <span class="tech-badge">🧠 Amazon Bedrock</span>
        <span class="tech-badge">📦 S3 Vectors</span>
        <span class="tech-badge">🐍 Python</span>
        <span class="tech-badge">🎯 RAG Pipeline</span>
        <span class="tech-badge">📡 SSE Streaming</span>
    </div>
    <div class="grad-divider"></div>
    """,
    unsafe_allow_html=True,
)

# ── Search Form ──────────────────────────────────────────────────────────────

with st.form("recipe-search-form"):
    query = st.text_input(
        "🔎  O que você quer cozinhar?",
        placeholder="Ex: frango com arroz e legumes",
    )
    col1, col2 = st.columns([3, 1])
    with col2:
        top_k = st.number_input("Top K", min_value=1, max_value=10, value=TOP_K_DEFAULT, step=1)
    with col1:
        submitted = st.form_submit_button("🚀  Buscar receitas", use_container_width=True)

# ── Results ──────────────────────────────────────────────────────────────────

if submitted and query.strip():
    retrieve_url = _retrieve_url_from_search_url(API_SEARCH_URL)
    state: dict = {"results": [], "request_error": "", "llm_error": ""}

    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(retrieve_url, json={"query": query, "top_k": int(top_k)})
        if response.status_code != 200:
            state["request_error"] = response.text
        else:
            state["results"] = response.json().get("results", [])
    except httpx.HTTPError as exc:
        state["request_error"] = f"Falha ao conectar na API: {exc}"

    # CONCEITO: Streaming da resposta da LLM via SSE (/search/stream).
    def token_stream() -> Iterator[str]:
        if state["request_error"] or not state["results"]:
            return
        stream_url = _stream_url_from_search_url(API_SEARCH_URL)
        try:
            with httpx.Client(timeout=120.0) as client:
                with client.stream(
                    "POST", stream_url, json={"query": query, "top_k": int(top_k)}
                ) as resp:
                    if resp.status_code != 200:
                        state["llm_error"] = "Erro no streaming da LLM"
                        return
                    current_event = ""
                    for line in resp.iter_lines():
                        if line.startswith("event: "):
                            current_event = line[7:].strip()
                        elif line.startswith("data: "):
                            data = line[6:]
                            if current_event == "token":
                                yield json.loads(data)
                            elif current_event == "done":
                                return
        except httpx.HTTPError as exc:
            state["llm_error"] = f"Erro no streaming: {exc}"

    llm_tab, vector_tab = st.tabs(["🧠  Resposta da LLM", "🔍  Busca vetorial"])

    with llm_tab:
        st.markdown(
            '<div class="section-title"><span class="icon">💬</span> Resposta gerada pela LLM</div>',
            unsafe_allow_html=True,
        )
        full_answer = st.write_stream(token_stream)
        if not full_answer and not state["request_error"]:
            st.info("Sem resposta textual da LLM para esta consulta.")

    results = state["results"]
    if state["request_error"]:
        st.error(state["request_error"])
    if state["llm_error"]:
        st.error(state["llm_error"])

    with vector_tab:
        st.markdown(
            '<div class="section-title"><span class="icon">📊</span> Receitas encontradas por similaridade</div>',
            unsafe_allow_html=True,
        )
        if not results:
            st.info("Nenhuma receita encontrada.")

        for idx, item in enumerate(results, start=1):
            title = item.get("title") or "Receita sem titulo"
            ingredients = item.get("ingredients") or "Ingredientes indisponiveis."
            instructions = item.get("instructions") or "Modo de preparo indisponivel."
            similarity = float(item.get("similarity", 0.0))

            container_label = f"{'🥇' if idx == 1 else '🥈' if idx == 2 else '🥉' if idx == 3 else '📄'}  {idx}. {title}"
            scope = st.expander(container_label, expanded=(idx == 1))

            with scope:
                st.markdown(_similarity_bar(similarity), unsafe_allow_html=True)

                image_url = item.get("image_s3_url", "")
                http_image_url = _to_http_image_url(image_url) if image_url else ""
                left, right = st.columns([1, 1.4], vertical_alignment="top")

                with left:
                    if http_image_url:
                        st.markdown(
                            f"<div class='image-card'><img src='{html.escape(http_image_url)}' alt='{html.escape(title)}'></div>",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.info("📷 Imagem indisponível")

                with right:
                    st.markdown("<div class='recipe-block'>", unsafe_allow_html=True)
                    st.markdown("<h4>🥘 Ingredientes</h4>", unsafe_allow_html=True)
                    _render_ingredients(ingredients)
                    st.markdown("<h4>📝 Modo de preparo</h4>", unsafe_allow_html=True)
                    _render_instructions(instructions)
                    st.markdown("</div>", unsafe_allow_html=True)

# ── Footer ───────────────────────────────────────────────────────────────────

st.markdown(
    """
    <div class="footer">
        <div class="footer-text">
            duFood — Projeto de estudo em RAG, busca vetorial e LLMs na AWS
        </div>
        <div class="footer-tech">
            FastAPI · Streamlit · Amazon Bedrock · S3 Vectors · Python
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
