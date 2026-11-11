"""Tests for Phase 9 traditional vector RAG retrieval.

Uses a fake index that returns canned hits, so no Chroma/embedding model runs.
"""

from __future__ import annotations

import pytest

from app.embeddings.vector_store import VectorHit
from app.generation import generate_answer
from app.retrieval.vector_retriever import (
    VectorRetrievalResult,
    retrieve_vector,
)

HITS = [
    VectorHit(chunk_id="c1", score=0.92, text="GraphRAG uses a knowledge graph.",
              filename="graphrag.pdf", page_number=2),
    VectorHit(chunk_id="c5", score=0.71, text="RAG retrieves similar chunks.",
              filename="rag.pdf", page_number=7),
]


class FakeIndex:
    def __init__(self, hits=None):
        self.hits = hits if hits is not None else HITS
        self.calls: list[tuple[str, int]] = []

    def query(self, text, top_k=5):
        self.calls.append((text, top_k))
        return self.hits[:top_k]


def test_retrieve_vector_returns_hits_ranked_by_score():
    result = retrieve_vector("How does GraphRAG work?", index=FakeIndex())
    assert not result.is_empty
    assert [h.chunk_id for h in result.hits] == ["c1", "c5"]
    assert result.query == "How does GraphRAG work?"


def test_retrieve_vector_passes_top_k_to_index():
    index = FakeIndex()
    retrieve_vector("q", index=index, top_k=1)
    assert index.calls == [("q", 1)]


def test_retrieve_vector_empty_index_is_empty():
    result = retrieve_vector("q", index=FakeIndex(hits=[]))
    assert result.is_empty
    assert result.hits == []
    assert result.evidence == []


def test_evidence_carries_provenance():
    result = retrieve_vector("q", index=FakeIndex())
    ev = result.evidence
    assert [e.chunk_id for e in ev] == ["c1", "c5"]
    assert ev[0].filename == "graphrag.pdf"
    assert ev[0].page_number == 2


def test_as_graph_result_feeds_generation():
    result = retrieve_vector("How does GraphRAG work?", index=FakeIndex())
    graph_result = result.as_graph_result()
    assert graph_result.query == "How does GraphRAG work?"
    assert not graph_result.is_empty  # evidence present → generation may run
    assert graph_result.edges == []


@pytest.mark.asyncio
async def test_vector_result_generates_an_answer():
    from app.ingestion.chunk_store import ChunkLookup

    class FakeChunkStore:
        def load(self):
            return self

        def resolve(self, chunk_id):
            if chunk_id == "c1":
                return ChunkLookup(chunk_id="c1", text="GraphRAG uses a knowledge graph.",
                                   page_number=2, filename="graphrag.pdf")
            return None

    class FakeLLM:
        model = "fake"
        calls: list = []

        async def generate(self, prompt, **kwargs):
            self.calls.append(prompt)
            return "GraphRAG uses a knowledge graph. [Chunk c1]"

    llm = FakeLLM()
    graph_result = retrieve_vector(
        "How does GraphRAG work?", index=FakeIndex()
    ).as_graph_result()
    gen = await generate_answer(graph_result, llm=llm, chunk_store=FakeChunkStore())

    assert gen.grounded is True
    assert gen.answer.startswith("GraphRAG uses a knowledge graph.")
    assert "[Chunk c1" in llm.calls[0]  # evidence header present in the prompt
    assert "GraphRAG uses a knowledge graph." in llm.calls[0]  # passage text too
