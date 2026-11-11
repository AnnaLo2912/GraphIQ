"""Embeddings + vector index (Phase 8)."""

from .embedder import Embedder, batched
from .vector_store import DEFAULT_VECTOR_DIR, COLLECTION_NAME, VectorHit, VectorIndex

__all__ = [
    "Embedder",
    "batched",
    "DEFAULT_VECTOR_DIR",
    "COLLECTION_NAME",
    "VectorHit",
    "VectorIndex",
]
