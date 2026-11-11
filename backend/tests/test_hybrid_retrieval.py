"""Tests for Phase 10 hybrid retrieval (graph + vector merge).

Uses a fake Neo4j client (canned Cypher rows) and a fake vector index, so no
live services are needed.
"""

from __future__ import annotations

import pytest

from app.embeddings.vector_store import VectorHit
from app.generation import generate_answer
from app.retrieval.graph_retriever import retrieve_graph
from app.retrieval.hybrid_retriever import (
    merge_hybrid,
    retrieve_hybrid,
)
from app.retrieval.models import ChunkEvidence, GraphRetrievalResult
from app.retrieval.vector_retriever import VectorRetrievalResult


class FakeClient:
    def __init__(self, table: dict[str, list[dict]]):
        self.table = table

    async def run_query(self, query, params=None):
        for key, rows in self.table.items():
            if key in query:
                return list(rows)
        return []


class FakeIndex:
    def __init__(self, hits):
        self.hits = hits

    def query(self, text, top_k=5):
        return self.hits[:top_k]


def _client() -> FakeClient:
    return FakeClient(
        {
            "RETURN e.name": [{"name": "GraphRAG"}, {"name": "RAG"}],
            "type(r)": [
                {"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"},
            ],
            "r*1..": [],
            "MENTIONS]": [
                {"chunk_id": "g1", "page_number": 1, "entity": "GraphRAG"},
                {"chunk_id": "g1", "page_number": 1, "entity": "RAG"},
                {"chunk_id": "g2", "page_number": 4, "entity": "RAG"},
            ],
            "HAS_CHUNK": [
                {"chunk_id": "g1", "filename": "graphrag.pdf"},
                {"chunk_id": "g2", "filename": "rag.pdf"},
            ],
        }
    )


HITS = [
    VectorHit(chunk_id="v1", score=0.9, text="vector-only chunk",
              filename="hybrid.pdf", page_number=3),
    VectorHit(chunk_id="g1", score=0.8, text="overlaps with graph evidence",
              filename="graphrag.pdf", page_number=1),
]


# --- merge_hybrid ----------------------------------------------------------


def _graph_result() -> GraphRetrievalResult:
    return GraphRetrievalResult(
        query="How does GraphRAG extend RAG?",
        matched_entities=["GraphRAG", "RAG"],
        nodes=["GraphRAG", "RAG"],
        edges=[],
        evidence=[
            ChunkEvidence(chunk_id="g1", page_number=1, filename="graphrag.pdf"),
            ChunkEvidence(chunk_id="g2", page_number=4, filename="rag.pdf"),
        ],
    )


def _vector_result() -> VectorRetrievalResult:
    return VectorRetrievalResult(query="How does GraphRAG extend RAG?", hits=list(HITS))


def test_merge_dedupes_by_chunk_id():
    merged = merge_hybrid("q", _graph_result(), _vector_result())
    ids = [ev.chunk_id for ev in merged.evidence]
    assert ids == ["g1", "g2", "v1"]  # g1 kept once, vector-only v1 appended


def test_merge_keeps_graph_context():
    merged = merge_hybrid("q", _graph_result(), _vector_result())
    assert merged.matched_entities == ["GraphRAG", "RAG"]
    assert merged.nodes == ["GraphRAG", "RAG"]


def test_merge_respects_top_k_cap():
    merged = merge_hybrid("q", _graph_result(), _vector_result(), top_k=2)
    assert len(merged.evidence) == 2
    # graph evidence has priority for the limited slots
    assert [ev.chunk_id for ev in merged.evidence] == ["g1", "g2"]


def test_vector_only_count_reports_added_chunks():
    merged = merge_hybrid("q", _graph_result(), _vector_result())
    assert merged.vector_only_count == 1


def test_merge_without_vector_hits_is_pure_graph():
    merged = merge_hybrid("q", _graph_result(), VectorRetrievalResult(query="q"))
    assert [ev.chunk_id for ev in merged.evidence] == ["g1", "g2"]
    assert merged.vector_only_count == 0


def test_hybrid_is_empty_when_nothing_retrieved():
    empty = merge_hybrid(
        "q", GraphRetrievalResult(query="q"), VectorRetrievalResult(query="q")
    )
    assert empty.is_empty is True


# --- retrieve_hybrid -------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieve_hybrid_combines_graph_and_vector():
    index = FakeIndex(HITS)
    result = await retrieve_hybrid(
        "How does GraphRAG extend RAG?", client=_client(), index=index
    )
    assert result.matched_entities == ["GraphRAG", "RAG"]
    assert any(ev.chunk_id == "v1" for ev in result.evidence)  # vector-only added
    assert result.vector_only_count == 1
    assert not result.is_empty


@pytest.mark.asyncio
async def test_retrieve_hybrid_works_when_vector_index_is_empty():
    result = await retrieve_hybrid(
        "How does GraphRAG extend RAG?", client=_client(), index=FakeIndex([])
    )
    assert [ev.chunk_id for ev in result.evidence] == ["g1", "g2"]


@pytest.mark.asyncio
async def test_hybrid_result_feeds_generation():
    graph = await retrieve_graph(_client(), "How does GraphRAG extend RAG?")
    merged = merge_hybrid("How does GraphRAG extend RAG?", graph,
                          VectorRetrievalResult(query="q", hits=list(HITS)))

    class FakeLLM:
        model = "fake"
        prompts: list = []

        async def generate(self, prompt, **kwargs):
            self.prompts.append(prompt)
            return "GraphRAG extends RAG."

    llm = FakeLLM()
    gen = await generate_answer(merged.as_graph_result(), llm=llm)
    assert gen.grounded is True
    assert gen.matched_entities == ["GraphRAG", "RAG"]
    assert len(gen.evidence) == 3
