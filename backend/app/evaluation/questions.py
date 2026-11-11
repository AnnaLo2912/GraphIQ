"""Gold question set for the GraphIQ benchmark (Phase 13).

Each question carries:

- ``gold_entities`` — entity names graph/hybrid retrieval should surface,
- ``gold_terms``    — substrings vector retrieval should find in top-k chunks.

Both are matched case-insensitively; a gold item counts as found when it equals
a retrieved item or appears inside one (so "RAG" counts when "RAG systems" was
matched). Questions are real research questions over this corpus — no
fabricated answers are involved, only gold *retrieval targets*.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class GoldQuestion:
    id: str
    question: str
    gold_entities: list[str] = field(default_factory=list)
    gold_terms: list[str] = field(default_factory=list)


# Curated against the 6-paper corpus (GraphRAG, LightRAG, HybridRAG,
# KnowledgeGraph, G-retrieval, RAG survey). Entity names verified to exist in
# the Neo4j graph.
GOLD_QUESTIONS: list[GoldQuestion] = [
    GoldQuestion(
        id="q1",
        question="How does GraphRAG relate to RAG?",
        gold_entities=["GraphRAG", "RAG"],
        gold_terms=["GraphRAG", "RAG"],
    ),
    GoldQuestion(
        id="q2",
        question="What are the limitations of RAG systems?",
        gold_entities=["RAG systems", "RAG"],
        gold_terms=["limitation", "RAG"],
    ),
    GoldQuestion(
        id="q3",
        question="How does LightRAG improve upon traditional RAG?",
        gold_entities=["LightRAG", "RAG"],
        gold_terms=["LightRAG"],
    ),
    GoldQuestion(
        id="q4",
        question="What role do knowledge graphs play in retrieval-augmented generation?",
        gold_entities=["knowledge graph", "Retrieval-Augmented Generation"],
        gold_terms=["knowledge graph"],
    ),
    GoldQuestion(
        id="q5",
        question="How does GraphRAG use community summaries?",
        gold_entities=["GraphRAG", "community summaries"],
        gold_terms=["community summar"],
    ),
    GoldQuestion(
        id="q6",
        question="What are embeddings used for in retrieval?",
        gold_entities=["Embeddings", "retrieval"],
        gold_terms=["embedding"],
    ),
]


def get_questions() -> list[GoldQuestion]:
    """Return the gold question set (copy-safe: dataclasses are frozen)."""
    return list(GOLD_QUESTIONS)
