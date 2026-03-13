from __future__ import annotations

from pathlib import Path

from scripts.upload_images_s3 import build_key


def test_build_key_uses_prefix_and_filename():
    key = build_key("images", Path("/tmp/photo.jpg"))
    assert key == "images/photo.jpg"

