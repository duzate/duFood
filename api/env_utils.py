from __future__ import annotations

import os


def required_env(name: str) -> str:
    """Lê variável de ambiente obrigatória, falhando rápido se ausente."""
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Variavel obrigatoria ausente: {name}")
    return value
