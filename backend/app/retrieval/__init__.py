"""Retrieval package (Phases 6, 9, 10).

Exposes the three retrieval entry points and the shared result types so routes,
scripts, and tests import a stable public API:

- :func:`retrieve_graph`    — knowledge-graph retrieval (Phase 6)
- :func:`retrieve_vector`   — traditional vector RAG (Phase 9)
- :func:`retrieve_hybrid`   — graph + vector merged (Phase 10)
"""

from __future__ import annotations

from .entity_linker import match_entities
from .graph_retriever import retrieve_graph
from .hybrid_retriever import HybridRetrievalResult, merge_hybrid, retrieve_hybrid
from .models import ChunkEvidence, GraphRetrievalResult, GraphTriple
from .vector_retriever import VectorRetrievalResult, retrieve_vector

__all__ = [
    "match_entities",
    "retrieve_graph",
    "retrieve_vector",
    "retrieve_hybrid",
    "merge_hybrid",
    "GraphRetrievalResult",
    "VectorRetrievalResult",
    "HybridRetrievalResult",
    "ChunkEvidence",
    "GraphTriple",
]
