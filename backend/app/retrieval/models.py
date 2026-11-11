"""Data structures for Phase 6 graph retrieval."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GraphTriple:
    """A directed relationship between two named entities."""

    source: str
    relation: str
    target: str


@dataclass
class ChunkEvidence:
    """A source chunk that mentions a matched entity (grounding evidence)."""

    chunk_id: str
    page_number: int
    filename: str = ""
    entities: list[str] = field(default_factory=list)


@dataclass
class GraphRetrievalResult:
    """The retrieved subgraph (and evidence) for a question."""

    query: str
    matched_entities: list[str] = field(default_factory=list)
    # Every node reached (matched entities + their traversed neighbours).
    nodes: list[str] = field(default_factory=list)
    # Entity-to-entity edges (source, relation, target).
    edges: list[GraphTriple] = field(default_factory=list)
    # Supporting chunks that mention the matched entities.
    evidence: list[ChunkEvidence] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.matched_entities and not self.edges and not self.evidence

    def limit(
        self, *, top_k: int | None = None, max_edges: int | None = None
    ) -> "GraphRetrievalResult":
        """Return a copy capped at ``top_k`` evidence chunks / ``max_edges``
        relationships.

        Hub entities (``RAG`` has ~700 edges) otherwise flood both the API
        payload and the generation prompt; the cap keeps them usable. ``None``
        means "no cap" for that dimension.
        """
        out = GraphRetrievalResult(
            query=self.query,
            matched_entities=list(self.matched_entities),
            nodes=list(self.nodes),
            edges=list(self.edges),
            evidence=list(self.evidence),
        )
        if top_k is not None and top_k >= 0:
            out.evidence = out.evidence[:top_k]
        if max_edges is not None and max_edges >= 0:
            out.edges = out.edges[:max_edges]
        return out
