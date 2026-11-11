"""Phase 9 — traditional vector RAG retrieval.

Embeds the question and retrieves the most similar corpus chunks from the
Chroma index (Phase 8). No knowledge graph involved: this is the baseline
"flat" retrieval that GraphRAG is compared against.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from ..embeddings.vector_store import VectorHit, VectorIndex
from .models import ChunkEvidence, GraphRetrievalResult

logger = logging.getLogger("graphiq.retrieval")


@dataclass
class VectorRetrievalResult:
    """The top-k similar chunks for a question."""

    query: str
    hits: list[VectorHit] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.hits

    @property
    def evidence(self) -> list[ChunkEvidence]:
        """Hits expressed as grounding evidence (for generation/reporting)."""
        return [
            ChunkEvidence(
                chunk_id=h.chunk_id,
                page_number=h.page_number,
                filename=h.filename,
            )
            for h in self.hits
        ]

    def as_graph_result(self) -> GraphRetrievalResult:
        """Render as a ``GraphRetrievalResult`` so Phase 7 generation can run
        unchanged: evidence filled, no graph edges."""
        return GraphRetrievalResult(query=self.query, evidence=self.evidence)


def retrieve_vector(
    query: str,
    *,
    index: VectorIndex | None = None,
    top_k: int = 5,
) -> VectorRetrievalResult:
    """Retrieve the ``top_k`` chunks most similar to ``query``.

    ``index`` is injectable so tests can pass a fake without touching Chroma or
    the embedding model.
    """
    result = VectorRetrievalResult(query=query)
    store = index or VectorIndex()
    hits = store.query(query, top_k=top_k)
    result.hits = hits
    logger.info("Vector retrieval: %d hits for %r", len(hits), query[:80])
    return result
