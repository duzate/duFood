"""Testes para scripts/upload_images_s3.py — upload de imagens para o S3.

CONCEITO (Upload Idempotente):
    O script verifica se cada imagem já existe no S3 antes de fazer upload.
    Isso torna a execução idempotente (rodar várias vezes = mesmo resultado)
    e evita uploads desnecessários — importante quando o dataset tem 13k imagens.

CONCEITO (Testes com tmp_path):
    O pytest fornece a fixture tmp_path, que cria um diretório temporário
    único para cada teste. Ideal para testar operações de filesystem
    sem poluir o sistema.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from scripts.upload_images_s3 import build_key, list_images, upload_one

# ── Testes de build_key ──────────────────────────────────────────────────────

class TestBuildKey:
    """Testes para construção de chaves S3 a partir de caminhos locais."""

    def test_combines_prefix_and_filename(self):
        """A chave S3 deve ser prefix/filename."""
        key = build_key("images", Path("/tmp/photo.jpg"))
        assert key == "images/photo.jpg"

    def test_strips_trailing_slash_from_prefix(self):
        """Prefixo com barra final não deve duplicar a barra."""
        key = build_key("images/", Path("/data/pic.png"))
        assert key == "images/pic.png"


# ── Testes de list_images ────────────────────────────────────────────────────

class TestListImages:
    """Testes de listagem e filtragem de imagens por extensão.

    CONCEITO: O filtro de extensão garante que apenas imagens válidas
    (.jpg, .jpeg, .png, .webp) sejam enviadas ao S3, ignorando
    arquivos como .txt, .csv, etc.
    """

    def test_finds_jpg_and_png(self, tmp_path):
        """Deve encontrar arquivos .jpg e .png."""
        (tmp_path / "a.jpg").touch()
        (tmp_path / "b.png").touch()

        images = list(list_images(tmp_path))
        names = {img.name for img in images}
        assert names == {"a.jpg", "b.png"}

    def test_ignores_non_image_files(self, tmp_path):
        """Deve ignorar arquivos que não são imagens."""
        (tmp_path / "data.csv").touch()
        (tmp_path / "readme.txt").touch()
        (tmp_path / "photo.jpg").touch()

        images = list(list_images(tmp_path))
        assert len(images) == 1
        assert images[0].name == "photo.jpg"

    def test_case_insensitive_extension(self, tmp_path):
        """Extensões maiúsculas (.JPG) também devem ser aceitas."""
        (tmp_path / "PHOTO.JPG").touch()

        images = list(list_images(tmp_path))
        assert len(images) == 1

    def test_finds_images_in_subdirectories(self, tmp_path):
        """Deve buscar recursivamente em subdiretórios (rglob)."""
        sub = tmp_path / "subdir"
        sub.mkdir()
        (sub / "nested.png").touch()

        images = list(list_images(tmp_path))
        assert len(images) == 1
        assert images[0].name == "nested.png"


# ── Testes de upload_one ─────────────────────────────────────────────────────

class TestUploadOne:
    """Testes de upload individual com mock do S3.

    CONCEITO (Upload Otimizado):
        O script usa um set de chaves existentes para evitar chamadas de rede (HEAD)
        repetitivas. Os testes verificam se o upload é pulado quando a chave está no set.
    """

    def test_skips_existing_object(self, tmp_path):
        """Se o objeto já existe no S3 (está no set), deve retornar 'skipped'."""

        class FakeS3:
            def upload_file(self, *args, **kwargs):
                pytest.fail("Não deveria chamar upload_file para objeto existente")

        img = tmp_path / "exists.jpg"
        img.touch()

        # Simulamos que a chave já existe no S3 passando-a no set
        existing = {"images/exists.jpg"}
        status, key = upload_one(FakeS3(), "bucket", "images", img, existing)
        
        assert status == "skipped"
        assert key == "images/exists.jpg"

    def test_uploads_new_object(self, tmp_path):
        """Se o objeto não existe (não está no set), deve fazer upload e retornar 'uploaded'."""

        class FakeS3:
            def __init__(self):
                self.called = False
            def upload_file(self, file_path, bucket, key):
                self.called = True

        img = tmp_path / "new.jpg"
        img.write_text("fake image data")

        # Set vazio = nada existe no S3
        s3 = FakeS3()
        status, key = upload_one(s3, "bucket", "images", img, set())
        
        assert status == "uploaded"
        assert key == "images/new.jpg"
        assert s3.called is True
