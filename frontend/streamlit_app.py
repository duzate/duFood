"""Frontend Streamlit para o Assistente de Receitas RAG.

Fluxo:
1. Usuário digita query → frontend chama POST /search/stream (SSE)
2. API retorna resultados vetoriais + tokens da LLM em streaming
3. Frontend renderiza resposta da LLM e cards de receita com imagem hero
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

api_search_url_env = os.getenv("API_SEARCH_URL", "").strip()
api_gateway_url_env = os.getenv("API_GATEWAY_URL", "").strip().rstrip("/")
API_SEARCH_URL = api_search_url_env or (f"{api_gateway_url_env}/search" if api_gateway_url_env else "")
TOP_K_DEFAULT = int(os.getenv("TOP_K_DEFAULT", "3"))

if not API_SEARCH_URL:
    raise ValueError("Variavel obrigatoria ausente: API_SEARCH_URL (ou API_GATEWAY_URL)")


# ── URL helpers ───────────────────────────────────────────────────────────────

def _stream_url(search_url: str) -> str:
    base = search_url.rstrip("/")
    return f"{base}/stream" if base.endswith("/search") else f"{base}/search/stream"


def _retrieve_url(search_url: str) -> str:
    base = search_url.rstrip("/")
    return f"{base[:-7]}/retrieve" if base.endswith("/search") else f"{base}/retrieve"


# ── S3 presigned URL ──────────────────────────────────────────────────────────

@st.cache_resource
def _s3_client():
    return boto3.client("s3", region_name=os.getenv("AWS_REGION"))



@st.cache_data(ttl=3000, show_spinner=False)
def _presign(image_s3_url: str) -> str:
    """Gera presigned URL para UMA imagem individual retornada pela API.

    CONCEITO (Presigned URL):
        A imagem fica num bucket S3 privado. Uma presigned URL é uma URL
        temporária (1h de validade) que permite ao browser baixar diretamente
        do S3 sem expor o bucket publicamente.

        Esta função opera SOMENTE sobre o 'image_s3_url' retornado por receita
        pela API — NÃO varre nem lista o bucket inteiro.

    CONCEITO (st.cache_data):
        O resultado é cacheado por sessão Streamlit com TTL menor que a validade
        da URL (3000s < 3600s), evitando que o Streamlit re-assine a mesma URL
        a cada re-render da página.
    """
    if not image_s3_url or not image_s3_url.startswith("s3://"):
        return image_s3_url or ""
    parts = image_s3_url[5:].split("/", 1)
    if len(parts) < 2:
        return ""
    bucket, key = parts
    try:
        return _s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=3600,
        )
    except (ClientError, BotoCoreError):
        return ""



# ── Text parsers ──────────────────────────────────────────────────────────────

def _parse_ingredients(raw: str) -> list[str]:
    if not raw:
        return []
    tokens = re.split(r"[,;\n]+", raw.strip().strip("[]"))
    result = []
    for t in tokens:
        t = t.strip().strip("'\"").strip()
        if t:
            result.append(t[0].upper() + t[1:] if len(t) > 1 else t.upper())
    return result[:18]


_stream_url_from_search_url = _stream_url


def _parse_steps(raw: str) -> list[str]:
    if not raw:
        return []
    lines = [line.strip() for line in raw.strip().splitlines() if line.strip()]
    if len(lines) > 1:
        return lines
    parts = re.split(r'\.\s+(?=[A-Z])', raw.strip())
    steps = [s.strip().rstrip(".") + "." for s in parts if s.strip()]
    return steps if len(steps) > 1 else [raw.strip()]


# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="duFood — AI Recipe Assistant",
    page_icon="🔥",
    layout="centered",
)

# ── Design System (CSS) ───────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap');

/* Reset & Global */
* { box-sizing: border-box; }
html, body, [class*="css"] {
    font-family: 'Outfit', sans-serif !important;
}

.stApp {
    background-color: #030508;
    background-image:
        radial-gradient(at 0% 0%, rgba(249, 115, 22, 0.05) 0px, transparent 50%),
        radial-gradient(at 100% 100%, rgba(251, 191, 36, 0.03) 0px, transparent 50%);
}

.block-container {
    padding-top: 4rem !important;
    padding-bottom: 6rem !important;
    max-width: 850px !important;
}

/* ── Typography ── */
.hero-title {
    font-size: 5rem;
    font-weight: 800;
    text-align: center;
    background: linear-gradient(to right, #f97316, #fbbf24);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: -3px;
    margin-bottom: 0.5rem;
    filter: drop-shadow(0 0 30px rgba(249, 115, 22, 0.15));
}

.hero-sub {
    text-align: center;
    color: #4b5563;
    font-size: 1.1rem;
    font-weight: 300;
    letter-spacing: 0.05em;
    margin-bottom: 3rem;
}

/* ── Search Bar (Premium) ── */
[data-testid="stForm"] {
    background: rgba(15, 23, 42, 0.4) !important;
    border: 1px solid rgba(255, 255, 255, 0.05) !important;
    border-radius: 30px !important;
    padding: 0.6rem 0.6rem 0.6rem 2rem !important;
    backdrop-filter: blur(20px);
    box-shadow: 0 20px 50px rgba(0,0,0,0.5);
    margin-bottom: 4rem;
}

.stTextInput input {
    background: transparent !important;
    border: none !important;
    color: #f3f4f6 !important;
    font-size: 1.2rem !important;
    padding: 0 !important;
    box-shadow: none !important;
}

.stTextInput input:focus {
    box-shadow: none !important;
    outline: none !important;
}

[data-testid="stFormSubmitButton"] button {
    background: linear-gradient(135deg, #f97316 0%, #ea580c 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 24px !important;
    font-weight: 600 !important;
    font-size: 1rem !important;
    padding: 0.8rem 2.5rem !important;
    height: auto !important;
    transition: all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275) !important;
}

[data-testid="stFormSubmitButton"] button:hover {
    transform: scale(1.05);
    box-shadow: 0 0 20px rgba(249, 115, 22, 0.4) !important;
}

/* ── LLM Response (Glass) ── */
.llm-box {
    background: rgba(249, 115, 22, 0.03);
    border: 1px solid rgba(249, 115, 22, 0.1);
    border-radius: 24px;
    padding: 2rem;
    position: relative;
    overflow: hidden;
    margin-bottom: 3rem;
}

.llm-box::before {
    content: '';
    position: absolute;
    top: 0; left: 0; width: 100%; height: 2px;
    background: linear-gradient(to right, transparent, #f97316, transparent);
    opacity: 0.5;
}

.llm-label {
    color: #f97316;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.2em;
    margin-bottom: 1.5rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

/* ── Carousel & Cards ── */
.carousel-wrapper {
    margin-bottom: 4rem;
}

.carousel-content {
    display: flex;
    gap: 2rem;
    overflow-x: auto;
    padding: 1rem 0 3rem;
    scrollbar-width: none;
    scroll-snap-type: x mandatory;
}

.carousel-content::-webkit-scrollbar { display: none; }

.carousel-slide {
    flex: 0 0 450px;
    scroll-snap-align: center;
}

.recipe-card {
    background: #0d1117;
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 24px;
    overflow: hidden;
    height: 100%;
    transition: all 0.4s ease;
}

.recipe-card:hover {
    border-color: rgba(249, 115, 22, 0.3);
    transform: translateY(-8px);
    box-shadow: 0 20px 40px rgba(0,0,0,0.6);
}

.recipe-hero {
    position: relative;
    width: 100%;
    aspect-ratio: 16/10;
}

.recipe-hero img {
    width: 100%; height: 100%; object-fit: cover;
}

.recipe-hero-overlay {
    position: absolute;
    inset: 0;
    background: linear-gradient(to bottom, transparent 40%, rgba(3, 5, 8, 0.95) 100%);
}

.recipe-hero-meta {
    position: absolute;
    bottom: 1.5rem; left: 1.5rem; right: 1.5rem;
}

.recipe-hero-title {
    font-size: 1.5rem;
    font-weight: 700;
    color: white;
    line-height: 1.2;
}

.sim-pill {
    position: absolute;
    top: 1rem; right: 1rem;
    padding: 0.4rem 1rem;
    border-radius: 99px;
    font-size: 0.75rem;
    font-weight: 700;
    backdrop-filter: blur(10px);
    background: rgba(255,255,255,0.1);
    border: 1px solid rgba(255,255,255,0.2);
}

.sim-pill.high { color: #10b981; border-color: rgba(16, 185, 129, 0.3); }

/* ── Tabs Custom ── */
.stTabs [data-baseweb="tab-list"] {
    gap: 1.5rem;
    margin-bottom: 2rem;
}

.stTabs [data-baseweb="tab"] {
    height: auto !important;
    padding: 0.5rem 0 !important;
    background: transparent !important;
    border: none !important;
    color: #4b5563 !important;
    font-weight: 500 !important;
}

.stTabs [aria-selected="true"] {
    color: #f97316 !important;
    border-bottom: 2px solid #f97316 !important;
}

/* Hide Streamlit Header/Footer */
header {visibility: hidden;}
footer {visibility: hidden;}
#MainMenu {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# ── Sidebar Settings ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Configurações")
    top_k = st.number_input(
        "Resultados por busca (Top K)",
        min_value=1,
        max_value=12,
        value=TOP_K_DEFAULT,
        step=1,
    )
    st.markdown("---")
    st.caption("duFood v2.0 • Premium AI")


# ── Hero Section ─────────────────────────────────────────────────────────────
st.markdown('<div class="hero-title">duFood</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Busca semântica de receitas com IA de última geração.</div>', unsafe_allow_html=True)


# ── Search Form (The Floating Bar) ───────────────────────────────────────────
with st.form("search-premium"):
    col_input, col_submit = st.columns([4, 1], vertical_alignment="center")

    with col_input:
        query = st.text_input(
            "O que você quer cozinhar?",
            placeholder="Tente: 'Frango com quiabo' ou 'Almoço rápido e saudável'...",
            label_visibility="collapsed"
        )

    with col_submit:
        submitted = st.form_submit_button("Buscar ➔", use_container_width=True)


# ── Results ───────────────────────────────────────────────────────────────────

def _sim_class(pct: int) -> str:
    return "high" if pct >= 70 else "mid" if pct >= 40 else "low"


def _render_recipe_card_html(item: dict, rank: int) -> str:
    title = item.get("title") or f"Receita #{rank}"
    ingredients = item.get("ingredients") or ""
    instructions = item.get("instructions") or ""
    image_url = item.get("image_s3_url") or ""
    similarity = float(item.get("similarity", 0.0))
    pct = max(0, min(100, int(similarity * 100)))
    sim_cls = _sim_class(pct)

    rank_label = {1: "#1 Melhor resultado", 2: "#2 Segunda opção"}.get(rank, f"#{rank}")

    # Gera presigned URL apenas para o s3:// desta receita específica.
    http_img = _presign(image_url) if image_url else ""
    escaped_img = html.escape(http_img)
    escaped_title = html.escape(title)

    ing_items = _parse_ingredients(ingredients)
    step_items = _parse_steps(instructions)
    ing_html = "".join(f'<div style="font-size:0.8rem; margin-bottom:2px; display:flex; align-items:center; gap:6px;"><span style="width:4px; height:4px; background:#f97316; border-radius:50%;"></span>{html.escape(i)}</div>' for i in ing_items[:6])
    step_html = "".join(f'<div style="font-size:0.75rem; color:#6b7280; margin-bottom:4px; display:-webkit-box; -webkit-line-clamp:1; -webkit-box-orient:vertical; overflow:hidden;">• {html.escape(s)}</div>' for s in step_items[:4])

    hero_html = f"""<div class="recipe-hero">
<img src="{escaped_img or 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?q=80&w=1000'}" alt="{escaped_title}">
<div class="recipe-hero-overlay"></div>
<div class="sim-pill {sim_cls}">{pct}% match</div>
<div class="recipe-hero-meta">
<div style="font-weight:800; font-size:1.6rem; color:white; margin-bottom:4px; text-shadow: 0 2px 10px rgba(0,0,0,0.5);">{escaped_title}</div>
<div style="font-size:0.7rem; font-weight:600; color:#f97316; text-transform:uppercase; letter-spacing:0.1em;">{rank_label}</div>
</div>
</div>"""

    return f"""<div class="recipe-card">
{hero_html}
<div style="padding: 1.5rem; display: flex; gap: 1.5rem;">
<div style="flex: 1;">
<div style="color: #f97316; font-size: 0.65rem; font-weight: 800; text-transform: uppercase; margin-bottom: 0.75rem; letter-spacing:0.1em;">Ingredientes</div>
<div style="color: #9ca3af;">{ing_html}</div>
</div>
<div style="flex: 1.2;">
<div style="color: #f97316; font-size: 0.65rem; font-weight: 800; text-transform: uppercase; margin-bottom: 0.75rem; letter-spacing:0.1em;">Preparo rápido</div>
<div style="color: #4b5563;">{step_html}</div>
<div style="margin-top: 10px; color: #f97316; font-size: 0.65rem; font-weight: 700; cursor: pointer;">LER COMPLETO ➔</div>
</div>
</div>
</div>"""





if submitted and query.strip():
    state: dict = {"results": [], "error": ""}

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(_retrieve_url(API_SEARCH_URL), json={"query": query, "top_k": int(top_k)})
    except httpx.HTTPError as exc:
        state["error"] = f"Falha ao conectar na API: {exc}"
        st.error(state["error"])
        st.stop()

    if resp.status_code != 200:
        state["error"] = f"Erro na busca vetorial: {resp.text}"
    else:
        state["results"] = resp.json().get("results", [])

    if state["error"]:
        st.error(state["error"])
        st.stop()

    results = state["results"]

    if not results:
        st.info("Nenhuma receita encontrada para essa busca.")
        st.stop()

    # ── LLM Tab + Vector Tab
    tab_llm, tab_recipes = st.tabs(["Resposta da IA", "Receitas encontradas"])

    def _token_stream() -> Iterator[str]:
        try:
            with httpx.Client(timeout=120.0) as client:
                with client.stream("POST", _stream_url(API_SEARCH_URL), json={"query": query, "top_k": int(top_k)}) as r:
                    if r.status_code != 200:
                        return
                    current_event = ""
                    for line in r.iter_lines():
                        if line.startswith("event: "):
                            current_event = line[7:].strip()
                        elif line.startswith("data: "):
                            if current_event == "token":
                                yield json.loads(line[6:])
                            elif current_event == "done":
                                return
        except httpx.HTTPError:
            return

    with tab_llm:
        st.markdown('<div class="llm-label">❖ Resposta gerada com Claude Haiku 4.5</div>', unsafe_allow_html=True)
        st.markdown('<div class="llm-box">', unsafe_allow_html=True)
        full_answer = st.write_stream(_token_stream)
        st.markdown('</div>', unsafe_allow_html=True)
        if not full_answer:
            st.markdown('<div class="llm-box" style="color:#334155;">Sem resposta da IA para esta consulta.</div>', unsafe_allow_html=True)

    with tab_recipes:
        st.markdown(f'<div class="section-header">{len(results)} receita{"s" if len(results) != 1 else ""} encontrada{"s" if len(results) != 1 else ""}</div>', unsafe_allow_html=True)

        slides_html = ""
        for idx, item in enumerate(results, start=1):
            card_html = _render_recipe_card_html(item, idx).replace("\n", "")
            slides_html += f'<div class="carousel-slide">{card_html}</div>'

        carousel_html = f'<div class="carousel-wrapper"><div class="carousel-content">{slides_html}</div></div>'
        st.markdown(carousel_html, unsafe_allow_html=True)
        st.info("💡 Arraste horizontalmente para ver todas as receitas.")


# ── Fim do App ──
