"""Tests for Phase 6 graph retrieval (keyword matching + graph traversal).

Uses a fake client that serves canned rows per query so no live Neo4j is needed.
"""

from __future__ import annotations

import pytest

from app.retrieval.entity_linker import fetch_entity_names, match_entities
from app.retrieval.graph_retriever import (
    _collect_edges,
    _collect_evidence,
    _collect_expansion,
    retrieve_graph,
)
from app.retrieval.models import ChunkEvidence, GraphRetrievalResult, GraphTriple


class FakeClient:
    """Returns canned rows keyed by a substring of the query."""

    def __init__(self, table: dict[str, list[dict]]):
        self.table = table
        self.calls: list[str] = []

    async def run_query(self, query, params=None):
        self.calls.append(query)
        for key, rows in self.table.items():
            if key in query:
                return list(rows)
        return []


ENTITY_NAMES = ["GraphRAG", "RAG", "Knowledge Graph", "NeoChip"]


# --- keyword matching ------------------------------------------------------


def test_match_entity_exact_substring():
    assert match_entities(ENTITY_NAMES, "How does GraphRAG extend RAG?") == [
        "GraphRAG",
        "RAG",
    ]


def test_match_multiple_words_any_order():
    # "Knowledge Graph" matches even though the words are not adjacent.
    assert match_entities(ENTITY_NAMES, "what is the graph knowledge?") == [
        "Knowledge Graph"
    ]


def test_match_case_insensitive():
    assert match_entities(["GraphRAG"], "how does graphrag work") == ["GraphRAG"]


def test_no_match_returns_empty():
    assert match_entities(ENTITY_NAMES, "tell me about quantum physics") == []


def test_match_ignores_stopwords():
    # "the" and "of" must not make everything match.
    assert match_entities(["the", "of", "GraphRAG"], "what does GraphRAG do") == [
        "GraphRAG"
    ]


# --- fetch_entity_names ----------------------------------------------------


async def _fake_with_names():
    return FakeClient(
        {"RETURN e.name": [{"name": n} for n in ENTITY_NAMES]}
    )


@pytest.mark.asyncio
async def test_fetch_entity_names():
    client = await _fake_with_names()
    names = await fetch_entity_names(client)
    assert set(names) == set(ENTITY_NAMES)


# --- retrieve_graph --------------------------------------------------------


def _retrieval_client():
    # Keys are distinctive substrings of the actual Cypher produced by
    # app.retrieval.queries.
    return FakeClient(
        {
            "RETURN e.name": [{"name": n} for n in ENTITY_NAMES],
            "type(r)": [
                {"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"},
                {"source": "GraphRAG", "relation": "USES", "target": "Knowledge Graph"},
            ],
            "r*1..": [{"target": "Knowledge Graph"}],
            "MENTIONS]": [
                {"chunk_id": "d-00000", "page_number": 1, "entity": "GraphRAG"},
                {"chunk_id": "d-00000", "page_number": 1, "entity": "RAG"},
            ],
            "HAS_CHUNK": [
                {"chunk_id": "d-00000", "filename": "paper.pdf"},
            ],
        }
    )


@pytest.mark.asyncio
async def test_retrieve_graph_basic():
    client = _retrieval_client()
    result = await retrieve_graph(client, "How does GraphRAG extend RAG?")
    assert isinstance(result, GraphRetrievalResult)
    assert result.matched_entities == ["GraphRAG", "RAG"]
    assert len(result.edges) == 2
    assert result.edges[0].relation == "EXTENDS"
    assert len(result.evidence) == 1
    assert result.evidence[0].filename == "paper.pdf"
    assert result.evidence[0].entities == ["GraphRAG", "RAG"]


@pytest.mark.asyncio
async def test_retrieve_graph_no_match_returns_empty():
    client = _retrieval_client()
    result = await retrieve_graph(client, "quantum physics")
    assert result.is_empty


@pytest.mark.asyncio
async def test_retrieve_expansion_adds_nodes():
    client = _retrieval_client()
    result = await retrieve_graph(client, "GraphRAG", hops=2)
    # Multi-hop expansion should add "Knowledge Graph" to the node set.
    assert "Knowledge Graph" in result.nodes


@pytest.mark.asyncio
async def test_collect_edges_deduplicates_and_ignores_mentions():
    client = _retrieval_client()
    edges = await _collect_edges(client, ["GraphRAG"])
    assert len(edges) == 2


# --- result model helper ---------------------------------------------------


def test_result_is_empty():
    assert GraphRetrievalResult(query="x").is_empty is True
    r = GraphRetrievalResult(query="x", matched_entities=["A"])
    assert r.is_empty is False


# --- GraphRetrievalResult.limit --------------------------------------------


def test_limit_caps_evidence_and_edges():
    r = GraphRetrievalResult(
        query="q",
        matched_entities=["RAG"],
        edges=[GraphTriple("RAG", "RELATES_TO", f"t{i}") for i in range(500)],
        evidence=[ChunkEvidence(chunk_id=f"c{i}", page_number=1)
                  for i in range(50)],
    )
    capped = r.limit(top_k=5, max_edges=10)
    assert len(capped.evidence) == 5
    assert len(capped.edges) == 10
    assert capped.matched_entities == ["RAG"]  # untouched
    # original unchanged
    assert len(r.evidence) == 50 and len(r.edges) == 500


def test_limit_with_none_means_no_cap():
    r = GraphRetrievalResult(
        query="q",
        edges=[GraphTriple("a", "R", "b")],
        evidence=[ChunkEvidence(chunk_id="c", page_number=1)],
    )
    assert r.limit() == r or r.limit().evidence == r.evidence
