"""Phase 6 graph retrieval package.

Exposes the retrieval entry point and the result types so other modules (and
future FastAPI routes) import a stable public API.
"""

from __future__ import annotations

from .entity_linker import match_entities
from .graph_retriever import retrieve_graph
from .models import ChunkEvidence, GraphRetrievalResult, GraphTriple

__all__ = [
    "match_entities",
    "retrieve_graph",
    "GraphRetrievalResult",
    "ChunkEvidence",
    "GraphTriple",
]
