"""Tests for Phase 5: building the Document/Chunk/Entity graph from extractions.

These are unit tests using a fake client (no live Neo4j). They verify:
- relation-type safety (no Cypher injection from LLM strings)
- the extraction write path produces the expected Cypher + params
- stats returned by the batch writer
"""

from __future__ import annotations

import pytest

from app.graph import graph_schema as schema
from app.graph.graph_builder import (
    _chunk_index_from_id,
    write_extraction_record,
    write_extractions,
)


class FakeClient:
    def __init__(self):
        self.writes = []  # list of (query, params)
        self.queries = []

    async def run_write(self, query, params=None):
        self.writes.append((query, params))
        return []

    async def run_query(self, query, params=None):
        self.queries.append((query, params))
        return []


# --- relation-type safety --------------------------------------------------


@pytest.mark.parametrize(
    "rel,expected",
    [
        ("EXTENDS", "EXTENDS"),
        ("USES", "USES"),
        ("IS_A_PART_OF", "IS_A_PART_OF"),
        ("cites", "cites"),
    ],
)
def test_safe_relation_type_accepts_valid(rel, expected):
    assert schema.safe_relation_type(rel) == expected


@pytest.mark.parametrize(
    "rel",
    [
        "",
        "   ",
        "has space",
        "EXTENDS; DROP",
        "x-y",
        "with.dot",
        "1badstart",
        "DROP (n)",
        "A" * 65,  # too long
    ],
)
def test_safe_relation_type_rejects_unsafe(rel):
    assert schema.safe_relation_type(rel) is None


def test_relationship_cypher_embeds_safe_type():
    q = schema.relationship_cypher("EXTENDS")
    assert "-[:EXTENDS]->" in q
    assert "$source" in q and "$target" in q


def test_relationship_cypher_raises_on_unsafe():
    with pytest.raises(ValueError):
        schema.relationship_cypher("DROP (n)")


# --- chunk index parsing ---------------------------------------------------


def test_chunk_index_from_id():
    assert _chunk_index_from_id("abc123-00007") == 7
    assert _chunk_index_from_id("plain") is None


# --- write path ------------------------------------------------------------


def _record(**overrides):
    base = {
        "chunk_id": "doc000-00000",
        "document_id": "doc000",
        "filename": "paper.pdf",
        "page_number": 1,
        "entities": ["GraphRAG", "RAG"],
        "relationships": [
            {"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"},
            {"source": "GraphRAG", "relation": "USES", "target": "Knowledge Graph"},
        ],
    }
    base.update(overrides)
    return base


@pytest.mark.asyncio
async def test_write_extraction_record_writes_entities():
    client = FakeClient()
    await write_extraction_record(client, _record())

    # First write is the document/chunk/entities block.
    q, params = client.writes[0]
    assert schema.CYPHER_WRITE_EXTRACTION in q
    assert params["document_id"] == "doc000"
    assert params["chunk_id"] == "doc000-00000"
    assert params["entities"] == ["GraphRAG", "RAG"]

    # Two relationships written individually with typed Cypher.
    assert len(client.writes) == 3
    rel_q, rel_params = client.writes[1]
    assert "-[:EXTENDS]->" in rel_q
    assert rel_params == {"source": "GraphRAG", "target": "RAG"}


@pytest.mark.asyncio
async def test_write_extraction_record_skips_unsafe_relationship_type():
    client = FakeClient()
    record = _record(
        relationships=[
            {"source": "GraphRAG", "relation": "EXTENDS; DROP", "target": "RAG"},
            {"source": "GraphRAG", "relation": "valid", "target": "RAG"},
        ]
    )
    n = await write_extraction_record(client, record)
    # Only the valid relationship is written (1), the unsafe one is skipped.
    assert n == 1
    assert len(client.writes) == 2  # main write + 1 typed relationship


@pytest.mark.asyncio
async def test_write_extraction_record_skips_noise_entities():
    client = FakeClient()
    record = _record(
        entities=["A", "GraphRAG", "E*", "RAG"],
        relationships=[
            {"source": "A", "relation": "X", "target": "GraphRAG"},
            {"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"},
        ],
    )
    n = await write_extraction_record(client, record)
    # Noise entity "A" and its relationship are dropped.
    _, params = client.writes[0]
    assert params["entities"] == ["GraphRAG", "RAG"]
    assert n == 1


@pytest.mark.asyncio
async def test_write_extractions_returns_stats():
    client = FakeClient()
    stats = await write_extractions(client, [_record(), _record(relationships=[])])
    assert stats["chunks"] == 2
    assert stats["relationships"] == 2  # only the first record has 2 valid rels


def test_schema_write_uses_merge_not_create():
    assert "MERGE" in schema.CYPHER_WRITE_EXTRACTION
