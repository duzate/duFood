from __future__ import annotations

from scripts.ingest_vectors_s3 import make_doc


def test_make_doc_persists_image_s3_url_from_manifest():
    row = {
        "Title": "A",
        "Ingredients": "i1, i2",
        "Instructions": "mix",
        "Image_Name": "img-a",
    }
    manifest = {"img-a": "s3://b/images/img-a.png"}
    doc = make_doc(row, 1, manifest, "b")

    assert doc.metadata["image_s3_url"] == "s3://b/images/img-a.png"

