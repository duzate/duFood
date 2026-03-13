from __future__ import annotations

import os

import httpx
import streamlit as st


API_SEARCH_URL = os.getenv("API_SEARCH_URL", "http://localhost:8000/search")


st.set_page_config(page_title="AI Recipe Assistant", layout="centered")
st.title("AI Recipe Assistant")
query = st.text_input("Digite ingredientes ou pergunta culinaria")
top_k = st.number_input("Top K", min_value=1, max_value=10, value=3, step=1)

if st.button("Buscar") and query.strip():
    with httpx.Client(timeout=30.0) as client:
        response = client.post(API_SEARCH_URL, json={"query": query, "top_k": int(top_k)})
    if response.status_code != 200:
        st.error(response.text)
    else:
        payload = response.json()
        answer = payload.get("answer", "")
        results = payload.get("results", [])
        if answer:
            st.markdown("### Resposta do assistente")
            st.write(answer)
        if not results:
            st.info("Nenhuma receita encontrada.")
        for item in results:
            st.subheader(item.get("title", ""))
            st.caption(f"score: {item.get('score', 0):.4f}")
            image_url = item.get("image_s3_url", "")
            if image_url:
                st.write(image_url)
            st.markdown("**Ingredientes**")
            st.write(item.get("ingredients", ""))
            st.markdown("**Modo de preparo**")
            st.write(item.get("instructions", ""))
            st.divider()

