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

import boto3
import botocore.session
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
import httpx
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

api_search_url_env = os.getenv("API_SEARCH_URL", "").strip()
api_gateway_url_env = os.getenv("API_GATEWAY_URL", "").strip().rstrip("/")
API_SEARCH_URL = api_search_url_env or (f"{api_gateway_url_env}/search" if api_gateway_url_env else "")
API_STREAM_URL = os.getenv("API_STREAM_URL", "").strip()
TOP_K_DEFAULT = int(os.getenv("TOP_K_DEFAULT", "3"))

if "current_page" not in st.session_state:
    st.session_state.current_page = 0
if "recipes" not in st.session_state:
    st.session_state.recipes = []
if "llm_text" not in st.session_state:
    st.session_state.llm_text = ""
if "trigger_stream" not in st.session_state:
    st.session_state.trigger_stream = False
if "query" not in st.session_state:
    st.session_state.query = ""

if not API_SEARCH_URL:
    raise ValueError("Variavel obrigatoria ausente: API_SEARCH_URL (ou API_GATEWAY_URL)")


# ── URL helpers ───────────────────────────────────────────────────────────────

def _stream_url(search_url: str) -> str:
    if API_STREAM_URL:
        return API_STREAM_URL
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
    max-width: 1000px !important;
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
[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(249, 115, 22, 0.03) !important;
    border: 1px solid rgba(249, 115, 22, 0.1) !important;
    border-radius: 24px !important;
    padding: 2rem !important;
    position: relative !important;
    overflow: hidden !important;
    margin-bottom: 3rem !important;
}

[data-testid="stVerticalBlockBorderWrapper"]::before {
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

/* ── Vertical Recipe List ── */
.recipe-list-container {
    display: flex;
    flex-direction: column;
    width: 100%;
    margin-bottom: 1rem;
}

.recipe-card {
    background: #0d1117;
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 24px;
    overflow: hidden;
    width: 100%;
    height: 700px;
    display: flex;
    flex-direction: column;
    transition: all 0.4s ease;
}

.recipe-card-content::-webkit-scrollbar {
    width: 6px;
}
.recipe-card-content::-webkit-scrollbar-thumb {
    background: rgba(249, 115, 22, 0.2);
    border-radius: 3px;
}
.recipe-card-content::-webkit-scrollbar-track {
    background: transparent;
}

.recipe-card:hover {
    border-color: rgba(249, 115, 22, 0.3);
    transform: translateY(-4px);
    box-shadow: 0 20px 40px rgba(0,0,0,0.6);
}

.recipe-hero {
    position: relative;
    height: 380px;
    border-bottom: 2px solid rgba(249, 115, 22, 0.4);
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
    
    ing_html = "".join(f'<div style="font-size:0.8rem; margin-bottom:4px; display:flex; align-items:flex-start; gap:6px; color:#d1d5db;"><span style="color:#f97316; font-weight:bold;">•</span> <span>{html.escape(i)}</span></div>' for i in ing_items)
    step_html = "".join(f'<div style="font-size:0.8rem; margin-bottom:8px; display:flex; gap:6px; color:#d1d5db;"><span style="color:#f97316; font-weight:bold;">•</span> <span>{html.escape(s)}</span></div>' for s in step_items)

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
<div class="recipe-card-content" style="padding: 1.5rem; display: flex; gap: 1.5rem; flex: 1; overflow-y: auto;">
<div style="flex: 1;">
<div style="color: #f97316; font-size: 0.65rem; font-weight: 800; text-transform: uppercase; margin-bottom: 0.75rem; letter-spacing:0.1em;">Ingredientes</div>
<div style="color: #9ca3af;">{ing_html}</div>
</div>
<div style="flex: 1.2;">
<div style="color: #f97316; font-size: 0.65rem; font-weight: 800; text-transform: uppercase; margin-bottom: 0.75rem; letter-spacing:0.1em;">Preparo da Receita</div>
<div style="color: #4b5563;">{step_html}</div>
</div>
</div>
</div>"""

if submitted and query.strip():
    st.session_state.recipes = []
    st.session_state.llm_text = ""
    st.session_state.current_page = 0
    st.session_state.trigger_stream = True
    st.session_state.query = query

if st.session_state.trigger_stream or len(st.session_state.recipes) > 0:
    col_recipes, col_llm = st.columns([1.1, 1], gap="large")

    with col_recipes:
        recipe_container = st.empty()
        btn_container = st.empty()
        
    with col_llm:
        llm_header = st.empty()
        llm_container = st.empty()

    def _render_single_recipe(card_cont, btn_cont, res: list, page: int):
        if not res: return
        page = max(0, min(page, len(res) - 1))
        item = res[page]
        with card_cont.container():
            st.markdown(f'<div class="section-header">Receita {page+1} de {len(res)}</div>', unsafe_allow_html=True)
            card_html = _render_recipe_card_html(item, page+1).replace("\n", "")
            st.markdown(f'<div class="recipe-list-container">{card_html}</div>', unsafe_allow_html=True)
            
        with btn_cont.container():
            col1, col2, col3 = st.columns([1, 1, 1])
            with col1:
                if st.button("⬅️ Anterior", disabled=(page == 0), use_container_width=True):
                    st.session_state.current_page -= 1
                    st.rerun()
            with col3:
                if st.button("Próximo ➡️", disabled=(page == len(res) - 1), use_container_width=True):
                    st.session_state.current_page += 1
                    st.rerun()

    if st.session_state.trigger_stream:
        st.session_state.trigger_stream = False
        try:
            url = _stream_url(API_SEARCH_URL)
            payload_data = json.dumps({"query": st.session_state.query, "top_k": int(top_k)})
            headers = {"Content-Type": "application/json"}

            # Autenticar via SigV4 se bater diretamente na Function URL (AWS_IAM)
            if "lambda-url" in url:
                session = botocore.session.get_session()
                credentials = session.get_credentials()
                if credentials:
                    request = AWSRequest(method="POST", url=url, data=payload_data)
                    SigV4Auth(credentials, "lambda", os.getenv("AWS_REGION")).add_auth(request)
                    headers.update(dict(request.headers))

            with httpx.Client(timeout=120.0) as client:
                with client.stream("POST", url, content=payload_data, headers=headers) as r:
                    if r.status_code != 200:
                        st.error(f"Erro na API: {r.status_code} - {r.read().decode('utf-8')}")
                        st.stop()

                    line_iter = r.iter_lines()

                    # ── Processamento Unificado do Stream ──
                    def _unified_stream_generator():
                        curr_event = ""
                        results_rendered = False

                        for line in line_iter:
                            if not line:
                                continue

                            if line.startswith("event: "):
                                curr_event = line[7:].strip()
                            elif line.startswith("data: "):
                                data_str = line[6:].strip()

                                if curr_event == "results" and not results_rendered:
                                    try:
                                        res = json.loads(data_str)
                                        st.session_state.recipes = res
                                        _render_single_recipe(recipe_container, btn_container, st.session_state.recipes, st.session_state.current_page)
                                        llm_header.markdown('<div class="llm-label">❖ Resposta gerada com Claude Haiku 4.5</div>', unsafe_allow_html=True)
                                        results_rendered = True
                                    except Exception:
                                        pass

                                elif curr_event == "token":
                                    try:
                                        token = json.loads(data_str)
                                        yield token
                                    except Exception:
                                        yield data_str

                                elif curr_event == "done":
                                    return

                    with llm_container.container(border=True):
                        full_text = st.write_stream(_unified_stream_generator)
                        st.session_state.llm_text = full_text

        except httpx.HTTPError as exc:
            st.error(f"Falha de conexão com a API: {exc}")
    else:
        # Estado passivo (Visualização após termino do stream ou re-render da paginação)
        if st.session_state.recipes:
            _render_single_recipe(recipe_container, btn_container, st.session_state.recipes, st.session_state.current_page)
        if st.session_state.llm_text:
            llm_header.markdown('<div class="llm-label">❖ Resposta gerada com Claude Haiku 4.5</div>', unsafe_allow_html=True)
            with llm_container.container(border=True):
                st.write(st.session_state.llm_text)

# ── Fim do App ──

# ── Fim do App ──
