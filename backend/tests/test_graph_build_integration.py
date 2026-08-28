"""Optional live-integration tests for Phase 5 (real Neo4j/AuraDB).

These hit the actual configured Neo4j instance and are **skipped by default**
unless run with the integration marker (see pytest.ini). They verify that the
extraction-based graph build writes and reads back correctly against the real
database.
"""

from __future__ import annotations

import pytest

from app.graph import graph_schema as schema
from app.graph.graph_builder import (
    count_entities,
    dump_entity_graph,
    relation_types,
    write_extraction_record,
)
from app.graph.service import build_client

pytestmark = pytest.mark.integration


@pytest.fixture
async def client():
    c = build_client()
    await c.connect()
    if not await c.verify_connectivity():
        pytest.skip("Neo4j not reachable (check backend/.env)")
    yield c
    await c.close()


def _sample_record(idx: int) -> dict:
    return {
        "chunk_id": f"it-doc-{idx:05d}",
        "document_id": "it-doc",
        "filename": "integration_test.pdf",
        "page_number": 1,
        "entities": ["Alpha", "Beta"],
        "relationships": [
            {"source": "Alpha", "relation": "RELATES_TO", "target": "Beta"}
        ],
    }


@pytest.mark.asyncio
async def test_integration_write_and_query(client):
    # Clean up any previously-created integration-test nodes.
    await client.run_write(
        'MATCH (c:Chunk {chunk_id: "it-doc-00000"}) DETACH DELETE c', {}
    )
    await client.run_write('MATCH (e:Entity {name: "Alpha"}) DETACH DELETE e', {})
    await client.run_write('MATCH (e:Entity {name: "Beta"}) DETACH DELETE e', {})

    await write_extraction_record(client, _sample_record(0))

    triples = {(t["source"], t["relation"], t["target"]) for t in await dump_entity_graph(client)}
    assert ("Alpha", "RELATES_TO", "Beta") in triples

    assert await count_entities(client) >= 2
    types = await relation_types(client)
    assert "RELATES_TO" in types

    # Relationship type survives safe_relation_type round-trip in the schema.
    assert schema.safe_relation_type("RELATES_TO") == "RELATES_TO"

    # Idempotency: writing the same record again does not create duplicates.
    await write_extraction_record(client, _sample_record(0))
    again = {(t["source"], t["relation"], t["target"]) for t in await dump_entity_graph(client)}
    # Count Alpha->Beta RELATES_TO edges must still be 1 (MERGE deduplicates).
    n = sum(1 for t in again if t[0] == "Alpha" and t[2] == "Beta")
    assert n == 1

    # Cleanup.
    await client.run_write(
        'MATCH (c:Chunk {chunk_id: "it-doc-00000"}) DETACH DELETE c', {}
    )
    await client.run_write('MATCH (e:Entity {name: $n}) DETACH DELETE e', {"n": "Alpha"})
    await client.run_write('MATCH (e:Entity {name: $n}) DETACH DELETE e', {"n": "Beta"})
