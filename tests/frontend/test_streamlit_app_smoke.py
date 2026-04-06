"""Testes do frontend Streamlit — funções auxiliares.

CONCEITO (O que testar no frontend):
    Não testamos o Streamlit em si (st.write, st.form, etc.),
    pois isso requer infraestrutura especial. Mas podemos testar
    as funções auxiliares puras que o frontend usa.

CONCEITO (Separação de Lógica):
    Funções como _split_ingredients() e _retrieve_url_from_search_url()
    são lógica pura que pode ser testada sem o Streamlit rodando.
"""

from __future__ import annotations

from frontend.streamlit_app import _parse_ingredients as _split_ingredients
from frontend.streamlit_app import _presign as _to_http_image_url
from frontend.streamlit_app import _retrieve_url as _retrieve_url_from_search_url
from frontend.streamlit_app import _stream_url as _stream_url_from_search_url


class TestSplitIngredients:
    """Testes de parsing da string de ingredientes em tokens."""

    def test_splits_by_comma(self):
        """Ingredientes separados por vírgula devem virar lista."""
        result = _split_ingredients("farinha, ovos, açúcar")
        assert result == ["Farinha", "Ovos", "Açúcar"]

    def test_splits_by_semicolon(self):
        """Suporta separação por ponto e vírgula."""
        result = _split_ingredients("sal;pimenta;alho")
        assert result == ["Sal", "Pimenta", "Alho"]

    def test_splits_by_newline(self):
        """Suporta separação por quebra de linha."""
        result = _split_ingredients("arroz\nfeijão\ncarne")
        assert result == ["Arroz", "Feijão", "Carne"]

    def test_strips_python_list_format(self):
        """Deve limpar colchetes e aspas do formato Python list do dataset."""
        result = _split_ingredients("['salt', 'pepper', 'chicken']")
        assert result == ["Salt", "Pepper", "Chicken"]

    def test_limits_to_18_tokens(self):
        """Máximo de 18 ingredientes para manter o layout limpo."""
        raw = ", ".join(f"ing-{i}" for i in range(25))
        result = _split_ingredients(raw)
        assert len(result) == 18

    def test_handles_empty_string(self):
        """String vazia retorna lista vazia."""
        assert _split_ingredients("") == []

    def test_handles_none(self):
        """None retorna lista vazia."""
        assert _split_ingredients(None) == []


class TestUrlDerivation:
    """Testes de derivação de URLs de endpoint a partir da URL base."""

    def test_retrieve_from_search_url(self):
        result = _retrieve_url_from_search_url("http://localhost:8000/search")
        assert result == "http://localhost:8000/retrieve"

    def test_retrieve_from_base_url(self):
        result = _retrieve_url_from_search_url("http://localhost:8000")
        assert result == "http://localhost:8000/retrieve"

    def test_stream_from_search_url(self):
        result = _stream_url_from_search_url("http://localhost:8000/search")
        assert result == "http://localhost:8000/search/stream"


class TestToHttpImageUrl:
    """Testes de conversão de URLs S3 para HTTP.

    CONCEITO (Presigned URLs):
        URLs s3:// não são acessíveis pelo browser. A função gera uma
        URL HTTP temporária (presigned) que permite acesso sem credenciais.
        Nos testes, testamos apenas os edge cases sem chamar a AWS.
    """

    def test_returns_empty_for_empty_input(self):
        assert _to_http_image_url("") == ""

    def test_returns_http_url_unchanged(self):
        """URLs HTTP/HTTPS passam sem alteração."""
        url = "https://example.com/img.jpg"
        assert _to_http_image_url(url) == url

    def test_returns_empty_for_s3_without_key(self):
        """URL s3 sem chave (sem /) retorna vazio."""
        assert _to_http_image_url("s3://bucket-only") == ""
