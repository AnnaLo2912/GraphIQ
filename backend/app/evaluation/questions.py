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
# the extraction set that feeds the Neo4j graph.
#
# Graph-mode scoring depends on the entity *linker* (keyword match against the
# question), so every gold entity name — or its significant tokens — must also
# appear in the question text itself. gold_terms are substrings the vector
# retriever should surface in its top-k chunk texts.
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
    # --- extended set: relationship / multi-hop oriented questions -----------
    GoldQuestion(
        id="q7",
        question="How does community detection help GraphRAG summarize documents?",
        gold_entities=["community detection", "GraphRAG"],
        gold_terms=["community detection"],
    ),
    GoldQuestion(
        id="q8",
        question="How does LightRAG organize knowledge compared to GraphRAG?",
        gold_entities=["LightRAG", "GraphRAG"],
        gold_terms=["LightRAG", "GraphRAG"],
    ),
    GoldQuestion(
        id="q9",
        question="Which query languages are used to query RDF knowledge graphs?",
        gold_entities=["SPARQL", "RDF"],
        gold_terms=["SPARQL"],
    ),
    GoldQuestion(
        id="q10",
        question="How do TransE and RDF2Vec embeddings support knowledge graph completion?",
        gold_entities=["TransE", "RDF2Vec"],
        gold_terms=["knowledge graph completion", "TransE"],
    ),
    GoldQuestion(
        id="q11",
        question="How does RAGAS evaluate the quality of RAG systems?",
        gold_entities=["RAGAS", "RAG systems"],
        gold_terms=["RAGAS"],
    ),
    GoldQuestion(
        id="q12",
        question="How does the PCST algorithm retrieve subgraphs in G-Retriever?",
        gold_entities=["PCST", "G-Retriever"],
        gold_terms=["Prize-Collecting Steiner Tree", "PCST"],
    ),
]


def get_questions() -> list[GoldQuestion]:
    """Return the gold question set (copy-safe: dataclasses are frozen)."""
    return list(GOLD_QUESTIONS)
