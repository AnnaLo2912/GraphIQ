"""Phase 10 — hybrid retrieval: knowledge graph + vector similarity.

Merges the Phase 6/7 graph retrieval (entity-matched subgraph + evidence) with
the Phase 9 vector retrieval (similarity-matched chunks):

- graph retrieval contributes the matched entities, their relationships, and
  the chunks that *mention* those entities (semantic/structural evidence),
- vector retrieval contributes the chunks most *similar* to the question
  (lexical/paraphrase evidence),

and the union is deduplicated by chunk id, so the generator sees both kinds of
evidence in one grounded prompt.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from ..embeddings.vector_store import VectorIndex
from .models import ChunkEvidence, GraphRetrievalResult
from .vector_retriever import VectorRetrievalResult, retrieve_vector

logger = logging.getLogger("graphiq.retrieval")


@dataclass
class HybridRetrievalResult:
    """Merged graph + vector retrieval for one question."""

    query: str
    graph: GraphRetrievalResult = field(default_factory=lambda: GraphRetrievalResult(query=""))
    vector: VectorRetrievalResult = field(default_factory=lambda: VectorRetrievalResult(query=""))

    # Merged view (graph evidence first, then vector-only hits).
    matched_entities: list[str] = field(default_factory=list)
    nodes: list[str] = field(default_factory=list)
    edges: list = field(default_factory=list)
    evidence: list[ChunkEvidence] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.evidence and not self.edges and not self.matched_entities

    @property
    def vector_only_count(self) -> int:
        """How many evidence chunks came from vector search alone."""
        graph_ids = {ev.chunk_id for ev in self.graph.evidence}
        return sum(1 for ev in self.evidence if ev.chunk_id not in graph_ids)

    def as_graph_result(self) -> GraphRetrievalResult:
        """Render as a ``GraphRetrievalResult`` for Phase 7 generation."""
        return GraphRetrievalResult(
            query=self.query,
            matched_entities=list(self.matched_entities),
            nodes=list(self.nodes),
            edges=list(self.edges),
            evidence=list(self.evidence),
        )


def _dedupe(*groups: list[ChunkEvidence]) -> list[ChunkEvidence]:
    """Concatenate evidence groups, keeping only the first copy of each id."""
    seen: set[str] = set()
    merged: list[ChunkEvidence] = []
    for group in groups:
        for ev in group:
            if ev.chunk_id in seen:
                continue
            seen.add(ev.chunk_id)
            merged.append(ev)
    return merged


def merge_hybrid(
    query: str,
    graph_result: GraphRetrievalResult,
    vector_result: VectorRetrievalResult,
    *,
    top_k: int = 5,
) -> HybridRetrievalResult:
    """Merge graph + vector retrieval into one result.

    Order: graph-matched evidence first (it is entity-grounded), then
    vector-only hits by similarity. ``top_k`` caps the *total* evidence count
    but never drops graph edges or matched entities.
    """
    result = HybridRetrievalResult(query=query, graph=graph_result, vector=vector_result)
    result.matched_entities = list(graph_result.matched_entities)
    result.nodes = list(graph_result.nodes)
    result.edges = list(graph_result.edges)
    result.evidence = _dedupe(graph_result.evidence, vector_result.evidence)
    if top_k > 0 and len(result.evidence) > top_k:
        result.evidence = result.evidence[:top_k]
    logger.info(
        "Hybrid retrieval: %d entities, %d edges, %d evidence chunks (%d vector-only)",
        len(result.matched_entities),
        len(result.edges),
        len(result.evidence),
        result.vector_only_count,
    )
    return result


async def retrieve_hybrid(
    query: str,
    *,
    client,
    index: VectorIndex | None = None,
    hops: int = 1,
    max_entities: int = 10,
    top_k: int = 5,
) -> HybridRetrievalResult:
    """Run graph retrieval and vector retrieval, then merge them.

    ``client`` must be an *open* Neo4j client; ``index`` is injectable for
    tests.
    """
    from .graph_retriever import retrieve_graph  # local import keeps cycles out

    graph_result = await retrieve_graph(client, query, hops=hops,
                                        max_entities=max_entities)
    vector_result = retrieve_vector(query, index=index, top_k=top_k)
    return merge_hybrid(query, graph_result, vector_result, top_k=top_k)
