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
