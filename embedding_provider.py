"""
Central helper to provide embeddings (OpenAI by default, optional BGE fallback).
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from langchain_openai import OpenAIEmbeddings

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "bge").strip().lower()
OPENAI_EMBED_MODEL = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")


@lru_cache(maxsize=1)
def _get_openai_embeddings() -> Any:
    print(f"🌐 [Embeddings] Sử dụng OpenAI Embeddings ({OPENAI_EMBED_MODEL})")
    return OpenAIEmbeddings(model=OPENAI_EMBED_MODEL)


def get_embeddings() -> Any:
    """
    Return the configured embeddings instance. Defaults to OpenAI embeddings.
    Set EMBEDDING_PROVIDER=bge to keep using the local BGE-M3 model.
    """
    if EMBEDDING_PROVIDER == "bge":
        print("🌐 [Embeddings] Sử dụng BGE Embeddings (Local)")
        from bge_embeddings import get_bge_embeddings  # Lazy import to avoid torch cost

        return get_bge_embeddings()

    return _get_openai_embeddings()

