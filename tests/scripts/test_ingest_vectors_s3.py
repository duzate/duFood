"""Testes para scripts/ingest_vectors_s3.py — ingestão de embeddings vetoriais.

CONCEITO (Pipeline de Ingestão):
    A ingestão transforma dados brutos (CSV de receitas) em vetores
    semânticos armazenados no S3 Vectors. O processo é:
    1. Extrair CSV do zip
    2. Ler linhas e criar documentos (RowDoc)
    3. Gerar embeddings em lotes (batch)
    4. Armazenar vetores + metadados no S3

CONCEITO (Testes de Funções Puras):
    Funções como make_doc(), read_rows(), chunked() e extract_embeddings()
    são "funções puras" — não dependem de estado externo. Essas são as
    mais fáceis de testar: entrada determinística → saída previsível.
"""
from __future__ import annotations

import csv
import io
import tempfile
from pathlib import Path

import pytest

from scripts.ingest_vectors_s3 import (
    chunked,
    extract_embeddings,
    make_doc,
    read_rows,
    RowDoc,
)


# ── Testes de make_doc ───────────────────────────────────────────────────────

class TestMakeDoc:
    """Testes para construção de documentos a partir de linhas do CSV.

    CONCEITO: Cada linha do CSV vira um RowDoc contendo:
    - text: concatenação de título + ingredientes + instruções (para embedding)
    - metadata: campos estruturados + URL da imagem no S3
    """

    def test_uses_manifest_for_image_url(self):
        """Se a imagem existe no manifest, usa a URL do manifest."""
        row = {
            "Title": "Bolo",
            "Ingredients": "farinha, ovos",
            "Instructions": "Misturar e assar",
            "Image_Name": "bolo-simples",
        }
        manifest = {"bolo-simples": "s3://bucket/images/bolo-simples.jpg"}
        doc = make_doc(row, 1, manifest, "bucket")

        assert doc.metadata["image_s3_url"] == "s3://bucket/images/bolo-simples.jpg"
        assert doc.metadata["title"] == "Bolo"
        assert doc.row_id == 1

    def test_falls_back_to_default_url_without_manifest(self):
        """Sem manifest, gera URL padrão baseada no Image_Name."""
        row = {
            "Title": "Arroz",
            "Ingredients": "arroz, agua",
            "Instructions": "Cozinhar",
            "Image_Name": "arroz-branco",
        }
        doc = make_doc(row, 0, {}, "my-bucket")

        assert doc.metadata["image_s3_url"] == "s3://my-bucket/images/arroz-branco.jpg"

    def test_text_combines_title_ingredients_instructions(self):
        """O campo text deve combinar título + ingredientes + instruções."""
        row = {
            "Title": "Frango",
            "Ingredients": "frango, sal",
            "Instructions": "Grelhar",
            "Image_Name": "frango",
        }
        doc = make_doc(row, 0, {}, "b")

        assert "Frango" in doc.text
        assert "frango, sal" in doc.text
        assert "Grelhar" in doc.text


# ── Testes de read_rows ──────────────────────────────────────────────────────

class TestReadRows:
    """Testes de leitura limitada de CSV.

    CONCEITO: Limitamos a leitura para controlar custo de embeddings.
    1000 embeddings Titan custam ~$0.01, mas 13.000 custariam ~$0.13.
    """

    def test_limits_to_max_rows(self, tmp_path):
        """Deve ler no máximo max_rows linhas do CSV."""
        csv_path = tmp_path / "recipes.csv"
        with csv_path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["Title", "Ingredients"])
            writer.writeheader()
            for i in range(20):
                writer.writerow({"Title": f"Receita {i}", "Ingredients": f"ing-{i}"})

        rows = read_rows(csv_path, max_rows=5)
        assert len(rows) == 5
        assert rows[0]["Title"] == "Receita 0"

    def test_reads_all_if_fewer_than_max(self, tmp_path):
        """Se o CSV tem menos linhas que max_rows, lê todas."""
        csv_path = tmp_path / "small.csv"
        with csv_path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["Title"])
            writer.writeheader()
            writer.writerow({"Title": "Unica"})

        rows = read_rows(csv_path, max_rows=100)
        assert len(rows) == 1


# ── Testes de extract_embeddings ─────────────────────────────────────────────

class TestExtractEmbeddings:
    """Testes para parsing de embeddings de diferentes modelos.

    CONCEITO: Similar ao _extract_query_embedding, mas para respostas
    de embedding em batch (múltiplos textos na ingestão).
    """

    def test_titan_single_embedding(self):
        """Titan retorna um embedding direto."""
        result = extract_embeddings({"embedding": [0.1, 0.2]})
        assert result == [[0.1, 0.2]]

    def test_cohere_float_embeddings(self):
        """Cohere retorna lista de embeddings em embeddings.float."""
        result = extract_embeddings({"embeddings": {"float": [[0.1], [0.2]]}})
        assert result == [[0.1], [0.2]]

    def test_invalid_raises(self):
        """Formato desconhecido deve levantar ValueError."""
        with pytest.raises(ValueError, match="inesperado"):
            extract_embeddings({"nope": True})


# ── Testes de chunked ────────────────────────────────────────────────────────

class TestChunked:
    """Testes de particionamento em lotes (batches).

    CONCEITO (Batching):
        Processar todos os documentos de uma vez pode estourar limites
        de taxa da API. Dividir em lotes (chunks) permite:
        - Respeitar rate limits
        - Salvar progresso incremental (checkpoint)
        - Paralelizar com ThreadPoolExecutor
    """

    def test_splits_evenly(self):
        """6 itens em batches de 2 = 3 batches."""
        items = [RowDoc(i, f"text-{i}", {}) for i in range(6)]
        batches = list(chunked(items, 2))
        assert len(batches) == 3
        assert len(batches[0]) == 2

    def test_handles_remainder(self):
        """5 itens em batches de 3 = 2 batches (3 + 2)."""
        items = [RowDoc(i, f"text-{i}", {}) for i in range(5)]
        batches = list(chunked(items, 3))
        assert len(batches) == 2
        assert len(batches[0]) == 3
        assert len(batches[1]) == 2

    def test_single_batch_when_smaller_than_size(self):
        """Se itens < batch_size, retorna um único batch."""
        items = [RowDoc(0, "a", {})]
        batches = list(chunked(items, 10))
        assert len(batches) == 1
